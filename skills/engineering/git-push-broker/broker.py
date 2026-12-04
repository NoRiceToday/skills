from contextlib import contextmanager
import fcntl
import fnmatch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
from urllib.parse import parse_qs, urlsplit


HOST_ERRORS = (OSError, KeyError, ValueError, TypeError, subprocess.SubprocessError)


def trusted_file(path):
    info = path.lstat()
    return (
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.getuid()
        and not info.st_mode & 0o022
    )


def orca_json(*args):
    orca = shutil.which("orca") or "/Applications/Orca.app/Contents/Resources/bin/orca"
    output = subprocess.run(
        [orca, *args, "--json"], cwd="/", stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=30, check=True,
    ).stdout
    return json.loads(output)["result"]


def orca_worktree(workdir):
    worktree = orca_json("worktree", "show", "--worktree", f"path:{workdir}")["worktree"]
    repo = orca_json("repo", "show", "--repo", f"id:{worktree['repoId']}")["repo"]
    return {
        "path": worktree["path"],
        "project": worktree["projectId"],
        "instance": worktree["instanceId"],
        "branch": worktree["branch"],
        "startup": repo["hookSettings"]["setupAgentStartupPolicy"],
    }


def same_worktree(current, workdir):
    return Path(current["path"]).resolve() == workdir


@contextmanager
def locked(store):
    store.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(store.with_name(store.name + ".lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def assign(store, workdir, orca=orca_worktree):
    workdir = workdir.resolve()
    current = orca(workdir)
    if not same_worktree(current, workdir):
        raise ValueError("Orca reports a different worktree for this directory")
    if current["startup"] != "wait-for-setup":
        raise ValueError("the Orca project must wait for setup before starting agents")
    branch = current["branch"]
    if not isinstance(branch, str) or not branch.startswith("refs/heads/") or not valid_branch(branch[11:]):
        raise ValueError("the worktree has no valid branch")
    record = {"project": current["project"], "instance": current["instance"], "branch": branch[11:]}
    if not all(isinstance(value, str) and value for value in record.values()):
        raise ValueError("Orca returned an incomplete worktree identity")
    with locked(store):
        data = {}
        if store.exists():
            if not trusted_file(store):
                raise ValueError("the assignment store is not host-owned")
            data = json.loads(store.read_text())
        old = data.get(str(workdir))
        if old is not None and old.get("instance") == record["instance"]:
            if old != record:
                raise ValueError("this Orca worktree already has a different assignment")
            return record
        data = {path: value for path, value in data.items() if Path(path).exists()}
        data[str(workdir)] = record
        with tempfile.NamedTemporaryFile("w", dir=store.parent, delete=False) as output:
            json.dump(data, output, indent=2, sort_keys=True)
        os.chmod(output.name, 0o600)
        os.replace(output.name, store)
    return record


def load_policy(config, assignments, workdir, orca=orca_worktree):
    try:
        for path in (config, assignments):
            if not trusted_file(path) or path.resolve().is_relative_to(workdir):
                return None
        record = json.loads(assignments.read_text())[str(workdir)]
        current = orca(workdir)
        if (
            not same_worktree(current, workdir)
            or current["instance"] != record["instance"]
            or current["project"] != record["project"]
        ):
            return None
        policy = dict(json.loads(config.read_text())["repos"][record["project"]])
        policy["assigned_branch"] = record["branch"]
        policy["project"] = record["project"]
        policy["instance"] = record["instance"]
        runner = Path(policy["runner"])
        helper = policy.get("credential_helper", "")
        if (
            not runner.is_absolute()
            or runner.resolve().is_relative_to(workdir)
            or not trusted_file(runner)
            or not os.access(runner, os.X_OK)
            or not valid_branch(policy["assigned_branch"])
            or policy["other_branches"] not in {"deny", "approval", "automatic"}
            or not isinstance(policy["protected_branches"], list)
            or not all(isinstance(pattern, str) and pattern for pattern in policy["protected_branches"])
            or not isinstance(policy["remote"], str)
            or not policy["remote"]
            or policy["remote"].startswith("-")
            or not isinstance(helper, str)
        ):
            return None
        return policy
    except HOST_ERRORS:
        return None


def load_approvals(store, workdir):
    try:
        if not store.exists():
            return {}
        if not trusted_file(store) or store.resolve().is_relative_to(workdir):
            return {}
        data = json.loads(store.read_text())
        return data if isinstance(data, dict) else {}
    except HOST_ERRORS:
        return {}


def approval_allows(approvals, workdir, policy, branch):
    record = approvals.get(str(workdir))
    if not isinstance(record, dict):
        return False
    if record.get("project") != policy["project"] or record.get("instance") != policy["instance"]:
        return False
    branches = record.get("branches")
    return isinstance(branches, list) and branch in branches


def remember_approval(store, workdir, policy, branch):
    workdir = workdir.resolve()
    with locked(store):
        data = {}
        if store.exists():
            if not trusted_file(store):
                raise ValueError("the approval store is not host-owned")
            data = json.loads(store.read_text())
        data = {path: value for path, value in data.items() if Path(path).exists()}
        record = data.get(str(workdir))
        if (
            not isinstance(record, dict)
            or record.get("project") != policy["project"]
            or record.get("instance") != policy["instance"]
        ):
            record = {"project": policy["project"], "instance": policy["instance"], "branches": []}
        branches = record.get("branches")
        record["branches"] = sorted(
            {value for value in (branches if isinstance(branches, list) else []) if isinstance(value, str)}
            | {branch}
        )
        data[str(workdir)] = record
        with tempfile.NamedTemporaryFile("w", dir=store.parent, delete=False) as output:
            json.dump(data, output, indent=2, sort_keys=True)
        os.chmod(output.name, 0o600)
        os.replace(output.name, store)


def valid_branch(branch):
    if (
        not isinstance(branch, str)
        or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]{0,254}", branch)
        or branch.startswith("refs/")
    ):
        return False
    return subprocess.run(
        ["git", "check-ref-format", f"refs/heads/{branch}"], cwd="/",
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
    ).returncode == 0


def target(raw):
    url = urlsplit(raw)
    if url.netloc or url.scheme or url.fragment or url.path != "/push":
        raise ValueError("invalid request target")
    args = parse_qs(url.query, strict_parsing=True, max_num_fields=2)
    if args.keys() != {"commit", "branch"} or any(len(values) != 1 for values in args.values()):
        raise ValueError("expected one commit and branch")
    return args["commit"][0], args["branch"][0]


def authorize(policy, workdir, branch, approvals, *, approved=False):
    if policy is None:
        return 403, "no trusted push configuration for this worktree"
    try:
        if not valid_branch(branch):
            return 400, "invalid branch"
    except (OSError, subprocess.SubprocessError):
        return 502, "Git could not validate the branch"

    protected = ["main", "master", *policy["protected_branches"]]
    if any(fnmatch.fnmatchcase(branch, pattern) for pattern in protected):
        return 403, "protected target branch"
    own = branch == policy["assigned_branch"]
    mode = policy["other_branches"]
    if approved:
        allowed = not own and mode == "approval"
    else:
        allowed = own or mode == "automatic" or (
            mode == "approval" and approval_allows(approvals, workdir, policy, branch)
        )
    if not allowed:
        if not approved and mode == "approval":
            return 403, "host approval required for this target"
        return 403, "push denied by repository policy"
    return 200, "allowed"


def push(policy, workdir, commit, branch, approvals=None, *, approved=False):
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit) or not commit.strip("0"):
        return 400, "expected a nonzero full commit ID"
    status, message = authorize(policy, workdir, branch, approvals or {}, approved=approved)
    if status != 200:
        return status, message

    env = {key: value for key, value in os.environ.items() if key != "GIT_PUSH_CREDENTIAL_HELPER"}
    if policy.get("credential_helper"):
        env["GIT_PUSH_CREDENTIAL_HELPER"] = policy["credential_helper"]
    try:
        result = subprocess.run(
            [policy["runner"], str(workdir), policy["remote"], commit, f"refs/heads/{branch}"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=env, timeout=2400,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 502, "trusted push runner could not complete"
    if result.returncode:
        return 409, "trusted push runner rejected the update"
    return 200, "pushed"


def approve(config, assignments, approvals, workdir, commit, branch, orca=orca_worktree):
    workdir = workdir.resolve()
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit) or not commit.strip("0"):
        return 400, "expected a nonzero full commit ID"
    policy = load_policy(config, assignments, workdir, orca)
    status, message = authorize(policy, workdir, branch, {}, approved=True)
    if status != 200:
        return status, message
    try:
        remember_approval(approvals, workdir, policy, branch)
    except HOST_ERRORS:
        return 403, "the approval store is not host-owned"
    return push(policy, workdir, commit, branch, load_approvals(approvals, workdir))


def server(port, config, assignments, approvals, workdir, orca=orca_worktree):
    workdir = workdir.resolve()
    push_lock = threading.Lock()

    def policy():
        return load_policy(config, assignments, workdir, orca)

    class Handler(BaseHTTPRequestHandler):
        def answer(self, status, message):
            body = json.dumps({"message": message}).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def stream_push(self, commit, branch):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(b": request received\n\n")
            self.wfile.flush()
            status, message = push(
                policy(), workdir, commit, branch, load_approvals(approvals, workdir)
            )
            payload = json.dumps({"status": status, "message": message}).encode()
            try:
                self.wfile.write(b"event: result\ndata: " + payload + b"\n\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):
            if self.path == "/health":
                self.answer(200, "running")
            elif self.path == "/status":
                self.answer(200, "enabled" if policy() else "disabled")
            else:
                self.answer(404, "unknown route")

        def do_POST(self):
            if "Origin" in self.headers or "Sec-Fetch-Site" in self.headers:
                self.answer(403, "browser requests are not allowed")
                return
            if self.path.partition("?")[0] != "/push":
                self.answer(403, "this route cannot authorize a push")
                return
            if self.headers.get("Content-Length", "0") != "0" or self.headers.get("Transfer-Encoding"):
                self.answer(400, "no request body accepted")
                return
            try:
                commit, branch = target(self.path)
            except ValueError:
                self.answer(400, "invalid push request")
                return
            if not push_lock.acquire(blocking=False):
                self.answer(409, "another push is running")
                return
            try:
                if self.headers.get("Accept") == "text/event-stream":
                    self.stream_push(commit, branch)
                else:
                    self.answer(
                        *push(policy(), workdir, commit, branch, load_approvals(approvals, workdir))
                    )
            finally:
                push_lock.release()

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main(argv):
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    config = home / ".config" / "omac" / "git-push-policy.json"
    assignments = home / ".config" / "omac" / "git-push-assignments.json"
    approvals = home / ".config" / "omac" / "git-push-approvals.json"
    if argv == ["assign"]:
        try:
            record = assign(assignments, Path.cwd())
        except HOST_ERRORS as error:
            # Exit 0: under wait-for-setup a failed setup would also block the agent.
            print(f"git-push: no push assignment recorded, pushes stay disabled: {error}", file=sys.stderr)
            return
        print(f"git-push: {record['branch']} assigned to this worktree")
        return
    if argv:
        if len(argv) != 4 or argv[0] != "approve":
            sys.exit("Usage: broker.py assign | broker.py approve WORKTREE COMMIT BRANCH")
        status, message = approve(
            config, assignments, approvals, Path(argv[1]), argv[2], argv[3]
        )
        print(message)
        sys.exit(0 if status == 200 else 1)
    with server(
        int(os.environ["SIDECAR_PORT"]), config, assignments, approvals,
        Path(os.environ["OMAC_WORKDIR"]),
    ) as app:
        app.serve_forever()


if __name__ == "__main__":
    main(sys.argv[1:])

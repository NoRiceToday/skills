from contextlib import ExitStack
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile


MAX_BUNDLE_BYTES = 2 * 1024**3
CANDIDATE = "refs/heads/candidate"


def copy_bundle(worktree, commit, destination):
    directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        root_fd = os.open(worktree, directory)
        stack.callback(os.close, root_fd)
        inbox_fd = os.open(".git-push", directory, dir_fd=root_fd)
        stack.callback(os.close, inbox_fd)
        source = stack.enter_context(os.fdopen(os.open(
            f"{commit}.bundle", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=inbox_fd,
        ), "rb"))
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("expected a regular bundle file")
        with destination.open("xb") as output:
            remaining = MAX_BUNDLE_BYTES
            while block := source.read(min(1024**2, remaining + 1)):
                remaining -= len(block)
                if remaining < 0:
                    raise ValueError("bundle exceeds size limit")
                output.write(block)


def git(directory, *args):
    env = {key: os.environ[key] for key in ("HOME", "PATH", "SSH_AUTH_SOCK") if key in os.environ}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
        GIT_ATTR_NOSYSTEM="1", GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0",
    )
    helper = os.environ.get("GIT_PUSH_CREDENTIAL_HELPER")
    credentials = ["-c", "credential.helper=", "-c", f"credential.helper={helper}"] if helper else []
    return subprocess.check_output(
        ["git", "-C", str(directory), "-c", f"core.hooksPath={os.devnull}",
         "-c", f"core.attributesFile={os.devnull}", *credentials, *args],
        env=env, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=90, text=True,
    ).strip()


def check_staging(worktree, commit, private_root):
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit) or not commit.strip("0"):
        raise ValueError("expected a full commit ID")
    if Path(private_root).resolve().is_relative_to(Path(worktree).resolve()):
        raise ValueError("staging must be outside the worktree")


def import_candidate(root, worktree, commit):
    bundle = root / "candidate.bundle"
    copy_bundle(worktree, commit, bundle)
    repo = root / "publish.git"
    object_format = "sha1" if len(commit) == 40 else "sha256"
    git(root, "init", "--bare", "--template=", f"--object-format={object_format}", str(repo))
    git(repo, "-c", "fetch.fsckObjects=true", "fetch", "--no-tags", "--no-auto-maintenance",
        "--", str(bundle), f"HEAD:{CANDIDATE}")
    if git(repo, "rev-parse", "--verify", f"{CANDIDATE}^{{commit}}") != commit:
        raise ValueError("bundle HEAD does not match the requested commit")
    if git(repo, "cat-file", "-t", CANDIDATE) != "commit":
        raise ValueError("bundle HEAD must be a commit")
    return repo


def validation_checkout(root, repo, commit):
    checkout = root / "validation"
    checkout.mkdir()
    object_format = "sha1" if len(commit) == 40 else "sha256"
    git(checkout, "init", "--template=", f"--object-format={object_format}")
    git(checkout, "fetch", "--no-tags", "--no-auto-maintenance", "--", str(repo), CANDIDATE)
    git(checkout, "checkout", "--detach", commit)
    return checkout


def publish_git(worktree, remote, commit, branch_ref, *, private_root, before_push=None):
    check_staging(worktree, commit, private_root)
    if not branch_ref.startswith("refs/heads/"):
        raise ValueError("expected a branch ref")
    with tempfile.TemporaryDirectory(prefix="git-push-", dir=private_root) as staging:
        root = Path(staging).resolve()
        git(root, "check-ref-format", branch_ref)
        repo = import_candidate(root, worktree, commit)
        if before_push is not None:
            before_push(root, repo)
        git(repo, "push", "--no-follow-tags", "--recurse-submodules=no",
            "--", remote, f"{commit}:{branch_ref}")

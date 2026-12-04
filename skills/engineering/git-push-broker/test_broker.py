import http.client
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import unittest

import broker


def git(directory, *args):
    return subprocess.check_output(
        ["git", "-C", str(directory), *args], stderr=subprocess.DEVNULL, text=True
    ).strip()


class PushBrokerTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(tmp).resolve()
        self.work = self.root / "work"
        self.work.mkdir()
        self.remote = self.root / "remote"
        self.remote.mkdir()
        git(self.remote, "init", "--bare", "--initial-branch=main")
        git(self.work, "init", "--initial-branch=main")
        git(self.work, "config", "user.name", "Fixture")
        git(self.work, "config", "user.email", "fixture@example.invalid")
        self.base = self.commit("base")
        self.tip = self.commit("tip")
        git(self.remote, "symbolic-ref", "HEAD", "refs/heads/feature/own")
        runner = self.root / "push"
        runner.write_text(
            "#!/bin/sh\n"
            'exec git -C "$1" push --no-follow-tags --recurse-submodules=no -- "$2" "$3:$4"\n'
        )
        runner.chmod(0o700)
        self.config = self.root / "policy.json"
        self.assignments = self.root / "assignments.json"
        self.approvals = self.root / "approvals.json"
        self.settings = {
            "other_branches": "approval",
            "protected_branches": ["release/*"],
            "remote": str(self.remote),
            "runner": str(runner),
        }
        self.orca_state = {
            "path": str(self.work), "project": "git:example/project",
            "instance": "instance-1", "branch": "refs/heads/feature/own",
            "startup": "wait-for-setup",
        }
        self.save_config()
        broker.assign(self.assignments, self.work, self.orca)

    def orca(self, workdir):
        if Path(self.orca_state["path"]) != workdir:
            raise subprocess.CalledProcessError(1, "orca")
        return dict(self.orca_state)

    def save_config(self):
        self.config.write_text(json.dumps({"repos": {"git:example/project": self.settings}}))
        self.config.chmod(0o600)

    def commit(self, message):
        git(self.work, "commit", "--allow-empty", "-m", message)
        return git(self.work, "rev-parse", "HEAD")

    def request(self, path, *, method="POST", workdir=None, body=None, headers=None):
        with broker.server(0, self.config, self.assignments, self.approvals, workdir or self.work, self.orca) as server:
            left, right = socket.socketpair()
            with left, right:
                thread = threading.Thread(target=server.finish_request, args=(right, ("local", 0)))
                thread.start()
                client = http.client.HTTPConnection("localhost", timeout=5)
                client.sock = left
                left.settimeout(5)
                try:
                    client.request(method, path, body, headers or {})
                    response = client.getresponse()
                    self.last_body = response.read()
                    return response.status
                finally:
                    client.close()
                    thread.join(timeout=5)

    def auto(self, branch, sha=None):
        return f"/push?commit={sha or self.tip}&branch={branch}"

    def approved(self, branch):
        return f"/approve/{self.tip}/{branch}"

    def test_assigned_branch_pushes_and_non_fast_forward_leaves_remote_unchanged(self):
        self.assertEqual(self.request(self.auto("feature/own")), 200)
        self.assertEqual(self.request(self.auto("feature/own", self.base)), 409)
        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/feature/own"), self.tip)

    def test_other_branch_needs_approval_unless_repo_is_configured_open(self):
        self.assertEqual(self.request(self.auto("feature/peer")), 403)
        self.assertEqual(self.request(self.approved("feature/peer")), 403)
        self.assertEqual(broker.approve(self.config, self.assignments, self.approvals, self.work, self.tip, "feature/peer", self.orca)[0], 200)
        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/feature/peer"), self.tip)
        self.settings["other_branches"] = "automatic"
        self.save_config()
        self.assertEqual(self.request(self.auto("feature/another")), 200)

    def test_approval_lasts_for_the_branch_of_one_worktree(self):
        self.assertEqual(broker.approve(
            self.config, self.assignments, self.approvals, self.work, self.tip, "feature/peer", self.orca
        )[0], 200)
        later = self.commit("later")
        self.assertEqual(self.request(self.auto("feature/peer", later)), 200)
        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/feature/peer"), later)

    def test_approval_covers_one_branch_and_one_orca_instance(self):
        self.assertEqual(broker.approve(
            self.config, self.assignments, self.approvals, self.work, self.tip, "feature/peer", self.orca
        )[0], 200)
        self.assertEqual(self.request(self.auto("feature/other", self.tip)), 403)
        self.orca_state.update(instance="instance-2", branch="refs/heads/feature/next")
        broker.assign(self.assignments, self.work, self.orca)
        self.assertEqual(self.request(self.auto("feature/peer", self.tip)), 403)

    def test_writable_approval_store_does_not_authorize(self):
        self.assertEqual(broker.approve(
            self.config, self.assignments, self.approvals, self.work, self.tip, "feature/peer", self.orca
        )[0], 200)
        self.approvals.chmod(0o622)
        later = self.commit("later")
        self.assertEqual(self.request(self.auto("feature/peer", later)), 403)
        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/feature/peer"), self.tip)

    def test_assigned_only_and_unknown_worktrees_cannot_publish(self):
        self.settings["other_branches"] = "deny"
        self.save_config()
        self.assertEqual(self.request(self.approved("feature/peer")), 403)
        self.assertEqual(self.request(self.auto("feature/own"), workdir=self.root), 403)
        self.assertEqual(git(self.remote, "for-each-ref", "--format=%(refname)"), "")

    def test_protected_invalid_and_mutated_requests_do_not_publish(self):
        for path in (
            self.approved("main"), self.approved("release/1.0"),
            self.approved("refs/tags/test"), self.approved("feature/x:refs/heads/main"),
            self.auto("feature/own", "0" * 40), self.auto("feature/own") + "&force=true",
            self.auto("feature/own") + "&branch=feature/peer",
        ):
            with self.subTest(path=path):
                self.assertIn(self.request(path), (400, 403))
        self.assertEqual(broker.approve(self.config, self.assignments, self.approvals, self.work, self.tip, "release/1.0", self.orca)[0], 403)
        self.assertEqual(self.request(self.auto("feature/own"), body=b"anything"), 400)
        self.assertEqual(git(self.remote, "for-each-ref", "--format=%(refname)"), "")

    def test_failed_host_hook_leaves_remote_unchanged(self):
        self.assertEqual(self.request(self.auto("feature/own", self.base)), 200)
        hook = self.work / ".git/hooks/pre-push"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o700)
        self.assertEqual(self.request(self.auto("feature/own")), 409)
        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/feature/own"), self.base)

    def test_browser_push_and_writable_policy_do_not_publish(self):
        self.assertEqual(self.request(self.auto("feature/own"), headers={"Origin": "https://example.invalid"}), 403)
        self.config.chmod(0o622)
        self.assertEqual(self.request(self.auto("feature/own")), 403)
        self.assertEqual(git(self.remote, "for-each-ref", "--format=%(refname)"), "")

    def test_assignment_comes_from_orca_and_is_never_rewritten_for_the_same_worktree(self):
        self.orca_state["branch"] = "refs/heads/feature/switched"
        with self.assertRaises(ValueError):
            broker.assign(self.assignments, self.work, self.orca)
        self.assertEqual(self.request(self.auto("feature/switched")), 403)
        self.assertEqual(self.request(self.auto("feature/own")), 200)

    def test_new_orca_worktree_at_same_path_gets_a_fresh_assignment(self):
        self.orca_state.update(instance="instance-2", branch="refs/heads/feature/next")
        self.assertEqual(self.request(self.auto("feature/own")), 403)
        broker.assign(self.assignments, self.work, self.orca)
        self.assertEqual(self.request(self.auto("feature/next")), 200)
        self.assertEqual(git(self.remote, "for-each-ref", "--format=%(refname)"), "refs/heads/feature/next")

    def test_assignment_requires_wait_for_setup_a_branch_and_the_same_path(self):
        store = self.root / "other-assignments.json"
        for change in (
            {"startup": "start-immediately"}, {"branch": "HEAD"},
            {"branch": "refs/heads/main..x"}, {"path": str(self.root)},
        ):
            with self.subTest(change=change):
                state = {**self.orca_state, **change}
                with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                    broker.assign(store, self.work, lambda _: state)
        self.assertFalse(store.exists())

    def test_missing_or_mismatched_assignment_or_unreachable_orca_disables_push(self):
        for change in ({"project": "git:example/other"}, {"path": str(self.root)}):
            with self.subTest(change=change):
                saved = dict(self.orca_state)
                self.orca_state.update(change)
                self.assertEqual(self.request(self.auto("feature/own")), 403)
                self.orca_state = saved
        self.assignments.write_text("{}")
        self.assertEqual(self.request(self.auto("feature/own")), 403)
        self.assertEqual(self.request("/status", method="GET"), 200)
        self.assertIn(b"disabled", self.last_body)
        self.assertEqual(self.request("/health", method="GET"), 200)
        self.assertEqual(git(self.remote, "for-each-ref", "--format=%(refname)"), "")

    def test_policy_credential_helper_reaches_only_the_runner(self):
        log = self.root / "helper.log"
        runner = Path(self.settings["runner"])
        runner.write_text(f'#!/bin/sh\nprintf "%s" "$GIT_PUSH_CREDENTIAL_HELPER" > "{log}"\n')
        self.settings["credential_helper"] = "!/bin/false"
        self.save_config()
        self.assertEqual(self.request(self.auto("feature/own")), 200)
        self.assertEqual(log.read_text(), "!/bin/false")

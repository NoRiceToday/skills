# Policy-controlled Git pushes

The broker publishes one commit to one branch for an agent session that Orca
started in a worktree. Pushes stay disabled unless the host recorded a branch
assignment for that worktree and configured a policy for its repository. The
broker does not create worktrees, edit Git identity, or install hooks.

## Setup

1. In Orca, for each repository in the policy, append
   `python3 -IB ~/.config/agents/skills/git-push/broker.py assign` to the setup
   script and make agents wait for setup.
2. Run `install.sh`. It installs a host-owned copy to
   `~/.config/agents/skills/git-push`, writes an empty
   `~/.config/omac/git-push-policy.json` if one is missing, and re-registers the
   skill with omac.

Restart running agent sessions afterwards.

## Branch assignment

`broker.py assign` runs as part of Orca's setup, before the agent starts. It
records the branch, Orca worktree instance and Orca project from Orca, not from
the checkout, in `~/.config/omac/git-push-assignments.json`. It refuses projects
whose agents start without waiting for setup, and never changes the assignment
of an existing Orca worktree. A failed assignment does not block the agent;
pushes stay disabled.

On each request, the broker compares the session's worktree with the current
Orca instance and project. A missing or mismatched assignment, or an
unreachable Orca, disables pushes.

## Policy

`~/.config/omac/git-push-policy.json` holds one entry per Orca project ID:

```json
{
  "repos": {
    "git:github.com/owner/project": {
      "other_branches": "approval",
      "protected_branches": ["develop", "release/*"],
      "remote": "git@github.com:owner/project.git",
      "runner": "/absolute/path/to/trusted-push-runner",
      "credential_helper": "!/opt/homebrew/bin/gh auth git-credential"
    }
  }
}
```

The assigned branch does not need confirmation. For other branches,
`other_branches` is `deny`, `approval`, or `automatic`. `main`, `master`, and the
protected patterns are blocked even with confirmation. `credential_helper` is
optional; the runners ignore all other host and repository Git configuration.
Policy and assignments are read on every request.

## Approval

An approval is a host action for one worktree and one branch:

```sh
python3 -IB ~/.config/agents/skills/git-push/broker.py approve WORKTREE COMMIT BRANCH
```

It records the branch for that Orca worktree, bound to the worktree's project
and Orca instance, and pushes that commit. Later pushes from the same worktree
to the same branch need no new approval; another branch, or a new Orca instance
at the same path, needs its own. The record lives in
`~/.config/omac/git-push-approvals.json`. No sandbox HTTP request can claim
approval.

## Runner boundary

The runner receives four arguments: `WORKTREE REMOTE COMMIT FULL_BRANCH_REF`. It
must publish precisely that update through a normal non-forced push, check the
applicable protected-target rules, and run any required repository gate. The
config and executable must be host-owned and stored outside all agent-writable
locations. Only the facade may reach the listening port from the sandbox.

Do not configure a runner that invokes unsandboxed Git or a build on an
agent-writable checkout. Git configuration, hooks, and scripts called by hooks
can execute checkout-controlled code.

Use `git-bundle-push` for repositories without a local pre-push check. It
imports the requested commit into a private Git repository and publishes only
the configured branch update.

### Custom runners

A runner can import `publish_git` from `bundle_runner.py` and pass a
`before_push` callback for repository-specific checks. The callback receives the
private staging root and the imported repository, so checks run outside the
agent-writable checkout. Keep the staging root (`~/.config/omac/git-push-staging`)
outside every agent-writable location.

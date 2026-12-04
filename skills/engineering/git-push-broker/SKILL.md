---
name: git-push-broker
description: >-
  Policy-controlled Git pushes for agent sessions that Orca started in a
  worktree: publish one commit to one branch through a host broker, with
  approvals that last per worktree and branch. Use when an agent must push
  from an Orca worktree instead of asking the operator to push.
---

# git-push-broker

A host broker publishes one commit to one branch for this worktree. It pushes
the branch Orca assigned to this worktree without asking. Other branches need
the operator's approval once per worktree and branch; protected branches are
refused.

## Prepare the bundle

Check that `HEAD` is the requested commit, then run:

```sh
mkdir -p .git-push
git bundle create ".git-push/$(git rev-parse HEAD).bundle" HEAD
```

Do not stage the bundle in Git.

## Submit the push

Send a bodyless `POST $OMAC_GIT_PUSH_BASE/push?commit=<full-commit-id>&branch=<branch>`
with `Accept: text/event-stream`. With `curl`, use `--no-buffer` and the
`X-Omac-Facade-Token` header.

The initial HTTP status only opens the stream. Report success only when the
final `result` event contains `"status": 200`. If the stream closes before the
result, check the remote ref before retrying.

## Host approval

If the result asks for host approval, give the operator this command with the
worktree path, full commit ID, and target branch filled in:

```sh
python3 -IB ~/.config/agents/skills/git-push/broker.py approve WORKTREE COMMIT BRANCH
```

The approval covers that branch for that worktree; later pushes to it need no
new approval. Another branch, or a new Orca worktree at the same path, needs
its own.

If the result says there is no trusted push configuration, the worktree has no
host-recorded branch assignment. Tell the operator instead of retrying.

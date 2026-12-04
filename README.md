# Sajjad Ahmad — Agent Skills

[![skills.sh](https://skills.sh/b/NoRiceToday/skills)](https://skills.sh/NoRiceToday/skills)

Curated agent skills I've used internally and promoted on approval. Each skill
has been battle-tested in real workflows before it ships here.

## What's inside

**Review suite.** `adversarial-review` fans out eight lenses over a diff — code
quality, tests, security, performance, docs, decision conformity, complexity, and
comment placement — and synthesizes one handover. Each lens also works standalone.

**Engineering skills.** MR/PR creation, forge access for GitHub and GitLab, issue
context, review-comment publishing, retrospectives, agent-memory cleanup, learning a
codebase by reading it, and a policy-controlled push broker.

**HTML output.** `explain-html` and `review-report-html` turn an explanation or a
review handover into a single-file page; `html-visuals` holds their shared look and
picture blocks.

**Agents.** `adversarial-reviewer` is the subagent form of the review suite. It is
installed by the Claude Code plugin; `npx skills` installs skills only.

## Quickstart

Install via the [skills.sh](https://skills.sh) CLI (works with Claude Code,
Cursor, Codex, Windsurf, Gemini, and other agent harnesses):

```bash
npx skills@latest add NoRiceToday/skills
```

Pick the skills you want, and which coding agents to install them on. Done.

## Install as a Claude Code plugin

Prefer a plug-and-play install that updates when I ship a new version? These
skills also ship as a native [Claude Code plugin](https://code.claude.com/docs/en/plugins).

Inside Claude Code:

```
/plugin marketplace add NoRiceToday/skills
/plugin install noricetoday-skills@noricetoday
```

Or from your shell:

```bash
claude plugin marketplace add NoRiceToday/skills
claude plugin install noricetoday-skills@noricetoday
```

## Versioning

This repo uses [Changesets](https://github.com/changesets/changesets) for
versioning and a GitHub-linked changelog. Maintainers add a changeset per
promoted skill and run `npm run version` to cut a release.

## License

MIT — see [LICENSE](./LICENSE).

# Working on this repo

This repo is the harness itself. Files under `template/` ship to every project that
uses it; everything else is for maintaining it. These rules apply here, not in projects.

- **Local trace review:** When asked to review local agent sessions, follow [TRACES.md](TRACES.md).
- **Changing a rule:** edit `template/`, and in the same PR add or update its rationale:
  the comment under it in `template/AGENTS.md` (new rules take the next unused id),
  or its line in `RATIONALE.md` for other files. Before adding a rule, try the REVIEW.md test: would a current
  frontier model get this wrong without it? Prefer cutting or moving (to
  `PROJECT_CONFIG.md` or an on-demand file) over adding.
- **Version:** any PR that changes `template/` bumps `VERSION` by one and adds a
  `CHANGELOG.md` line (version, date, PR, what changed). CI enforces the bump. Start the text with `Urgent:`
  only for a fix that projects must not wait up to a week for.
- **Choices:** keep shared instructions coding-agent agnostic; record choices in
  `template/PROJECT_CONFIG.md`, runtime procedures in explicitly selected adapters,
  and provider procedures in on-demand docs. Project-specific rules stay in projects.
- **Style:** one lean sentence per instruction, stating the intent. Rely on the consuming
  model's judgment for the details, and leave project specifics to each project.
- **Budget:** CI caps `template/AGENTS.md` and `template/PROJECT_CONFIG.md`, which load every session, by word count (`.github/workflows/budget.yml`).
  Raise a cap only deliberately, with the reason in the PR.
- **Parsed strings:** the `harness` CLI reads "Set during setup", `**Merge policy:**`, `**Harness updates:**`, `**Required CI check:**`,
  `**Maintenance tracking issue:**`, the "## <List>: ... <N> or more days ago" headings in
  `template/docs/MAINTENANCE.md`, "<List> last completed:" in the tracking issue, `· Urgent:` in `CHANGELOG.md`, and a tracking-issue label containing "audit". Change them only together with the `harness` CLI.
- **Preview:** from a project that uses the harness, run
  `HARNESS_SYNC_SOURCE=<this checkout>/template harness diff`.
- **harness CLI:** standard-library Python only. Before merging a change, test `init`
  in a scratch git repo and `check`/`diff` in a real project.
- **Public:** no PII, hostnames, secrets, or project specifics anywhere in this repo.
- **Delivery:** branch and PR; squash-merge when CI passes. Merging publishes to every
  project on its next `check`: `auto` projects apply it without asking, `approve` projects ask first.
- **Models:** when asked, or 7 or more days after the date here (last run 2026-12-18), a Haiku-class subagent lists the current top Claude, OpenAI, and Gemini models with sources; propose any tier change in `template/PROJECT_CONFIG.md` to the operator before editing, and update the date. A new model generation, or a quarter since the last `REVIEW.md` log row, also triggers `REVIEW.md`; a point release does not.
- **Maintenance (monthly, or when touching these files):** README's file table matches
  the tree; every rule in `template/` has a rationale; no rule is duplicated
  across template files; shared instructions contain no runtime-specific procedures, adapter and provider
  docs have explicit load triggers, and nothing private appears; `INSTALL.md` still matches how the `harness` CLI behaves.

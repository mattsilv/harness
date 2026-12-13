# harness

A small, project-agnostic rule set for AI coding agents (Claude Code, Codex, anything
that reads `AGENTS.md`), plus the `harness` CLI, which copies it into repos and keeps
them up to date without overwriting local edits.

```mermaid
flowchart LR
  H((Harness)) -->|harness CLI| P
  subgraph P[Your project]
    A[Rules<br>AGENTS.md]
    C[Config<br>PROJECT_CONFIG.md]
    V[Vendors<br>secrets, hosting, database]
    M[Maintenance<br>weekly triage, monthly audit]
    L[Language rules<br>read on demand]
  end
  A -. reads .-> C
  C --- V
  A -. follows .-> M
  A -. links .-> L
```

## What's here

| Path | Purpose | Copied into projects? |
|---|---|---|
| [`template/AGENTS.md`](template/AGENTS.md) | The rules. Loaded in full every session. | yes |
| [`template/PROJECT_CONFIG.md`](template/PROJECT_CONFIG.md) | Per-project defaults; values marked "Set during setup" must be answered. | yes |
| [`template/docs/runtime-adapters/`](template/docs/runtime-adapters/) | Tool-specific instructions; load only the adapter mapped to the active coding agent in project config. | yes |
| [`template/docs/SECRETS.md`](template/docs/SECRETS.md) | Secret-entry and provider procedures, loaded only for secrets work. | yes |
| [`template/docs/MAINTENANCE.md`](template/docs/MAINTENANCE.md) | The recurring maintenance audit. | yes |
| [`template/docs/kaizen/*.md`](template/docs/kaizen/) | One kaizen prompt per category, run by the weekly maintenance item for the categories listed in project config. | yes |
| [`template/docs/RUNBOOK.md`](template/docs/RUNBOOK.md) | Skeleton for the project's working commands and known vendor errors, read on demand. | yes |
| [`template/docs/FRONTEND.md`](template/docs/FRONTEND.md) | Optional visual sitemap, committed screenshots, and pre-ship review, enabled in project config. | yes |
| [`template/docs/CI.md`](template/docs/CI.md) | The required merge check, and a checklist for CI workflows, runner storage, and runner capacity when many agents merge in parallel, read on demand. | yes |
| [`template/docs/languages/*.md`](template/docs/languages/) | Language-specific rules, read on demand. | yes |
| [`template/scripts/`](template/scripts/) | `pr-wait.sh` (wait for a PR to merge and its base-branch runs to finish, stop on a conflict or failure) and `overlap-check.sh` (files another open PR or worktree also changes), linked from the runbook. | yes |
| [`template/.github/workflows/checks.yml`](template/.github/workflows/checks.yml), [`template/scripts/checks.sh`](template/scripts/checks.sh) | Default required `checks` job: secret scan, Markdown links, stack lint and tests. Added only when no workflow provides the check. | when absent |
| [`template/scripts/ui-capture.mjs`](template/scripts/ui-capture.mjs) | Batch capture CLI and freshness check for the optional frontend workflow. | yes |
| [`VERSION`](VERSION), [`CHANGELOG.md`](CHANGELOG.md) | Harness version (one integer, bumped per template change) and one line per version. | no |
| [`INSTALL.md`](INSTALL.md) | Steps an agent follows to install the harness into a repo. | no |
| [`harness`](harness) | CLI that installs and updates the template in a repo (`harness-sync` is an alias). | no |
| [`tests/`](tests/) | Fixture tests for the template scripts, run in CI. | no |
| [`TRACES.md`](TRACES.md) | Find local coding-agent sessions for a private harness review. | no |
| [`REVIEW.md`](REVIEW.md) | Brief for a model reviewing and lightening this harness, plus the review log. | no |
| [`EVAL.md`](EVAL.md) | Harness evaluation: fixed prompts and how to run them (issue #13). | no |
| [`eval/check.mjs`](eval/check.mjs) | Evaluator: fixed to-do checks and source counts for one run. | no |
| [`eval/compare.py`](eval/compare.py) | Bounded, isolated baseline/candidate smoke comparison; see EVAL.md. | no |
| [`eval/delivery.mjs`](eval/delivery.mjs) | Evaluator-owned delivery checks against a pinned initial commit. | no |
| [`eval/candidates/`](eval/candidates/) | Experimental helpers retained for evaluation, not adopted project rules. | no |
| [`eval/run.sh`](eval/run.sh) | Runs one EVAL.md task in a fresh headless agent session, then checks it. | no |
| [`eval/fixture/`](eval/fixture/) | Baseline to-do app that the update task starts from. | no |
| [`eval/runs/`](eval/runs/) | Saved evaluation notes, checks, usage, diffs, and screenshots. | no |
| [`eval/results.jsonl`](eval/results.jsonl) | One evaluator record per stored run. | no |
| [`RATIONALE.md`](RATIONALE.md) | Why each rule outside `template/AGENTS.md` exists; AGENTS.md rules carry theirs inline. | no |
| [`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md) | Rules for agents working on this repo itself. | no |
| [`.github/workflows/budget.yml`](.github/workflows/budget.yml) | CI word budget for `template/AGENTS.md`. | no |
| [`LICENSE`](LICENSE) | MIT. | no |

## Default operating procedure

What one task looks like under the defaults. Each project names its models and effort per tier in
[`PROJECT_CONFIG.md`](template/PROJECT_CONFIG.md); rules refer to tiers (T1–T3), never to models.

1. **Load context.** Read project configuration and only the active coding agent's adapter.
2. **Define completion.** Connect the task to the project goal, adding a feature goal when useful. Define observable acceptance criteria.
3. **Implement and verify.** Plan and delegate when risk or isolation warrants it. Correct failures without routine continuation prompts; stop at the existing approval, blocker, and failure limits.
4. **Review and deliver.** Obtain independent review, unless the project's review exemption covers the change, and follow the project's merge policy. A passing result must refer to the candidate revision being delivered.
5. **Stop or hand off.** Finish one verified task. Preserve criteria, revision, evidence, blockers, and next action before handoff. Record unrelated discoveries without starting them.

The shared harness describes required outcomes. An adapter contains only procedures
specific to its coding agent. Product requirements and commands stay with the project.
A prompt cannot restart an exited process; this release adds no executable supervisor.

## How agents load it (why it's split this way)

- **Always loaded:** in a project, `AGENTS.md` (and in Claude Code, `CLAUDE.md`, which imports `@AGENTS.md` and `@docs/runtime-adapters/claude-code.md`)
  goes into the context of every session in full. `@` imports and build steps that
  concatenate files don't save context; they only change how the rules are authored.
- **On demand:** a plain link costs nothing until the agent opens it. `AGENTS.md`
  points to `docs/languages/<language>.md` with an explicit trigger ("before editing
  code in a language"), so Python rules don't ride along in a TypeScript session.
- **Rule of thumb:** every-task rules go in `AGENTS.md`; rules that apply only when a
  trigger fires go in a linked file. Add your own language by dropping in
  `docs/languages/<language>.md`. The `harness` CLI leaves files it doesn't own alone.

Only the active runtime loads its adapter: `CLAUDE.md` is read only by Claude Code and imports `@docs/runtime-adapters/claude-code.md`, while other runtimes read `AGENTS.md` and `PROJECT_CONFIG.md` without loading it. Codex and OpenCode need no adapter until they need a tool-specific procedure. Keep shared policy out of adapters.

## Adopt it

Tell your coding agent: **"Follow INSTALL.md in github.com/mattsilv/harness."**
The rest of this section is the manual version.

With the `harness` CLI (needs Python 3.9+ and git; `gh` for the optional checks):

```bash
git clone https://github.com/mattsilv/harness ~/gh/harness
ln -sf ~/gh/harness/harness ~/.local/bin/harness
cd your-repo && harness init   # never overwrites existing files
```

Without it: copy `template/` into your repo and add `@AGENTS.md` and `@docs/runtime-adapters/claude-code.md` to `CLAUDE.md`.

```bash
harness init          # new or existing repo: write missing files, record baseline
harness check         # silent unless the harness changed, config is unset, conflicts remain, or maintenance is overdue
harness diff          # what the harness changed since this repo last applied it
harness apply [path]  # 3-way merge harness changes into local files, keeping local edits
harness audit [n]     # operator-only: how often harness behaviors fired in recent local sessions
```

- **Baseline:** `.harness/base/<path>` holds the harness text last applied. Commit it.
  `diff` compares harness to harness, so local additions never show as noise.
- **Updates:** `PROJECT_CONFIG.md` **Harness updates** is `auto` by default (also when the
  line is missing). Respect task limits and leave the update PR open unless auto-merge is verified. With
  `approve`, the agent shows `diff`, summarizes, and runs `apply` after the operator says yes.
- **Unset values:** any `PROJECT_CONFIG.md` line still reading "Set during setup" is
  reported every session until answered.
- **Maintenance:** `check` reads the tracking issue named in `PROJECT_CONFIG.md` (via
  `gh`, uncached) and nags when a weekly or monthly list in `docs/MAINTENANCE.md` is due, with the
  open-issue count on the weekly one.
- **CI gate:** `check` confirms a workflow provides the Required CI check and the default
  branch requires it (classic protection or a ruleset, via `gh`), printing the fix when not;
  under `auto` it also says to treat merges as `on-request`. `init` and `apply` add the default
  workflow only when no workflow provides the check ([`template/docs/CI.md`](template/docs/CI.md)).
- **Session start:** run `harness check` from a Claude Code `SessionStart` hook
  (e.g. `git rev-parse --git-dir >/dev/null 2>&1 && harness check || true`), or
  use the runtime’s global instructions. Verify separately in Claude Code, Codex, agy,
  and OpenCode CLI where installed. A quiet check is normal, so inspect the tool call or hook log.
- **Audit:** counts tool inputs from local Claude Code, Codex, agy and OpenCode CLI
  sessions, up to `n` per runtime (default 15). Hooks may be invisible. See [local traces](TRACES.md) for paths and coverage.
- **Fork:** set `HARNESS_SYNC_REPO` to your fork's clone URL.

## Change it

Open a PR against `template/`. Preview its effect on a project before merging:

```bash
cd your-repo && HARNESS_SYNC_SOURCE=/path/to/harness-branch/template harness diff
```

Every rule in `template/AGENTS.md` is one bullet followed by an HTML comment with its
id, why, source, and latest review; the CLI strips those comments before projects get
the file. Rules in other template files get a line in `RATIONALE.md`. CI fails if `template/AGENTS.md` grows past
its word budget (`.github/workflows/budget.yml`); raising the budget is a deliberate
edit in the same PR.

When a new frontier model ships, or once a quarter, give a model this repo and ask it
to follow [REVIEW.md](REVIEW.md).

Everything here is public: no PII, hostnames, or project specifics.

# Install the harness into a repo

Instructions for a coding agent. The operator only needs to say "Follow INSTALL.md
in github.com/mattsilv/harness" from inside the target repo. Works for new and
existing repos; nothing is overwritten.

1. **Get the `harness` CLI.** If `command -v harness` finds nothing:
   `git clone https://github.com/mattsilv/harness ~/gh/harness` (or `git -C ~/gh/harness pull`
   if it exists), then `ln -sf ~/gh/harness/harness ~/.local/bin/harness`.
2. **Branch.** Work on a new branch (or worktree) from a freshly fetched default branch.
3. **Run `harness init`** at the repo root.
4. **Merge existing files.** For each file init reports as already existing, merge the
   harness version from `.harness/base/<path>` into it by hand. Keep project-specific
   content; remove anything the harness duplicates. Where they contradict, don't
   choose: list the conflicts for the operator.
5. **Runtime routing:** confirm the adapter mapping in `PROJECT_CONFIG.md` matches the coding agents in use. Load only the active match. For Claude Code, keep `CLAUDE.md` importing `@AGENTS.md` and `@docs/runtime-adapters/claude-code.md`; do not import other runtimes' adapters.
6. **Configure.** Ask the operator for every `PROJECT_CONFIG.md` value marked "Set during
   setup", and for any default that doesn't match this repo (stack, secrets project).
   Propose a one-sentence project goal from existing docs for the operator to confirm.
   Record the answers. Don't guess. If init added `.github/workflows/checks.yml`, add the
   stack's steps per `docs/CI.md`. `harness check` then reports whether the default branch
   requires the check and prints the command; ask the operator before running it (a
   permission change). `auto` merge only takes effect once it does; otherwise record
   `on-request`. Don't require branches to be up to date: that setting makes every
   merge re-run every open PR's check, and CI runs again on the default branch after each
   merge anyway. Also enable the repo setting "Allow auto-merge", which `auto` needs to
   merge green PRs without anyone waiting.
7. **Languages.** If the repo uses a language with no `docs/languages/<language>.md`,
   tell the operator. Don't write one unasked.
8. **Ship.** Commit only what init created or you changed (`AGENTS.md`, `CLAUDE.md`,
   `PROJECT_CONFIG.md`, `docs/MAINTENANCE.md`, `docs/kaizen/`, `docs/RUNBOOK.md`, `docs/FRONTEND.md`, `docs/CI.md`, `docs/runtime-adapters/`, `docs/languages/`, `scripts/`, `.github/workflows/checks.yml` if created, `.harness/`), not
   unrelated files already in `docs/`, and open a PR. Merge per the merge policy just recorded.
9. **Verify.** After the PR merges and the operator has approved requiring the check, `harness check` prints nothing. If `docs/README.md` exists, it links the
   pages init created (init names any it doesn't).
10. **Session startup.** Once per runtime on each machine, verify in a fresh session
    that `harness check` runs and its notices reach the agent (see README, Session start).
    Report missing setup. Don't edit global settings unasked.

## Upgrade procedure moves

When `harness apply` moves procedures out of PROJECT_CONFIG.md, preserve project edits.
Move local secret-entry or provider procedures into docs/SECRETS.md before resolving
configuration conflicts; retain the configured provider, location, and procedure link.
Keep CLAUDE.md custom instructions and its existing shared-rule import. Index new
docs and adapters in the project docs index. Do not replace a conflicted file wholesale.

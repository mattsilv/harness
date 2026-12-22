# Install the harness into a repo

Instructions for a coding agent. The operator only needs to say "Follow INSTALL.md
in github.com/mattsilv/harness" from inside the target repo. Works for new and
existing repos. Plain init preserves existing files.

For an independently released harness, follow [the organization workflow](README.md#maintaining-an-independent-organization-harness)
instead of steps 1 and 3. Use the organization's reviewed CLI and source. The optional
`--approve` flag explicitly sets the project update policy, including in an existing configuration.

1. **Get the `harness` CLI.** If `command -v harness` finds nothing:
   `git clone https://github.com/mattsilv/harness ~/gh/harness` (or `git -C ~/gh/harness pull`
   if it exists), then `ln -sf ~/gh/harness/harness ~/.local/bin/harness`.
2. **Branch.** Work on a new branch (or worktree) from a freshly fetched default branch.
3. **Run `harness init`** at the repo root.
4. **Merge existing files.** For each file init reports as already existing, merge the
   harness version from `.harness/base/<path>` into it by hand. Keep project-specific
   content; remove anything the harness duplicates. Where they contradict, don't
   choose: list the conflicts for the operator.
   If setup reports a pending merge, run `harness diff` and, after approval,
   `harness apply` once the files are reconciled.
5. **Runtime routing:** confirm the adapter mapping in `PROJECT_CONFIG.md` matches the coding agents in use. Load only the active match. For Claude Code, keep `CLAUDE.md` importing `@AGENTS.md` and `@docs/runtime-adapters/claude-code.md`; do not import other runtimes' adapters.
6. **Configure.** Ask the operator for every `PROJECT_CONFIG.md` value marked "Set during
   setup", and for any default that doesn't match this repo (stack, secrets project).
   Record a project goal if supplied. Never wait for one.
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
11. **Cloud sessions (Claude Code on the web and Projects), if used.** The CLI on your machine
    is not there. Give the operator these lines for the cloud environment's setup script:

    ```bash
    git clone -q --depth 1 https://github.com/mattsilv/harness /opt/harness
    ln -sf /opt/harness/harness /usr/local/bin/harness
    ```

    A single-repository session runs a `SessionStart` hook from the repo's `.claude/settings.json`.
    Project threads run no repository hooks, so also ask the operator to add "Run `harness check`
    at the start of repository work" to the project's instructions.

## Upgrade procedure moves

When `harness apply` moves procedures out of PROJECT_CONFIG.md, preserve project edits.
Move local secret-entry or provider procedures into docs/SECRETS.md before resolving
configuration conflicts; retain the configured provider, location, and procedure link.
Keep CLAUDE.md custom instructions and its existing shared-rule import. Index new
docs and adapters in the project docs index. Do not replace a conflicted file wholesale.

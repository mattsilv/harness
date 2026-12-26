# Rationale

Why each rule in `template/` exists. Projects never receive this file. [REVIEW.md](REVIEW.md) uses it to tell load-bearing rules from leftovers.

"Unknown" means no failure was recorded when the rule was written. Those rules are
first in line for cutting unless a reviewer finds evidence they're needed. Add a
line in the same PR whenever you add or change a rule.

## AGENTS.md

Each rule's id, why, source, and latest review sit in an HTML comment under the rule in
[`template/AGENTS.md`](template/AGENTS.md). The `harness` CLI strips those comments
before projects receive the file, and CI checks every rule has a unique id, a why, and a source.

## PROJECT_CONFIG.md

| Rule | Why | Source |
|---|---|---|
| Project goal | An optional sentence guides decisions across sessions without blocking setup or interrupting routine work. | operator, 2026-12 |
| Harness updates: `auto` by default | Projects fell behind the harness because every update waited for the operator's approval; the operator made applying automatic and opt-out. Setup lines are separated by blank lines so adding new keys does not trigger adjacent-line 3-way merge conflicts (5 conflicts across 4 repos in 3 days, 2026-11). | operator, 2026-11 |
| Harness updates: `harness check` waits 7 days between `auto` updates, unless a missed release is marked `Urgent:` in the changelog | 25 releases in 28 days became about 50 merged update PRs across 11 repos (counted by title), some with nothing the repo could use. The wait lives in the CLI, so no project file changes. It counts from the date in `.harness/installed.json`, not git history, which a shallow cloud clone lacks. Pins, previews, and `approve` never wait. | operator, 2026-12 |
| Merge policies: `auto` merges without asking | An agent under `auto` still asked the operator before each merge. | incident, 2026-09 |
| Merge policies: `auto` turns on auto-merge once required review passes | A subagent waited in a CI poller to merge by hand, stopped, and left a green PR unmerged overnight. "The moment the PR opens" raced the independent review: agents toggled auto-merge off and on, and one PR merged before its review (2026-11). | incident, 2026-09 |
| Merge policies: `auto` only with required CI | `auto` merge without required checks would deploy unverified code. `harness check` enforces it. | design |
| Merge policies: explained in docs/CI.md, not here | The explainer sat beside each project's recorded setup lines and changed in many versions, so 5 of about 9 sampled `harness apply` runs hit merge conflicts there. | transcript review, 2026-11 |
| Required CI check: one named check, default `checks`, `none` opts out | `harness check` must know which check to look for; a project on `auto` had no CI and was told only to "require CI", with no workflow or command. `none` lets plan-limited private repos stop the notice. | operator, 2026-11 |
| Model tiers: defaults for delegated planning | Model selection must not force a separate planning task for bounded work. | operator, #71 |
| Model tiers: runtime-specific defaults and a separate PR-review default | Model recommendations evolve by role and runtime; changing the review model must not change research and testing defaults. | operator, 2026-10 |
| Review exemption: docs or copy changes under about 100 lines, on by default, `none` opts out | The replay data in the review-brief row showed PRs under 100 lines rarely produced a fix, and one project over-reviewed trivial follow-up commits. Code changes stay reviewed because reviews found real bugs in every project. The agent classifies its own change, so config, CI, agent instruction files, and anything needing approval are never exempt, and the exemption needs a required CI check so an exempt change is never unverified. It replaces the brief's diff-only review. A top-level line set apart by blank lines, so adding it does not conflict with edited neighbors. No eval run. | operator, 2026-12 |
| Model tiers: review brief | In 106 reviews across projects (14 days), tool time was 6–20% of review time, duration followed output length, most low findings were not acted on, and PRs under 100 lines rarely produced a fix. A read-only replay of 8 past PRs with a 250-word cap took about half the original time and still found 6 of 7 known defects at Sonnet high; Opus low and Sonnet low found 2 and 1, and Haiku extra high found 5 at four times the duration. One run per cell. | transcript review and replay benchmark, 2026-11-25 |
| Frontend review: off by default, independent T2 visual review when enabled | Projects opt into a stronger visual pass without changing the T3 code review or adding always-loaded UI rules; capture runner, command, and initial viewports stay project defaults. | operator, 2026-10 |
| Report length: `150` words by default, `none` opts out | A countable cap holds where "be concise" does not, but the right length differs by project and a hard cap can squeeze out needed content, so it is a value with an off switch and a per-task override. | transcript review, 2026-11 |
| Pace: `thorough` by default, `fast` opts in, real limits recorded here | Agents had no signal for how much time or budget a task deserved, and the fact that operator work windows are narrow lived only in a stripped comment (Anthropic, "Unhobbling agent harnesses", 2026-12: show real limits and say whether to finish quickly or use what is available). A value because it differs by project. `fast` never skips checks, review, or approvals. | operator, 2026-12 |
| Runtime adapters: load only the active match | A shared context watcher instruction required one runtime's transcript format from other runtimes. Keep procedural knowledge out of unrelated prompts. | operator, #71 |
| CI runners: hosted by default; self-hosted records labels, slots, storage, and who adds capacity | Capacity was added by queue length on one host and made the suite slower; recording the measured slot count keeps the next change honest. | incident, 2026-10 |

Values, not rules. Each is the author's default and projects are expected to change
them. Vendors get one line each so a choice is recorded once; only the secrets lines
use "Set during setup", because `harness check` nags about every such line and
most projects don't need every vendor (operator). "Set during setup" values block work until answered because guessing them
(merge policy especially) would bring back the 2026-09 conflicts above.
The merge policy meanings sit on their own line because recording a value used to
replace the line that defined them: the phase 3 pilot's run repos read only
`on-request`, and one model left its work uncommitted in 4 of 4 runs, 2 of them on
the default branch (eval, 2026-09).

## docs/SECRETS.md

Moved unchanged from startup configuration, except the real-terminal instruction no longer names a coding-agent UI. General rules and only the configured provider section apply; the shipped upgrade notice preserves local procedures during a three-way merge.

| Rule | Why | Source |
|---|---|---|
| Secrets: operator enters a value through the vendor's native interactive prompt | A value pasted into chat, a command argument, or an agent-run shell reaches the model's context, logs, or shell history; the vendor's no-value prompt keeps it in the operator's terminal. | operator |
| Secrets: Doppler structure, prefix in shared projects | Follows Doppler's one-project-per-app guidance; when apps share a project, generic names collide. | vendor docs, operator |
| Secrets: never print values; check by name or length | A printed value reaches the model's context and logs. | design |
| Secrets: Doppler local dev, CI tokens, expiry, sync targets, rotation, pitfalls | Doppler's documented practices and warnings: no `.env` files, least-privilege expiring CI tokens, one-way sync, the CLI's fallback cache, broad env injection. Rotation dates go in the maintenance tracking issue because `docs/MAINTENANCE.md` holds no state (v72). | vendor docs |

## docs/runtime-adapters/claude-code.md

Loaded in Claude Code via `@docs/runtime-adapters/claude-code.md` in `CLAUDE.md` (which only Claude Code reads, keeping `AGENTS.md` runtime-agnostic). Holds four Claude Code-specific procedures: in a cloud session, use `gh api` and the session's PR events, because the cloud GitHub proxy rejects GraphQL and a background poll can stop with the session (reproduced 2026-12-22, and in Anthropic's cloud environment docs); wait on `scripts/pr-wait.sh` via `Monitor` or `Bash` `run_in_background` (foreground Bash stops at 10 minutes, `sleep` chains are blocked, and macOS has no `timeout`), in `isolation: "worktree"` subagents use `Edit`/`Write` and standalone `git` calls without `cd` or `-C` while leaving worktree cleanup and main-checkout fast-forward to the caller, removing locked agent worktrees with `git worktree remove -f -f <path>` (transcript review, 2026-11: plain `git worktree remove` failed on locked agent worktrees in two repos), and use browser tools for web-UI, authenticated-page, or blocked-fetch work instead of asking the operator (transcript review, 2026-12: 19 operator nudges across 4 repos in 8 days after main sessions handed browser steps back to the operator). v64 made the T3 subagent a choice with its reason (screenshots can crowd the main context): the failure was handing work to the operator, not doing it in the main session (operator, 2026-12). v74 requires Chrome tools only for sign-in or blocked pages, because requiring them for all web UI work conflicted with an operator's preferred headless browser tool (prompt audit, 2026-12). Previously carried the subagent context watcher, removed in v45 after a transcript review showed repeated unnecessary launches and stray processes.

## docs/MAINTENANCE.md

A monthly audit, so docs and live contracts don't rot between
feature work. The interval is a default; monthly replaces an earlier weekly
default, which was more cadence than a small project needs (operator preference).

Due lists are reported but run only within the authorized task; this prevents maintenance from extending a completed feature task (#71). A weekly list holds issue triage, delegated when useful, which closes done or
superseded issues, puts others on hold, and assigns the rest to a sprint, and
reports the open-issue count (`harness check` shows it when the list is due).
Parallel agents open issues faster than a monthly review of 30-day-old ones
clears them; the goal is that none lingers unplanned (operator, 2026-09). Repo cleanup (inactive, clean worktrees; merged branches; and stale temp or orphan files) moved from monthly to weekly in v65 for the same reason: parallel sessions leave worktrees, branches, and temp files faster than a monthly pass clears them (operator, 2026-12). It runs `harness clean` (v73) because judging each branch by hand was slow and "merged" alone is unsafe: in two weeks of local sessions, about 20 leftover worktrees across three projects held uncommitted work, most on branches with no commits of their own, which a merged check passes. (transcript and worktree review, 2026-12)
The weekly kaizen item, run on the primary-tier model and delegated only when the session runs another tier or has other work (v64; a subagent was mandatory before, which cost a second context when the session could do the pass itself; operator, 2026-12), ships one small, measured improvement per category each week, because compounding cuts to what a codebase costs to maintain pay back on every later PR. It began (v48) as speed to ship only; v60 widened it to the engineering prompt in `docs/kaizen/`, which ranks less code and one source of truth above speed. One issue per pass, labelled `kaizen`, is the ledger, so no new state file or CLI parsing is needed; net lines plus one fitting before/after measure is the simplest KPI that still shows whether passes help, and the measure is taken before the edit because a trial pass chose its count afterwards and got it wrong. The no-op exit keeps a quiet week from blocking completion, and the rate-limit cap follows analysis subagents exhausting a project's GitHub API quota for about 20 minutes (operator, 2026-11).

`docs/kaizen/` holds one prompt per category so that other kinds of kaizen (traffic growth, UX) can be added as a file each, and `PROJECT_CONFIG.md` lists the ones a project runs, since not every category fits every project. Each prompt states goals and guardrails only and leaves issue, PR, and measurement mechanics to the MAINTENANCE.md item, so it stays free of tool names and each new model generation can shorten it; passes propose prompt changes in their issue and never apply them. Its stop rule compares gain with review cost (v61) because a trial pass on a well-kept repo found the earlier "clears the bar" undefined and "largest gain" pushing it to hunt for something big. A proven false pass (a check that reports success on broken code) outranks the items above it (v62) because every other change relies on the checks: a kaizen run proposed this after it chose to fix a test cache that replayed stale results over deleting dead code, which the list ranks first. A weekly look at one outcome (v68) keeps routine manual work visible and prevents timing alone from driving out checks that protect a different environment or revision. The engineering prompt shipped after trial passes in two projects each produced a change worth merging (operator, 2026-11).

The docs check reviews pages changed since the last completed audit (via git log)
and pares them down, dedupes, or merges them so they don't drift; it also confirms
every page is linked from docs/README.md, fixing orphans and broken links, so a
stray page doesn't sit unfindable. (design)

When a list has never completed, its clock starts at the harness install (first commit of `.harness/`), which `harness check` reads from git: 8 sessions on a 2-day-old repo were told the audit was due, and none ran it, since a new repo has nothing to audit (#33). (incident, 2026-09)

The stale-area check (one folder or feature set untouched 4+ months per audit) catches features that are dead or hard to work on before an agent has to touch them under pressure; one area keeps each audit small, in the spirit of kaizen. (operator)

## docs/RUNBOOK.md

A skeleton the project fills in: the exact commands for bootstrapping a worktree, running locally, migrations, remote vendor commands, finishing a PR, launching subagents and review, and known vendor errors. It is on demand, like `docs/languages/`, because the content is project- and vendor-specific (#33). Migration coordination now permits direct comparison when delegation is unavailable, reports missing session inventory, and blocks application while ownership remains unresolved (#71). The guidance for many worktrees on one machine (per-worktree values derived from one identifier and passed as flags, runtime secret injection instead of a local env file, two idempotent scripts, collision-proof migration ids) comes from the same sessions: the 53 env-file edits were port changes, and two branches picked the same migration number. (incident, 2026-09)

Test runners take the per-worktree ports and never reuse a server they didn't start: an end-to-end config reused whatever answered on its fixed default port, and another project's dev server held that port, so a default run in any worktree would have silently tested the wrong app. (incident, 2026-09)

## docs/FRONTEND.md and scripts/ui-capture.mjs

The operator reported unclear, verbose, poorly spaced interfaces and requested committed screenshots and independent review (2026-10). One representative per distinct template limits capture cost; a generated sitemap makes references findable. Batch capture and freshness checks prevent ad hoc navigation and stale images. The CLI uses the configured browser driver, with project-owned setup hooks for authentication and readiness. Screenshot storage is a project choice because live-data full-page captures can churn tens of megabytes per run (2026-10).

The screen check comes from 84 operator design corrections across 12 projects (2026-09 to 2026-12): 25 about repeated or needless elements, 16 unclear wording, 8 placement, 8 alignment, 7 wasted space, and the rest friction, formatting, and size. Agents checked their own change for alignment and passed screens whose other parts were redundant or unclear, so the check covers the whole screen and applies with Frontend review off. The reviewer sees the captures before the intended change because knowing the change hides what a new visitor would notice. Failures the change did not cause are reported, not fixed in place, so a small change stays small. When a new correction shows a gap, sharpen one of the eight questions instead of adding a ninth. A project with its own capture runner skips the manifest, since a second page list would drift. (transcript review, 2026-12)

The wording read exists because an invitation said the reader was invited and its button then asked for permission to join; tests, an independent review, and the screen check all passed it (operator, 2026-12). Contradictions, changing names, and repeats show only when someone reads the lines in sequence, and they cost least to fix before anything is built. The reader is fresh and gets only the wording, because the writer knows what each line meant. It reuses questions 1 to 3 so there is one list to maintain. In a trial on that invitation's old wording, a fresh reader found the contradiction first with the new questions and also with the old ones, so the ordered cold read does the work and the question changes mainly sharpen naming and agreement. The trial reader also proposed undoing choices the operator had made, so those are kept and the conflict is reported. The review exemption for small copy changes names docs/FRONTEND.md so it cannot be read as skipping the fresh reader, which takes seconds.

## docs/CI.md

The deploy-gate line under Workflows was AGENTS.md rule delivery-5 until v46 (rationale Unknown; the operator kept it on 2026-09-26 because delivery-1 covers PR checks and this gates the deploy pipeline itself). It applies only when someone writes a deploy pipeline, so it moved behind the delivery-14 trigger.

The on-demand checklist behind delivery-14. A project ran 8 self-hosted runner slots on one host; its test suite created databases with write-ahead logging and full durability, so concurrent jobs serialized on the shared disk's filesystem journal and a 20 s suite took 337 s. Adding slots made it worse. The fix was ephemeral (tmpfs) workspaces for test data and slots sized from a measured 1/2/4/8 concurrency run. Dependency caches stay on durable disk because they are read-mostly and a loss only costs a rebuild. The path-filter bullet restates the delivery-4 trap (a path-skipped required workflow never reports) where CI is configured. Self-hosted runners must not run untrusted code, since they keep state between jobs and sit on the project's own network (design). (incident, 2026-10)

Merge policies points `auto` at `scripts/pr-wait.sh --squash [pr]` after required review passes, unifying auto-merge enabling, clean-PR direct merge, and post-merge wait in one command. `## Project notes` at EOF gives projects a stable anchor for local runner, workflow, or deploy notes so they do not conflict with upstream sections on `harness apply`. (transcript review, 2026-11)

## .github/workflows/checks.yml and scripts/checks.sh

The default required check, so every enrolled repo gets one without designing it (operator, 2026-11, after a repo on `auto` had none). One always-reporting job keeps the protection rule to a single name. Gitleaks over full history with redacted output catches secrets committed on any branch without printing them; pinned action SHAs and tool versions keep the check from changing under the project. The Markdown link check gives docs-only repos a meaningful check, and the stack steps fail with the fix when a toolchain is missing instead of passing silently. Seeded only when no workflow provides the check, since overwriting or duplicating a project's CI would break it. Only a PR's older runs are cancelled: grouping by branch also cancelled the older default-branch run when two merges landed close together, and `pr-wait.sh` then reported that merge as failed (v72).

## docs/languages/python.md

| Rule | Why | Source |
|---|---|---|
| Use the configured package manager, no ad-hoc global installs | One environment manager per project; which one is a config default (uv). | author |

## scripts/pr-wait.sh

Reads use REST, and a merge falls back to REST for the exact commit just checked, because cloud sessions reject GraphQL: on v71 the script exited 1 there without reading the PR (reproduced 2026-12-22). Where auto-merge is blocked the script merges once the PR is clean. It stops on a draft, which cloud threads open by default and which can never merge while the script waits. (local reproduction, 2026-12)

Surface auto-merge errors and stop after three failed attempts to avoid silent polling. A cancelled deploy can be superseded, so show where to verify its replacement and still exit unsuccessfully. (local reproduction and transcript review, 2026-12)

A direct merge can lose a race to auto-merge. Check that the PR actually merged before resuming deploy monitoring after an error (observed 2026-12). Waits on a PR and stops with the fix when it conflicts, a check fails, or it closes. It is the only conflict check: a separate script that reported a conflict before the PR opened was removed because no sampled main session in about 60 across 7 projects ran it; agents fetch and branch from the remote default branch inline, and a conflict that still happens surfaces here. (transcript review, 2026-11) Bare invocation is strictly read-only and stops when a clean PR has auto-merge off on two polls, since nothing would merge it. With `--squash`, `--merge`, or `--rebase` (in any argument position; unknown flags exit 2), it merges directly when `CLEAN`/`HAS_HOOKS` (avoiding "Pull request is in clean status" and working when repo auto-merge is off) and otherwise enables `--auto` once mergeability leaves `UNKNOWN` (avoiding the post-push race). Accepting flags after `[pr]` prevents silent read-only fallback when agents pass `pr-wait.sh <pr> --squash` (two incidents, 2026-11). Transient `gh` API errors are retried up to 3 consecutive polls before aborting (one GraphQL 5xx abort, 2026-11). Superseded `CANCELLED` checks no longer abort the pre-merge wait, and the post-merge loop sleeps once before concluding when poll 0 has no `success` run yet so a fast or path-skipped workflow does not exit before the deploy workflow registers. (transcript review, 2026-11)

## scripts/overlap-check.sh

Reads open PRs over REST because cloud sessions reject the GraphQL call behind `gh pr list`, which left every cloud run UNVERIFIED (2026-12). Lists the files this branch, or the given paths, share with other open PRs and local worktrees, so parallel sessions agree on an order before they conflict. It exits 0 on overlap, because an overlap needs a conversation, not a failure, and 2 when the fetch or `gh` failed: sandboxed runs printed "ok" with both sources unread. Clean local worktrees whose tip commit is older than 24 hours are skipped to avoid stale false positives (open PRs are still reported by `gh pr list`). It came from a project where 12 PRs in 7 days conflicted after parallel edits to the same files. (incident, 2026-10; transcript review, 2026-11)

## docs/languages/swift.md

| Rule | Why | Source |
|---|---|---|
| Boot one simulator and test against its id; one-hour shutdown timer; shut down at task end, never `shutdown all` | Test runs left several iOS simulators booted for hours, and each cold boot crashed a system process and opened a crash dialog on the host. `xcodebuild` boots its own device when given only a name, so the agent boots one explicitly and owns its lifetime. The timer covers sessions that end without cleanup; `shutdown all` would stop parallel sessions' devices. | incident, 2026-12 |

## docs/languages/typescript.md

| Rule | Why | Source |
|---|---|---|
| Configured package manager, commit its lockfile | Reproducible installs; which manager is a config default (pnpm). | author |
| `strict`, no unexplained `any`/`@ts-ignore`, typecheck after shared-type changes | Carried over from an existing TypeScript monorepo rule ("type changes require full typecheck"). Incident not recorded. | author |

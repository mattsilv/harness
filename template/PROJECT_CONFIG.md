# Project Configuration

- **Project goal:** Optional. Who benefits and what outcome matters?

Defaults and identifiers only; never store secret values here. Every value is a default unless recorded otherwise.

- **Stack:** TypeScript monorepo (frontend and backend), Tailwind CSS.
- **Design skill:** frontend-design in Claude Code; none for other runtimes.
- **Frontend review:** `off`; `on` adds the captures and independent review in [docs/FRONTEND.md](docs/FRONTEND.md), whose screen check always applies.
  - **Visual reviewer:** Independent T2 subagent, alongside the T3 PR review.
  - **Capture runner:** Playwright with Chromium; reuse an equivalent project runner when available.
  - **Capture command:** `node scripts/ui-capture.mjs --driver playwright --browser chromium --url <local-app-url>`; add `--check` in CI.
  - **Screenshots:** `committed` (default) or `local` (gitignore `docs/ui/screenshots/`; commit the manifest and sitemap; no `--check`).
  - **Viewports:** Initially desktop 1440 × 900 and mobile 390 × 844; record the chosen sizes in `docs/ui/templates.json` when enabling.
- **Runtime adapters:** Claude Code: [docs/runtime-adapters/claude-code.md](docs/runtime-adapters/claude-code.md); Codex: none; OpenCode: none; other runtimes: none. Load only the matching adapter; add one only for a tool-specific procedure.
- **Model tiers:** Model and effort defaults when delegation is useful; shared rules determine when to delegate.
  - **T1, planning model:** Astra in Codex or Fable in Claude Code, medium effort. For delegated planning, architecture, and hard decisions.
  - **T2, primary model:** Sol in Codex or Opus in Claude Code, medium effort. Runs the session and does the coding and merging.
  - **T3, subagent model:** Luna in Codex or Sonnet in Claude Code, high effort, for research and testing.
    - **PR review:** Terra, extra high effort, in Codex; Sonnet, high effort, in Claude Code.
      - **Review brief:** The reviewer reads the diff and the code around it, and does not rerun checks that CI runs. It reports only defects worth fixing before merge, in 250 words or fewer. Keep the effort level: lower effort misses defects.
  - **Effort levels:** Starting points; their meaning shifts between model generations.
  - **One model available:** Use it for every tier.
- **Committed sprint:** The open GitHub milestone with the nearest due date.

- **Maintenance tracking issue:** Set during setup.

- **Merge policy:** Set during setup: `auto` or `on-request` (see docs/CI.md, Merge policies). If unset, stop and ask.

- **Harness updates:** `auto`: apply and merge harness updates without asking; `approve` to review each one first.

- **Kaizen:** `engineering`; the categories the weekly kaizen item runs, each a prompt in [docs/kaizen/](docs/kaizen/).

- **Review exemption:** `on`: a docs or copy change under about 100 lines needs no independent review once the required CI check passes; `none` reviews every change. Merge policy and Frontend review still apply. Never exempt: agent instruction files, config, CI, and anything under AGENTS.md's approvals; nothing is exempt while **Required CI check** is `none`.

- **Pace:** `thorough`: use the time and tokens the task needs; `fast` to prefer the quickest acceptable result without skipping checks, review, or approvals. Record any real session time or token limit here.

- **Docs:** docs/.

- **Report length:** `150` words for a final report, unless the task asks for more; `none` for no cap.

- **Required CI check:** `checks`; the status check the default branch requires before merge ([docs/CI.md](docs/CI.md)), or `none`.

## Vendors

Record each choice once, here; adding a vendor is new spend, so ask first.

- **Secrets:** Set during setup (e.g. Doppler, 1Password, a cloud secret manager, or a gitignored .env). If unset, stop and ask.
- **Secrets location:** Set during setup (project and config, vault, or file path; one per repo or client, separate app and environment configs).
- **Hosting/deploy:** Serverless (e.g. Cloudflare) unless recorded otherwise.
- **CI runners:** Hosted (default). Self-hosted only per [docs/CI.md](docs/CI.md); then record the values below.
  - **Labels:** None (hosted).
  - **Slots per host:** None; set from measured throughput.
  - **Workspace storage:** Ephemeral per job (tmpfs); dependency caches on durable disk.
  - **Who adds capacity:** The operator; an agent proposes it with a measurement.
- **Database:** SQL (e.g. Cloudflare D1) unless recorded otherwise.
- **Package managers:** uv (Python), pnpm (TypeScript).
- **Auth:** Record when chosen.
- **Email/SMS:** Record when chosen.
- **Error monitoring/analytics:** Record when chosen.

# Claude Code adapter

Load only in Claude Code (`CLAUDE.md` imports `@AGENTS.md` and `@docs/runtime-adapters/claude-code.md`).

- Wait on `scripts/pr-wait.sh` via `Monitor` or `Bash` `run_in_background` (foreground Bash stops at 10 minutes, `sleep` chains are blocked, and macOS has no `timeout`).
- In `isolation: "worktree"` subagents, edit files with `Edit`/`Write` (never heredocs or inline `python3`), run each `git` call as a standalone command without `cd` or `-C`, and leave worktree removal and main-checkout fast-forward to the caller (Claude Code locks agent worktrees, so remove finished ones with `git worktree remove -f -f <path>`).
- In a cloud session (`CLAUDE_CODE_REMOTE=true`), use `gh api` because `gh pr` and `gh issue` are blocked, and wait on a PR through the session's PR events when it has them instead of polling.
- For web UI work, authenticated pages, or blocked fetches, use browser tools instead of asking the operator (Chrome tools when the page needs the operator's sign-in or blocks other tools), in a T3 subagent when screenshots would crowd your context.

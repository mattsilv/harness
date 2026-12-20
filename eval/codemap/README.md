# Code map trial

Tests one question before any template change: does a short, hand-written `docs/ARCHITECTURE.md`
make agents faster or more correct on real tasks? A hosted code graph was rejected on cost and on the
service-account key it needs in every cloud container; this is the no-database alternative.

## Candidate (not in `template/` yet)

1. **Map:** `docs/ARCHITECTURE.md`, under about 100 lines: purpose, what each top-level directory owns,
   entry points, key data flows, dependencies outside the repo, and gotchas. Linked from `docs/README.md`.
2. **Load trigger:** one `AGENTS.md` line: "Before work in an area you do not know, read docs/ARCHITECTURE.md."
   A link costs no context until an agent opens it.
3. **Upkeep:** one item in the Monthly list of `docs/MAINTENANCE.md`: check the map against the code changed
   since the last completed audit, fix stale lines in a PR, and open no PR when nothing changed. `harness check`
   already reports that list per repo, so this needs no new scheduler.
4. **Symbol index (SCIP or ctags): not proposed.** A committed index conflicts between parallel branches and
   goes stale between CI runs; a CI artifact is not in the checkout an agent reads. Agents already have grep.
   A project whose structure is regular can generate a small per-area table from its own code and check it in
   CI, which the trial can measure as its own arm.

## Protocol

1. Pick one repo. Write its map before you look at the tasks, so the map cannot leak answers.
2. Pick tasks by a rule fixed in advance: the five most recently merged PRs that change three to nine
   non-test, non-docs files. For each, write the request as the operator would (intent, no file names),
   and record the PR's parent commit and the files it changed.
3. Define the arms in `trial.json` (below). The baseline arm is the repo as it was.
4. `trial.py run` starts one fresh headless session per arm and task, in a throwaway worktree at the
   parent commit. The session has read-only tools, cannot delegate, and must end with the files it would
   change. Arms run in turn inside each task.
5. `trial.py report` prints, per arm: F1, recall and precision of the named files against the PR's files,
   total and uncached tokens, cost, seconds, and turns.

Roll out only if the map arm clearly wins: mean F1 at least 0.10 higher with no task more than 0.10 worse,
or the same F1 (within 0.05) for at least 20% fewer uncached tokens. Five tasks give a direction, not a
significance test; repeat the trial (`--out` to a new directory) when the result is close.

Limits: file selection is a proxy for correctness. It measures navigation, which is what a map can
change; it does not run the tests of a finished change. A map written today describes today's tree, so
keep the task PRs recent.

## trial.json

```json
{
  "max_files": 12,
  "allowed_bash": ["<command pattern a read-only session may run>"],
  "arms": [
    { "name": "baseline" },
    { "name": "map",
      "copy": { "docs/ARCHITECTURE.md": "ARCHITECTURE.md" },
      "append": { "AGENTS.md": ["- Before work in an area you do not know, read docs/ARCHITECTURE.md."] } }
  ],
  "tasks": [
    { "id": "pr-123", "base": "<parent commit>", "prompt": "<the request>", "expected": ["src/a.ts"] }
  ]
}
```

An arm can also `remove` paths and `drop_lines` (file to regular expression), to take an existing map
out. `copy` sources are relative to `trial.json`. Keep `trial.json` and results for a private repo out of
this one.

## Run

Needs a signed-in `claude` CLI, so it runs on the operator's machine, not in a cloud session.

```sh
python3 eval/codemap/trial.py run --repo <checkout> --config <dir>/trial.json --out <dir>/run-1
python3 eval/codemap/trial.py report --out <dir>/run-1
```

A rerun skips recorded runs. Each run has a cost cap (`--budget`, default 3 USD).

## Results

| Date | Repo | Model | Arms (mean F1 / total tokens / seconds over 5 tasks) | Verdict |
| --- | --- | --- | --- | --- |
| 2026-12-20 | One private TypeScript Worker repo, about 440 source files, which already had a generated per-area code table | Opus, medium effort | no map 0.68 / 167,804 / 25; `ARCHITECTURE.md` only 0.65 / 178,876 / 28; generated table only 0.61 / 223,743 / 33; both 0.65 / 206,068 / 30 | No rollout. No map arm beat the no-map baseline on any measure; differences are within noise for five tasks and one run each. With both maps present, no session opened `ARCHITECTURE.md`; alone, 3 of 5 did. 20 runs cost 5.29 USD. |

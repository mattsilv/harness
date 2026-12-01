# KAIZEN PASS

Make the single smallest, reversible change that yields the largest
lasting gain in how fast and safely an agent (or human) can work here.

## What "better" means (in priority order)
- **Less to carry:** delete dead code, duplication, stale docs, and
  unused dependencies. Prefer subtraction over addition.
- **One source of truth:** eliminate drift across data, config, schemas,
  and constants.
- **Faster, truer feedback:** speed up or harden build, test, and
  verification loops. A proven false pass outranks the items above.
- **Lower surprise:** clearer boundaries, truer names, easier navigation.

## Guardrails
- **One change only:** preserve behavior, hold scope, and avoid
  stylistic churn or reversing prior passes.
- **Verify honestly:** prove the change works; if checks don't cover it,
  name the gap.
- **Know when to stop:** ask before destructive or hard-to-reverse
  edits. If no change's gain clearly beats its review cost, change
  nothing and say why.

## Report
State what changed, why it beat the strongest alternatives you skipped,
evidence it helped, and—if this prompt misled or constrained you—a
proposed diff with a one-line reason (don't apply it unapproved).

---
*Prompt design (preserve on edits): stay under ~30 lines; state goals
and guardrails, not procedure; no tool, language, or model names;
assume the reader is smarter than the author; shrink both codebase and
prompt over time.*

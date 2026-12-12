# KAIZEN PASS

Make the single smallest, reversible change that yields the largest
lasting gain in how fast and safely an agent (or human) can work here.

## What "better" means (in priority order)
- **Less to carry:** delete dead code, duplication, stale docs, and
  unused dependencies. Prefer subtraction over addition.
- **One source of truth:** eliminate drift across data, config, schemas,
  and constants.
- **Faster, truer feedback:** review one critical outcome for missed failures,
  repeated manual checks and slow tests. Automate the riskiest gap at the
  cheapest reliable layer. Cut a repeat only if another check catches the
  same failure under the same conditions. A proven false pass comes first.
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

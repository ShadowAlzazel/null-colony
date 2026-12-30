---
summary: One factory kit, rolled out one repo at a time, with proofs only where they pay.
tags: factory, plan
group: Minor
date: 2026-12-28
icon: scroll
---

# Factory rollout

1. **One factory kit:** a small template repo with the check command, the rule runner and the starter rules. Each repo copies it once, so every agent team gets the same PASS or FAIL.
2. **Roll it out one repo at a time:** the three Null repos already have a check.sh, so they need only the rule runner and AGENTS.md. Stellafel has a factory already (PR 1, Dec 15; gaps: noUncheckedIndexedAccess off, 27 modules untested, smoke covers public pages only). Noir Exercitus, little-star and the rest come next.
3. **Lean where it's worth it:** prove small pure cores, not the whole app. The proof covers a model, a test checks the real code against that model, and `lake build` becomes one more check step.

User's call (Dec 28): test it on StellaFel first, in the StellaFel Factory channel.

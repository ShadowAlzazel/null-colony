---
summary: From dev to main to prod: one check, one release command, and the Keeper's word.
tags: workflow, release
group: Major
date: 2026-12-28
icon: road
---

# Workflow

The Keeper releases it from main.

```
dev    agents push here once scripts/check.sh prints RESULT PASS
 │     on the owner's word: python scripts/release.py
 ▼
main   the check ran on this exact commit
 │     same command, same run
 ▼
prod   only ever a past or present main
```

| Rule | Enforced by |
| --- | --- |
| Done means `scripts/check.sh` prints `RESULT PASS` (under a minute) | the check |
| A release is tested, then main and prod move together, or nothing moves | `scripts/release.py` |
| prod only moves forward to main, never ahead of it | `scripts/release.py` |
| Nothing waits on GitHub. CI runs only by hand (Actions, Run workflow) | the workflow's `workflow_dispatch` |
| Never force-push `dev`, `main` or prod | judgment |
| A release happens only when the owner says so | judgment |

`python scripts/release.py --dry` runs the check and shows what would move, pushing nothing. When main holds merge commits dev lacks, the release merges dev into main and moves dev up to that merge, so the next release is a plain fast-forward.

Not taken: CI on every push or pull request (it costs, many agents push, and a release once sat an hour after its checks passed); the same test in more than one layer.

## Each repo

| Repo | prod | Its own step |
| --- | --- | --- |
| [null-colony](https://github.com/ShadowAlzazel/null-colony/blob/dev/docs/WORKFLOW.md) | `prod`, deployed by Vercel | Vercel builds the window itself |
| [null-campus](https://github.com/ShadowAlzazel/null-campus/blob/dev/docs/WORKFLOW.md) | `guild-prod`, `exchange-prod`, `hotel-prod`, moved together | `npm run build --prefix window` when the window changed |
| [Null-Concierge](https://github.com/ShadowAlzazel/null-concierge/blob/dev/docs/WORKFLOW.md) | `prod`, deployed by Vercel | a dated entry in `concierge/CHANGELOG.md` first |

Each repo's own `docs/WORKFLOW.md` has the rest.

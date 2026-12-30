# Workflow

The Keeper releases it from main. The flow every Null repo shares is [workshop/2-WORKFLOW.md](workshop/2-WORKFLOW.md), also at [nullcolony.net/workshop/workflow](https://nullcolony.net/workshop/workflow).

## This repo

- prod is `prod`. Vercel deploys it, and builds the window itself.
- Away from a machine, Actions, Release moves prod to main (prod only, nothing merged).
- `colony` and `fang-and-fox` are frozen: [BRANCHES.md](BRANCHES.md).

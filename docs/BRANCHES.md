# Branches

`main` is the root: everything comes from it. Three long-lived branches; anything else is short-lived,
merged and deleted.

```
 a short-lived branch ──▶ dev ──▶ main ──▶ prod     deployed: the website and the register, on Vercel
```

| Branch | What it is | Responsible |
| --- | --- | --- |
| `main` | The root. What is here is ready. GitHub's default branch. | Merged from `dev` by pull request, once the tests pass. |
| `dev` | Where work happens: by you, and by agents working on the code. | Anyone working on the project. |
| `prod` | Deployed: nullcolony.net's website and register. Vercel deploys this branch and no other. | The keeper releases it from `main`. |

## Frozen branches

Buildings are worked on, released and deployed from [null-campus](https://github.com/ShadowAlzazel/null-campus). Two branches
from before that stay here as they were, so an old copy can still be run:

- `colony`: the buildings as they ran on the keeper's machine.
- `fang-and-fox`: the Fang and Fox Lemma Office, with its Fly.io config.

Nothing goes into them and nothing comes out. They must not take `main` again: `main` no longer has the
building code, and a release would empty them.

How work moves from `dev` to `main` to `prod`, and how a release runs: [WORKFLOW.md](WORKFLOW.md).

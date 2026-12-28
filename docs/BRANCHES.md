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

## The rules

- Work starts on `dev` (or a short-lived branch from it) and goes into `main` by pull request.
- `prod` takes only `main`, and nothing is ever merged out of it. It is always a past or present `main`:
  a release moves it to `main`'s commit exactly, and makes no commit of its own.
- `colony` and `fang-and-fox` are frozen.

The **Branch rules** check marks a pull request failed when it breaks these. What makes it binding is set
by the owner in GitHub's Settings → Rules → Rulesets:

- `main`: only by pull request, with the checks `flow`, `tests` and `window` passed.
- `prod`: only a commit whose `tests` and `window` passed. No pull request, so a release can move it.
- `main`, `dev` and `prod`: no force push, no deletion.
- `colony` and `fang-and-fox`: locked.

## Day to day

```
git checkout dev && git pull
# ... change, commit, push ...
```

Pushes to `dev` and pull requests into it do not run the tests on GitHub. Run what you changed by hand, or
start **Actions → CI → Run workflow** on `dev`.

When `dev` is ready, open a pull request from `dev` into `main`: that runs the tests and the window's build.
Merge it once they pass. While it is open, each push to `dev` runs them again, so open it when `dev` is ready.

## Releasing

In GitHub: **Actions → Release → Run workflow**, on `main`. It moves `prod` to `main`'s latest commit, and
Vercel deploys within a minute. If `prod` already matches `main`, it says so and does nothing. If `prod`
holds anything `main` does not, it stops and says what. Vercel skips the build when nothing the website or
register is made of changed.

The same by hand: `git push origin main:prod`.

## The tracker

The **Branch tracker** issue, pinned in the repository's Issues, is rewritten by GitHub Actions after
every push to these branches and after every release. It shows each branch's role, who is responsible,
its latest commit, and what is waiting to go from `dev` to `main` and from `main` to `prod`. The same,
locally:

```
git fetch && python scripts/branches.py status
```

## Cleaning up

Turn on "Automatically delete head branches" in GitHub's Settings → General: a short-lived branch is
then deleted when its pull request is merged. To see what is merged and safe to delete by hand:
`git fetch --prune && git branch -r --merged origin/main`.

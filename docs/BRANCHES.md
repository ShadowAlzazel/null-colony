# Branches

`main` is the root: everything comes from it. Four long-lived branches, and one building branch for
each building deployed on its own; anything else is short-lived, merged and deleted.

```
 a short-lived branch ─┐
                       ▼
        dev ──────▶ main ──┬──▶ prod     deployed: the website and the register, on Vercel
                           └──▶ colony   deployed: the buildings on the keeper's machine
                                  └──▶ fang-and-fox   a building branch: the Fang and Fox Lemma Office, on Fly.io
```

| Branch | What it is | Responsible |
| --- | --- | --- |
| `main` | The root. What is here is ready, and everything else comes from it. GitHub's default branch. | Merged from `dev` by pull request, once the tests pass. |
| `dev` | Where work happens: by you, and by agents working on the code. | Anyone working on the project. |
| `prod` | Deployed: nullcolony.net's website and register. Vercel deploys this branch and no other. | The keeper releases it from `main`. |
| `colony` | Deployed: the buildings. First Light, the office and the exchange on the keeper's machine, and the shared code every building branch takes. Never the website: that is `prod`. | The keeper releases it from `main`, then restarts the buildings. A release also carries it into every building branch. |

## The rules

- Work starts on `dev` (or a short-lived branch from it) and goes into `main` by pull request.
- `prod` and `colony` take only `main`, and nothing is ever merged out of them.
- `prod` and `colony` are always a past or present `main`: a release moves them to `main`'s commit
  exactly, and makes no commit of its own.

The **Branch rules** check marks a pull request failed when it breaks these. To make that binding, in
GitHub's Settings → Branches, protect `main`, `prod` and `colony`, and require the checks "Branch rules"
and "CI" to pass.

## Building branches

A building deployed on its own, such as in the cloud, keeps its own files on its own branch, so `main`
stays general: templates and guides there, one building's config and profile here.

- **Made from `colony`**: `git checkout -b my-building origin/colony`, then add only that building's
  files (its config under `deploy/<provider>/`, a page about it).
- **Takes `colony`**: a release to `colony` merges `colony` into every building branch listed in
  `BUILDINGS` in `scripts/branches.py`. One that would conflict is left as it was, and the run says
  so: then `git checkout my-building && git merge colony` by hand.
- **Nothing is merged out of it.** Shared code changes on `dev` and reaches every building through
  `main` and `colony`. Its own files change only on it.
- **It deploys from itself.** Its provider's guide says how ([deploy/](../deploy/)).

| Building branch | Building | Where |
| --- | --- | --- |
| `fang-and-fox` | The Fang and Fox Lemma Office | Fly.io: `deploy/fly/fang-and-fox.toml`, and `FANG-AND-FOX.md` |

To add one: make the branch, then list it in `BUILDINGS` in `scripts/branches.py` and in the
`branches:` of the workflows' triggers (on `dev`, by pull request).

## Day to day

```
git checkout dev && git pull
# ... change, commit, push ...
```

When `dev` is ready, open a pull request from `dev` into `main`, and merge it once the checks pass.

## Releasing

In GitHub: **Actions → Release → Run workflow**, and choose `prod` or `colony`. It moves the target to
`main`'s latest commit. If the target already matches `main`, it says so and does nothing. If the
target holds anything `main` does not, it stops and says what.

- `prod`: Vercel deploys within a minute. It skips the build when nothing the website or register is
  made of changed.
- `colony`: on the keeper's machine, stop the colony, then `git pull` and `python colony.py`. The
  release also merges `colony` into every building branch; each then deploys from its own branch.

The same by hand: `git push origin main:prod` (or `main:colony`).

## The tracker

The **Branch tracker** issue, pinned in the repository's Issues, is rewritten by GitHub Actions after
every push to the four branches and after every release. It shows each branch's role, who is
responsible, its latest commit, what is waiting to go from `dev` to `main` and from `main` to each
deployed branch, and anything on `prod` or `colony` that did not come from `main`. The same, locally:

```
git fetch && python scripts/branches.py status
```

## On the keeper's machine

The machine stays on `colony`: `git checkout colony` once, then `git pull` after each release.
`colony.toml` says which buildings `python colony.py` starts.

## Cleaning up

Turn on "Automatically delete head branches" in GitHub's Settings → General: a short-lived branch is
then deleted when its pull request is merged. To see what is merged and safe to delete by hand:
`git fetch --prune && git branch -r --merged origin/main`.

# Branches

Four long-lived branches. Everything else is short-lived: a branch for one change, merged and deleted.

| Branch | What it is | Who uses it |
| --- | --- | --- |
| `dev` | Where work happens. Changes land here first, directly or from a short-lived branch. | You, and agents working on the code |
| `main` | What is ready: tested, and safe to release. GitHub's default branch. | Anyone reading or cloning the project |
| `prod` | The website and the register on Vercel, at nullcolony.net. Vercel deploys this branch and no other. | Vercel |
| `colony` | The buildings on the keeper's own machine: First Light, the office, the exchange. | The keeper's machine |

```
  short-lived branches
          │
          ▼
         dev ──▶ main ──┬──▶ prod     (Vercel: the website and the register)
                        └──▶ colony   (the keeper's machine: the buildings)
```

`prod` and `colony` are released separately. A change to a hotel does not need a new website, and a
change to the website does not need the buildings restarted. Vercel also skips a build when a push to
`prod` changes nothing the website or register is made of.

## Day to day

```
git checkout dev && git pull                # start from the latest work
# ... change, commit, push to dev ...
```

When `dev` is ready, open a pull request from `dev` into `main` and merge it. GitHub Actions runs the
tests on every push to `dev`, `main`, `prod` and `colony`, and on every pull request.

## Releasing

The website and the register:

```
git checkout prod && git pull && git merge main && git push
```

The buildings, then restart them on the keeper's machine:

```
git checkout colony && git pull && git merge main && git push
```

Or open a pull request from `main` into `prod` or `colony`, and merge it on GitHub.

## On the keeper's machine

The machine stays on `colony`:

```
git checkout colony
git pull
python colony.py
```

It runs only the buildings `colony.toml` names (`only = ["hotel", "office", "exchange"]`). After a
release to `colony`: stop the colony, `git pull`, `python colony.py`.

## Cleaning up

A short-lived branch is deleted once it is merged. To see which are merged and safe to delete:

```
git fetch --prune
git branch -r --merged origin/main
```

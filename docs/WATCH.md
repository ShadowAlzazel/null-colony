# The watch

Every quarter of an hour, GitHub Actions looks at the colony from outside (`scripts/watch.py`). While something is wrong, one issue labelled `watch` is open and assigned to the owner, so GitHub sends its usual notice. The issue follows what changes, and closes by itself when everything answers again. A place is looked at three times before it counts as down.

The same look by hand: `python scripts/watch.py`, or **Actions → Watch → Run workflow**.

| The issue says | Look at first |
| --- | --- |
| The website | Vercel's status, then the `null-colony` project's last deployment |
| The register and its database | `/api/health` says 503: Turso's status, then `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` on the Vercel project |
| NUMEN | `NUMEN_PASS_KEY` on the Vercel project |
| The Concierge and its database | the `null-concierge` project on Vercel, then its database settings |
| One of First Light, The Exchange, The Office | that building's line in the `colony.py` window at home, and its `.log` file |
| All three | the home machine, its connection, and Caddy |
| Backups | the `[backup]` lines in the `colony.py` window. It speaks up when the last good one is older than two days |

A sealed Office is not down: it is waiting for its passphrase.

## What it cannot see

- GitHub starts scheduled runs late when it is busy. This is a watch, not an alarm for the minute.
- GitHub runs the schedule only from `main`, and pauses it after 60 days without a commit in this repository. Turn it on again under Actions → Watch.
- A run that itself fails opens no issue. It shows red under Actions.
- Backups are watched only once the home machine has made its first one.

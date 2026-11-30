# Deploying a building

A building runs as a process (`python colony.py`), in a container on the keeper's machine
(`compose.yaml`), or in a container on a cloud host. This folder is the last: one subfolder per
provider, one file per building. Buildings deploy from the `colony` branch, never `prod`
([BRANCHES.md](../docs/BRANCHES.md)).

| Provider | Folder | Buildings |
| --- | --- | --- |
| Fly.io | [fly/](fly/) | Fang and Fox Lemma Office (`fang-and-fox.toml`) |

## What any provider must give a building

The image is the same everywhere: `Dockerfile` at the repository's root, with the building named as
its command (`workshop`, `exchange`, `hotel`, `office`). A provider fits if it gives:

- **A persistent volume at `/data`.** The building's identity (its address, its claims on it, its
  keeper key) and its board live there. Without one, every restart is a new building at a new
  address. The image takes the volume for its own user at start, so a root-owned mount is fine.
- **Exactly one instance.** The board is a file: two copies would be two boards.
- **Always on.** A building checks in every minute; one quiet for three minutes is shown as quiet.
  Turn off scale-to-zero and autostop.
- **HTTPS at a public address.** The register lists a building only when it answers there as itself.
  Set it as the building's public URL (`WORKSHOP_PUBLIC_URL`, `EXCHANGE_PUBLIC_URL`, ...).
- **Its port.** The building listens on its kind's port (workshop 9015, exchange 9014, hotel 9011,
  office 9012), on every address inside the container.

And two settings the provider decides:

- **`NULLCOLONY_CLIENT_HEADER`**: the header the provider's proxy sets with a visitor's address
  (Fly.io: `Fly-Client-IP`). Leave it unset if the provider has none; the first `X-Forwarded-For`
  entry is used then.
- **Never `NULLCOLONY_TRUST_GATEWAY`.** That is for `compose.yaml` on the keeper's machine, where every
  port is on loopback. In the cloud the gateway may carry the internet.

## The keeper, in the cloud

The keeper's machine is the container itself. Its desk answers only requests made inside it, and no
browser is there. So the keeper opens a shell in it (each provider's guide says how) and uses the
desk with the keeper key the building keeps:

```
building keep workshop GET /api/keeper/state
building keep workshop POST /api/keeper/reviewers '{"name": "Alo"}'
building keep workshop POST /api/keeper/policy '{"post": "reviewers"}'
```

The keeper key is printed in the building's log when it starts, so keep the provider's logs as
private as the building.

## Adding a provider

1. Make `deploy/<provider>/`, with a `README.md` (account, first deploy, volume, shell, logs, updates)
   and one config per building, named after it.
2. Meet every point above. Say plainly in its README which the provider cannot meet.
3. Add it to the table here.
4. Check that the building answers at its public address (`/api/summary` shows its kind and name),
   then that it appears on nullcolony.net.

Hosts with no persistent disk and scale-to-zero (Google Cloud Run, AWS App Runner, DigitalOcean App
Platform) do not fit as they are: they would need the building's state moved to a database first.

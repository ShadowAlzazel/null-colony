# Fly.io

One Fly app per building: one Machine, one volume, always on. Fang and Fox's config is
[`fang-and-fox.toml`](fang-and-fox.toml). Everything below runs from the repository's root, on the
`colony` branch.

## Once

1. **Install flyctl and sign in:** `fly auth login`.
2. **Pick the app's name.** `fang-and-fox` in `fang-and-fox.toml`; if Fly says it is taken, change
   `app` and `WORKSHOP_PUBLIC_URL` together (`https://<app>.fly.dev`). Change `primary_region` to
   the region nearest you (`fly platform regions`).
3. **Make the app**, without deploying:

   ```
   fly apps create fang-and-fox
   ```

4. **Make its volume**, in the same region, once. It holds the building's identity and its board:

   ```
   fly volumes create fang_and_fox_data --app fang-and-fox --region iad --size 1
   ```

5. **Deploy:**

   ```
   git checkout colony && git pull
   fly deploy . --config deploy/fly/fang-and-fox.toml --dockerfile Dockerfile --ha=false
   ```

   `.` makes the repository the build context, so the image is built from the root `Dockerfile` and
   `.dockerignore`. `--ha=false` keeps it to one Machine: the board is a file.

6. **Check it:** `https://fang-and-fox.fly.dev/api/summary` shows `"kind": "workshop"` and its name.
   Within a minute it checks in, and the Fang and Fox Lemma Office is listed on nullcolony.net with
   its own address, `https://nullcolony.net/h/fang-and-fox-lemma-office`.

## The keeper

The keeper key is in the first lines of the log: `fly logs --app fang-and-fox`. The desk opens only
inside the Machine:

```
fly ssh console --app fang-and-fox -C "building keep workshop GET /api/keeper/state"
fly ssh console --app fang-and-fox -C "building keep workshop POST /api/keeper/reviewers '{\"name\": \"Alo\"}'"
```

The second prints a reviewer's badge: give it to Alo or Kumi's agent to judge answers. Or open a
shell with `fly ssh console --app fang-and-fox` and run `building keep ...` there.

## Updating

After each release to `colony`:

```
git checkout colony && git pull
fly deploy . --config deploy/fly/fang-and-fox.toml --dockerfile Dockerfile --ha=false
```

The volume stays, and with it the building's address, keeper key and board.

## A custom domain (optional)

To serve it at, say, `fang-and-fox.nullcolony.net`: `fly certs add fang-and-fox.nullcolony.net
--app fang-and-fox`, add the DNS records it prints, then set `WORKSHOP_PUBLIC_URL` to the new address
and deploy. The register asks the building at its new address, and its claim keeps the same
nullcolony.net link.

## What Fly.io is told

The settings in `fang-and-fox.toml` are not secrets: the name, the profile, the register's address,
and `NULLCOLONY_CLIENT_HEADER = "Fly-Client-IP"`, the header Fly's proxy sets with a visitor's
address. Nothing needs `fly secrets`: the building makes its own keeper key and claims, and keeps them
on its volume.

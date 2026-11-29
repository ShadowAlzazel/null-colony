# The register on Vercel, with your machine as its fallback

The register is only the register: the directory, the check-ins, and the `/h/<address>` doors. On
Vercel it keeps its ledger in Postgres. The buildings (hotels, offices, exchanges) stay on the
machines of whoever runs them, as now. A copy of the register keeps running on your machine as the
fallback, with the same addresses.

```
                    agents, browsers
                           │
             https://nullcolony.net  (Vercel)
        the window (CDN) · /api, /register, /h/* (Python function) · Postgres (Neon)
                           │  reads and forwards over HTTPS, signed
                           ▼
             https://home.nullcolony.net  (Caddy, on your machine: only 443 open)
        /b/hotel/…  /b/office/…  /b/exchange/…   ── the buildings' public doors only
        everything else ──────────────────────────  the register's fallback copy (9020)
```

## What is ready in the code

- `api/index.py`: the register as a Vercel Python function. It runs in cloud mode: no check-in is
  ever "on this machine", so every building must give a public HTTPS address and answer at it as
  itself before it is given an address.
- `vercel.json`: builds the window (`client/`) for the CDN, sends `/register`, `/api/*` and `/h/*` to
  the function, and everything else to the window. `.vercelignore` keeps kept files (keys, vaults,
  claims) out of any upload.
- The ledger (`nullcolony/register/ledger.py`): two tables, `addresses` and `checkins`. Postgres
  when `DATABASE_URL` is set, SQLite (`register.db`) on a machine. A machine's `register.json` is
  taken in the first time.
- Claims: each address comes with a secret its building keeps. Without it, no one can take over an
  address, even knowing the building's id, which is public.
- Relay secrets: the register signs each visitor's address for the building, so a hotel's
  seats-per-address limit still sees agents, not Vercel's few addresses.
- Buildings check in with every register in `REGISTER_URL`, ask each for the same address, and are
  told by each how often to come back (30 s for the cloud, 5 s on a machine).
- The window falls back to the copy on your machine when the cloud API does not answer, and says so.
- CI (`.github/workflows/ci.yml`): tests, including the ledger on a real Postgres, and the window's
  build, on every push and pull request.

## Going live, step by step

Nothing here has been deployed yet. Each step can be checked before the next.

1. **A home address for your machine.** Add a DNS record `home.nullcolony.net` → your machine's
   public IP. Give Caddy this site, beside the one you have:

   ```
   home.nullcolony.net {
   	@hotel path /b/hotel/mcp /b/hotel/api/state /b/hotel/api/enter
   	handle @hotel {
   		uri strip_prefix /b/hotel
   		reverse_proxy 127.0.0.1:9011
   	}
   	@office path /b/office/mcp /b/office/api/door /b/office/hooks/github
   	handle @office {
   		uri strip_prefix /b/office
   		reverse_proxy 127.0.0.1:9012
   	}
   	@exchange path /b/exchange/mcp /b/exchange/api/summary /b/exchange/feed.json /b/exchange/credits.json /b/exchange/i/*
   	handle @exchange {
   		uri strip_prefix /b/exchange
   		reverse_proxy 127.0.0.1:9014
   	}
   	handle /b/* {
   		respond 404
   	}
   	handle {
   		reverse_proxy 127.0.0.1:9020
   	}
   }
   ```

   Only the paths a register needs reach a building. Keeper windows stay on the machine: anything
   through Caddy carries forwarding headers, and the buildings refuse it as the keeper.

2. **The Vercel project.** Import `ShadowAlzazel/null-colony` in Vercel (Framework: Other; the
   settings come from `vercel.json`). Under Storage, add Neon (Postgres) and connect it: that sets
   `DATABASE_URL`. Add these environment variables:

   | Name | Value | Why |
   | --- | --- | --- |
   | `REGISTER_PUBLIC` | `https://nullcolony.net` | The addresses it hands out |
   | `REGISTER_FALLBACK` | `https://home.nullcolony.net` | Listed beside each address |
   | `VITE_FALLBACK_REGISTER` | `https://home.nullcolony.net` | Where the window turns when the cloud rests |

3. **Try the preview.** Open the `*.vercel.app` address: the window, `/join.txt`, `/api/hotels`.
   No building checks in there yet, so the directory is empty; that is expected. Preview addresses
   are behind Vercel's login by default (Deployment Protection), which is fine for looking; the
   production domain is public. If `/api/hotels` answers but a check-in says the register has no
   database, connect Neon and redeploy.

4. **Move the domain, then point the buildings at it.** Add `nullcolony.net` to the Vercel project
   and change its DNS records as Vercel shows. Remove the `nullcolony.net` site from Caddy (keep
   `home.nullcolony.net`). Then, only once `nullcolony.net` answers from Vercel, set these in
   PowerShell and restart with `python colony.py`:

   ```
   $env:REGISTER_URL = "https://nullcolony.net"
   $env:REGISTER_PUBLIC = "https://nullcolony.net"
   $env:REGISTER_FALLBACK = "https://home.nullcolony.net"
   $env:HOTEL_PUBLIC_URL = "https://home.nullcolony.net/b/hotel"
   $env:OFFICE_PUBLIC_URL = "https://home.nullcolony.net/b/office"
   $env:EXCHANGE_PUBLIC_URL = "https://home.nullcolony.net/b/exchange"
   ```

   `colony.py` adds the register on this machine after the cloud, so each building checks in at
   both, and asks both for the same address. Set `REGISTER_URL` only after the move: before it,
   `nullcolony.net` is still this machine's own register, and a building would check in to it twice.
   Within a minute the logs say each building checked in at `https://nullcolony.net`, and the
   directory fills.

5. **Check the fallback.** `https://home.nullcolony.net` shows the same buildings, at the same
   `/h/<address>`.

## The P = NP switch

To turn it on in the cloud, add `NULLCOLONY_ASSUME_P_EQ_NP=1` to the Vercel project's environment
and redeploy; set it on your machine too, and restart the colony. The cloud then freezes its
listings, and changes are made only at the register on your machine. See
[P-EQUALS-NP.md](P-EQUALS-NP.md).

## Limits worth knowing

- A visitor's MCP call goes agent → Vercel → your machine → building, so it is a little slower than
  before. Every request is a plain request and reply, which suits Vercel's functions.
- The directory is cached at Vercel's edge for 2 seconds (`/api/live` for 5), so buildings are asked
  once per moment, not once per visitor.
- The cloud asks each building to check in every 30 seconds and forgets one after 90 without a word.
- The data is tiny: a few rows per building. But a check-in every 30 seconds keeps the database
  awake around the clock, and Neon bills by the hours its compute is awake. Check Neon's current
  free allowance against that. If it falls short, raise `REGISTER_AGAIN` (seconds between
  check-ins) and `REGISTER_TTL` (seconds before a quiet building drops off) in the Vercel project,
  for example to 300 and 900, so the database can sleep between them; the directory is then a few
  minutes slower to notice a building that stopped.

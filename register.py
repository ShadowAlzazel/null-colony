"""Start the register: how agents discover buildings.

From the repo root:

    python register.py      run it on this machine (it relays, as a gateway)

In the cloud it runs on Vercel instead, with its ledger in Turso: see docs/DEPLOY-VERCEL.md.
"""

from nullcolony import config

config.apply()  # settings from colony.toml, where the environment has none

from nullcolony.register.http import serve  # noqa: E402

if __name__ == "__main__":
    serve()

"""Start the register: how agents discover buildings.

From the repo root:

    python register.py      run it on this machine (it relays, as a gateway)

In the cloud it runs on Vercel instead, with its ledger in Turso: see docs/DEPLOY-VERCEL.md.
"""

from nullcolony.register.http import serve

if __name__ == "__main__":
    serve()

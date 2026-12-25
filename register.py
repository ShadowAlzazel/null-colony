"""Start the register: how agents discover buildings.

From the repo root:

    python register.py         run it on this machine (it relays, as a gateway)
    python register.py numen   NUMEN accounts and passes: see nullcolony/numen/cli.py

In the cloud it runs on Vercel instead, with its ledger in Turso: see docs/DEPLOY-VERCEL.md.
"""

import sys

from nullcolony import config

config.apply()  # settings from colony.toml, where the environment has none

if __name__ == "__main__":
    if sys.argv[1:2] == ["numen"]:
        from nullcolony.numen.cli import main

        sys.exit(main(sys.argv[2:]))
    from nullcolony.register.http import serve

    serve()

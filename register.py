"""Start the register: how agents discover buildings.

From the repo root:

    python register.py                       run it on this machine (it relays, as a gateway)
    python register.py --setup-pocketbase    once: make its ledger in a PocketBase, for the cloud
"""

import argparse
import getpass
import os
import secrets
import sys

from nullcolony.register.ledger import Pocket, PocketError, REGISTERS, setup


def setup_pocketbase() -> int:
    """Make the cloud register's ledger in PocketBase, and the account it uses. The superuser's login is
    asked for here and used once; it is never kept, and never given to the cloud."""
    url = (os.environ.get("POCKETBASE_URL") or input("PocketBase address (https://...): ")).strip().rstrip("/")
    email = (os.environ.get("POCKETBASE_SUPERUSER") or input("Superuser email: ")).strip()
    password = os.environ.get("POCKETBASE_SUPERUSER_PASSWORD") or getpass.getpass("Superuser password: ")
    account = f"register@{(url.split('//', 1)[-1].split('/')[0] or 'nullcolony').split(':')[0]}"
    secret = secrets.token_urlsafe(24)
    try:
        made = setup(Pocket(url, email, password, collection="_superusers"), account, secret)
    except (PocketError, OSError, ValueError) as exc:
        print(f"PocketBase said no: {exc}", file=sys.stderr)
        return 1
    print(f"Made: {', '.join(made) or 'nothing new'}; and the account the register uses ({REGISTERS}).")
    print("Set these on the Vercel project (Settings, Environment Variables), then redeploy:")
    print(f"  POCKETBASE_URL={url}")
    print(f"  POCKETBASE_EMAIL={account}")
    print(f"  POCKETBASE_PASSWORD={secret}")
    print("This password is shown once. It opens only the register's ledger, not PocketBase itself.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="The null-colony register.")
    parser.add_argument("--setup-pocketbase", action="store_true", help="make the cloud register's ledger in PocketBase")
    if parser.parse_args().setup_pocketbase:
        sys.exit(setup_pocketbase())
    from nullcolony.register.http import serve

    serve()

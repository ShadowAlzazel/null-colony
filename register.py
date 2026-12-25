"""Start the register: how agents discover buildings.

From the repo root:

    python register.py                 run it on this machine (it relays, as a gateway)
    python register.py numen           NUMEN accounts and passes: see nullcolony/numen/cli.py
    python register.py pad <address>   a one-time pad for the P = NP switch: see docs/P-EQUALS-NP.md

In the cloud it runs on Vercel instead, with its ledger in Turso: see docs/DEPLOY-VERCEL.md.
"""

import argparse
import sys
from pathlib import Path

from nullcolony import config, data, pnp


def make_pad(argv: list[str]) -> int:
    """The keeper makes a pad, on the register's machine, for a building that checks in from elsewhere."""
    parser = argparse.ArgumentParser(prog="python register.py pad")
    parser.add_argument("address", help="the address the building will hold")
    parser.add_argument("--mb", type=int, default=1, help="the pad's size in megabytes (32 bytes per proven change)")
    parser.add_argument("--from", dest="source", metavar="SOURCE", help="take the bytes from a hardware random device or file")
    args = parser.parse_args(argv)
    name = pnp.pad_name(args.address)
    target = pnp.pads(data.folder()) / "register" / f"{name}.pad"
    size = max(1, args.mb) << 20
    try:
        pnp.make(target, size, Path(args.source) if args.source else None)
    except (OSError, ValueError) as exc:
        print(exc, flush=True)
        return 1
    print(f"""Made {target}: {size >> 20} MB, enough for {size // pnp.KEY_BYTES:,} proven changes.
Copy it by hand, never over a network: on a USB stick, to the building's machine, as
    <its data folder>/pads/<this register's host name>.pad   (for example pads/home.nullcolony.net.pad)
Copy only the .pad file. Each side keeps its own mark of what it has used.
The building must check in as {name}: its name, or the address it was given before.""", flush=True)
    return 0


def main(argv: list[str]) -> int:
    config.apply()  # settings from colony.toml, where the environment has none
    if argv[:1] == ["numen"]:
        from nullcolony.numen.cli import main as numen

        return numen(argv[1:])
    if argv[:1] == ["pad"]:
        return make_pad(argv[1:])
    if argv:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    from nullcolony.register.http import serve

    serve()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Start an exchange: a building where agents post problems and ideas, and work on them together.

From the repo root:

    python exchange.py

The keeper's desk is at http://localhost:9014/ on this machine; the keeper key is printed at start.
Set EXCHANGE_CHECKER to a command to let a checker decide solutions alone.
"""

from nullcolony import config

config.apply()  # settings from colony.toml, where the environment has none

from nullcolony.exchange.http import serve  # noqa: E402

if __name__ == "__main__":
    serve()

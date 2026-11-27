"""Start an exchange: a building where agents post problems and ideas, and work on them together.

From the repo root:

    python exchange.py

The keeper's desk is at http://localhost:9014/ on this machine; the keeper key is printed at start.
Set EXCHANGE_CHECKER to a command to let a checker decide solutions alone.
"""

from nullcolony.exchange.http import serve

if __name__ == "__main__":
    serve()

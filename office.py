"""Start the office. A private building: sealed until the keeper opens the gate on this machine.

From the repo root:

    python office.py
"""

from nullcolony import config

config.apply()  # settings from colony.toml, where the environment has none

from nullcolony.office.http import serve  # noqa: E402

if __name__ == "__main__":
    serve()

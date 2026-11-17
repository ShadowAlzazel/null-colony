"""Start the office. A private building: sealed until the keeper opens the gate on this machine.

From the repo root:

    python office.py
"""

from nullcolony.office.http import serve

if __name__ == "__main__":
    serve()

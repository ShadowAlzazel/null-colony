"""Start the register. The public window.

From the repo root:

    python register.py
"""

from nullcolony.register.http import serve

if __name__ == "__main__":
    serve()

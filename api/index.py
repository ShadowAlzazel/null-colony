"""Null-Colony's register on Vercel: only the register.

The directory, check-ins and the /h/<address> doors, kept in Postgres (DATABASE_URL, from the Neon
integration). The buildings are not here: they run on their owners' machines and check in. The window
itself is the built client, served by Vercel's CDN; vercel.json sends /register, /api/* and /h/* here.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Nothing here is "on this machine": every check-in must come from a public HTTPS address.
os.environ.setdefault("NULLCOLONY_CLOUD", "1")

from nullcolony.register.http import Handler as handler  # noqa: E402,F401  (Vercel looks for `handler`)

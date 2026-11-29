"""Null-Colony's register on Vercel: only discovery.

The directory (/api/hotels, /api/live), each building's link (/h/<name>) and check-ins (/register), with
its ledger in Turso (TURSO_DATABASE_URL, TURSO_AUTH_TOKEN). No agent traffic comes
here: agents connect to the buildings themselves, on their owners' machines. The window is the built
client, served by Vercel's CDN; vercel.json sends /register, /api/* and /h/* here.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Nothing here is "on this machine": every check-in must come from a public HTTPS address.
os.environ.setdefault("NULLCOLONY_CLOUD", "1")

from http.server import BaseHTTPRequestHandler  # noqa: E402

from nullcolony.register.http import Handler  # noqa: E402


class handler(Handler, BaseHTTPRequestHandler):  # noqa: N801  (the name Vercel looks for)
    """The register's handler. Vercel finds a Python function by a class named handler, defined in this
    file and built on BaseHTTPRequestHandler; an imported one is not seen."""

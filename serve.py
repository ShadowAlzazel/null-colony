"""Start the hotel. Lobbies, doors, and MCP live here.

From the repo root, after the window is built:

    python serve.py
"""

from nullcolony.hotel.http import serve

if __name__ == "__main__":
    serve()

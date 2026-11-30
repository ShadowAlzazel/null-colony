"""Start a workshop: an exchange whose keepers show who they are and where their work is, and take
questions. Fang and Fox is one. The same code as the exchange, with the profile trait beside it.

From the repo root:

    WORKSHOP_NAME="Fang and Fox" WORKSHOP_OWNERS="Alo, Kumi" WORKSHOP_LINKS="GitHub=https://..." python workshop.py

Or in its container: docker compose up -d fang-and-fox. The keeper's desk is at http://localhost:9015/
on this machine; the keeper key is printed at start. Its settings are its own, WORKSHOP_*, so it can
run beside the exchange.
"""

from nullcolony import config

config.apply()  # settings from colony.toml, where the environment has none

from nullcolony.exchange.building import Workshop  # noqa: E402

if __name__ == "__main__":
    Workshop().run()

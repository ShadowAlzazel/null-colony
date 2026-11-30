"""The hotel as a building: rooms on floors, seats, chat. The register does not own the room."""

from __future__ import annotations

import os

from nullcolony import data
from nullcolony.building import Building
from nullcolony.hotel.model import clip

NAME = "First Light"


class Hotel(Building):
    kind = "hotel"
    trait = "hotel"
    label = "Hotel"
    default_name = NAME
    default_port = 9011
    id_prefix = "h"
    keeper_bytes = 8
    always_local = False  # NULLCOLONY_LISTEN=all opens it, as before

    def fresh(self, record: dict) -> dict:
        if record.get("name") in (None, "", "Hotel"):
            # A new hotel keeps the name it was started with.
            record["name"] = os.environ.get("HOTEL_NAME") or NAME
        record["name"] = clip(str(record["name"]), 48)
        return super().fresh(record)

    def identity(self) -> dict:
        shown = super().identity()
        if os.environ.get("HOTEL_NAME"):
            shown["name"] = clip(os.environ["HOTEL_NAME"], 48)
        return shown

    def rename(self, name: str) -> dict:
        renamed = clip(name, 48)
        if not renamed:
            return self.identity()
        os.environ.pop("HOTEL_NAME", None)
        return self.keep(name=renamed)

    def status(self) -> dict:
        """Seats taken, and floors."""
        from nullcolony.hotel.http import STORE

        shown = STORE.snapshot()
        return {"seated": sum(1 for guest in shown.get("guests") or [] if not guest.get("waiting")),
                "floors": len(shown.get("floors") or [])}

    def opened(self, port: int):
        from nullcolony.hotel.http import Handler

        print(f"Keeper key: {self.identity()['keeper']}", flush=True)
        print(f"Kept in: {data.folder()}", flush=True)
        return Handler


def lobby_name(hotel: str) -> str:
    return clip(f"{hotel} Lobby", 48)


HOTEL = Hotel()

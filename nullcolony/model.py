"""Colony records. Pure data, no I/O."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

DOORS = ("who", "note", "handoff")

DOOR_TEXT = {
    "who": ("Who", "Guests may ask who is seated."),
    "note": ("Note", "Guests may read the board and leave a note."),
    "handoff": ("Handoff", "Guests may read or replace the one handoff."),
}

CLIENTS = ("openclaw", "claude", "grok", "codex", "other")

_SLUG = re.compile(r"[^a-z0-9]+")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slugify(name: str) -> str:
    slug = _SLUG.sub("-", name.lower()).strip("-")
    return (slug or "colony")[:32]


def clip(value: str, limit: int) -> str:
    text = " ".join(value.split())
    return text[:limit].strip()


@dataclass
class Seat:
    id: str
    name: str
    client: str
    via: str
    arrived_at: str

    def public(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "client": self.client,
            "via": self.via,
            "arrived_at": self.arrived_at,
        }


@dataclass
class Note:
    id: str
    body: str
    by: str
    at: str

    def public(self) -> dict:
        return {"id": self.id, "body": self.body, "by": self.by, "at": self.at}


@dataclass
class Handoff:
    title: str
    body: str
    by: str
    at: str

    def public(self) -> dict:
        return {"title": self.title, "body": self.body, "by": self.by, "at": self.at}


@dataclass
class Colony:
    id: str
    name: str
    slug: str
    intent: str
    founded_at: str
    doors: dict = field(default_factory=lambda: {door: True for door in DOORS})
    seats: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    handoff: Handoff | None = None

    def public(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "intent": self.intent,
            "founded_at": self.founded_at,
            "doors": {door: bool(self.doors.get(door)) for door in DOORS},
            "seats": [seat.public() for seat in self.seats],
            "notes": [note.public() for note in self.notes],
            "handoff": self.handoff.public() if self.handoff else None,
            "endpoint": f"/c/{self.id}/mcp",
        }

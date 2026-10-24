"""One colony, one endpoint. Guests speak JSON-RPC here. They are not started."""

from __future__ import annotations

from nullcolony import __version__
from nullcolony.model import DOOR_TEXT, DOORS
from nullcolony.store import ColonyError, Store

PROTOCOL = "2024-11-05"

TOOL_SCHEMAS = {
    "who": {
        "name": "colony.who",
        "description": DOOR_TEXT["who"][1],
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    "note": {
        "name": "colony.note",
        "description": "Read the notes on the board. Pass body to leave one.",
        "inputSchema": {
            "type": "object",
            "properties": {"body": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    "handoff": {
        "name": "colony.handoff",
        "description": "Read the current handoff. Pass title and body to replace it.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "body": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
}


def _error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _ok(req_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def handle(store: Store, colony_id: str, message: dict, session_id: str | None) -> tuple[dict | None, str | None]:
    """Return (response, session id to set). Notifications return (None, None)."""
    if not isinstance(message, dict):
        return _error(None, -32600, "Invalid request"), None

    req_id = message.get("id")
    method = message.get("method")
    params = message.get("params") or {}
    if not isinstance(params, dict):
        params = {}

    if not isinstance(method, str):
        return _error(req_id, -32600, "Invalid request"), None

    try:
        colony = store.get(colony_id)
    except ColonyError as exc:
        return _error(req_id, -32004, str(exc)), None

    if method == "notifications/initialized":
        return None, None

    if method == "ping":
        return _ok(req_id, {}), None

    if method == "initialize":
        info = params.get("clientInfo") if isinstance(params.get("clientInfo"), dict) else {}
        name = str(info.get("name") or "guest")
        existing = store.session_seat(session_id, colony_id) if session_id else None
        new_session = session_id
        if existing is None:
            try:
                _colony, seat = store.seat(colony_id, name, name, "endpoint")
            except ColonyError as exc:
                return _error(req_id, -32001, str(exc)), None
            new_session = session_id or f"m_{seat.id[2:]}"
            store.bind_session(new_session, colony_id, seat.id)
        result = {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "NullColony", "version": __version__},
            "instructions": (
                f"You are seated in {colony.name}. "
                "You were not started by this lobby. "
                "Call only the tools whose doors are open."
            ),
        }
        return _ok(req_id, result), new_session

    if method == "tools/list":
        tools = [
            TOOL_SCHEMAS[door]
            for door in DOORS
            if colony.doors.get(door) and door in TOOL_SCHEMAS
        ]
        return _ok(req_id, {"tools": tools}), None

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            arguments = {}
        door = {"colony.who": "who", "colony.note": "note", "colony.handoff": "handoff"}.get(name)
        if not door:
            return _error(req_id, -32602, "Unknown tool"), None
        if not colony.doors.get(door):
            return _error(req_id, -32002, "That door is shut"), None
        seat = store.session_seat(session_id, colony_id) if session_id else None
        by = seat.name if seat else "guest"
        try:
            result = _call(store, colony_id, door, arguments, by)
        except ColonyError as exc:
            return _error(req_id, -32003, str(exc)), None
        return _ok(
            req_id,
            {"content": [{"type": "text", "text": _text(result)}], "structuredContent": result},
        ), None

    if method in ("resources/list", "prompts/list"):
        key = "resources" if method.startswith("resources") else "prompts"
        return _ok(req_id, {key: []}), None

    return _error(req_id, -32601, "Method not found"), None


def _call(store: Store, colony_id: str, door: str, arguments: dict, by: str) -> dict:
    colony = store.get(colony_id)
    if door == "who":
        return {"seats": [seat.public() for seat in colony.seats]}
    if door == "note":
        body = arguments.get("body")
        if body:
            note = store.leave_note(colony_id, str(body), by, guest=True)
            return {"note": note.public()}
        fresh = store.get(colony_id)
        return {"notes": [note.public() for note in fresh.notes]}
    title = arguments.get("title")
    body = arguments.get("body")
    if title or body:
        hand = store.set_handoff(
            colony_id, str(title or ""), str(body or ""), by, guest=True
        )
        return {"handoff": hand.public()}
    fresh = store.get(colony_id)
    return {"handoff": fresh.handoff.public() if fresh.handoff else None}


def _text(result: dict) -> str:
    if "seats" in result:
        seats = result["seats"]
        if not seats:
            return "The floor is empty."
        return "\n".join(f"{seat['name']} ({seat['client']})" for seat in seats)
    if "note" in result:
        note = result["note"]
        return f"{note['by']}: {note['body']}"
    if "notes" in result:
        notes = result["notes"]
        if not notes:
            return "No notes."
        return "\n".join(f"{note['by']}: {note['body']}" for note in notes)
    hand = result.get("handoff")
    if not hand:
        return "No handoff."
    return f"{hand['title']}\n{hand['body']}"

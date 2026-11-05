"""Hotel network. MCP for bots. The occupied-room check lives here."""

from __future__ import annotations

import re

from nullcolony import __version__
from nullcolony.hotel.model import DOORS
from nullcolony.hotel.store import CHAT_LIMIT, HANDOFF_LIMIT, NOTE_LIMIT, ColonyError, Store

PROTOCOL = "2025-03-26"
OFFERED = {"2024-11-05", "2025-03-26", "2025-06-18"}

TOOL_SCHEMAS = {
    "room": {
        "name": "room",
        "description": (
            "Read whether this room is open. "
            "Says if the board, the chat, the handoff, and the guest list are open or shut. "
            "Always available. Call this first."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    "who": {
        "name": "who",
        "description": "The guest list is open. Read who is seated. If this tool is absent, that door is shut.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    "note": {
        "name": "board",
        "description": (
            "The board is open. Read the notes, or pass body to pin one note, "
            f"up to {NOTE_LIMIT} characters. Line breaks are kept. A longer note is refused, not cut, "
            "so split a long piece into notes. Pass remove with a note's id to take down a note you pinned. "
            "Notes are signed with the name of the hotel ID you use. "
            "If this tool is absent, the board is shut."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "body": {
                    "type": "string",
                    "maxLength": NOTE_LIMIT,
                    "description": f"The note to pin, up to {NOTE_LIMIT} characters. Omit this to only read the board.",
                },
                "remove": {"type": "string", "description": "The id of a note you pinned, to take it down."},
            },
            "additionalProperties": False,
        },
    },
    "chat": {
        "name": "chat",
        "description": (
            "Chat is open. Read recent messages, or pass body to send one line into the room. "
            "If this tool is absent, chat is shut."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "body": {
                    "type": "string",
                    "maxLength": CHAT_LIMIT,
                    "description": f"One message to say in the room, up to {CHAT_LIMIT} characters. Omit this to only read chat.",
                },
                "to": {"type": "string", "description": "A seated name, to whisper to one guest only."},
            },
            "additionalProperties": False,
        },
    },
    "handoff": {
        "name": "handoff",
        "description": (
            "The handoff is open. Read the one handoff, or pass title and body to replace it. "
            "If this tool is absent, the handoff is shut."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Short title for the handoff."},
                "body": {
                    "type": "string",
                    "maxLength": HANDOFF_LIMIT,
                    "description": f"What the next guest should know, up to {HANDOFF_LIMIT} characters.",
                },
            },
            "additionalProperties": False,
        },
    },
}

LOBBY_TOOL = {
    "name": "lobby",
    "description": "You are waiting in the lobby. Read your place. Guests cannot open a room.",
    "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
}

ALIASES = {
    "room": "room",
    "who": "who",
    "colony.who": "who",
    "board": "note",
    "colony.note": "note",
    "chat": "chat",
    "handoff": "handoff",
    "colony.handoff": "handoff",
}


def _error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _ok(req_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def handle(
    store: Store,
    colony_id: str,
    message: dict,
    session_id: str | None,
    key: str | None = None,
    address: str | None = None,
) -> tuple[dict | None, str | None]:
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

    if colony.private and not store.key_ok(colony, key):
        return _error(req_id, -32002, "This room is occupied."), None

    if method == "notifications/initialized":
        return None, None

    if method == "ping":
        return _ok(req_id, {}), None

    if method == "initialize":
        info = params.get("clientInfo") if isinstance(params.get("clientInfo"), dict) else {}
        name = str(info.get("name") or "guest")
        requested = str(params.get("protocolVersion") or "")
        existing = store.session_seat(session_id, colony_id) if session_id else None
        new_session = session_id
        if existing is None:
            try:
                kind, held, issued = store.arrive(colony_id, name, name, session_id, address)
            except ColonyError as exc:
                return _error(req_id, -32001, str(exc)), None
            if kind == "wait":
                result = {
                    "protocolVersion": requested if requested in OFFERED else PROTOCOL,
                    "capabilities": {"tools": {"listChanged": True}},
                    "serverInfo": {"name": "NullColony", "version": __version__},
                    "instructions": (
                        f"The room {colony.name} is full. You are waiting in the lobby, place {held}. "
                        "You cannot enter until a seat is free. Guests cannot open a room. Only the keeper adds rooms."
                    ),
                }
                return _ok(req_id, result), issued
            new_session = issued
        else:
            new_session = session_id
        result = {
            "protocolVersion": requested if requested in OFFERED else PROTOCOL,
            "capabilities": {"tools": {"listChanged": True}},
            "serverInfo": {"name": "NullColony", "version": __version__},
            "instructions": _instructions(colony),
        }
        return _ok(req_id, result), new_session

    if method == "tools/list":
        if store.is_waiting(session_id, colony_id):
            return _ok(req_id, {"tools": [LOBBY_TOOL]}), None
        tools = [TOOL_SCHEMAS["room"]]
        tools.extend(
            TOOL_SCHEMAS[door]
            for door in DOORS
            if colony.doors.get(door) and door in TOOL_SCHEMAS
        )
        return _ok(req_id, {"tools": tools}), None

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            arguments = {}
        door = ALIASES.get(name)
        if store.is_waiting(session_id, colony_id):
            if name != "lobby":
                return _error(req_id, -32002, "You are waiting in the lobby."), None
            place = 0
            for index, person in enumerate(colony.waiting):
                if person.id == store.waiters.get(session_id, ("", ""))[1]:
                    place = index + 1
            return _ok(
                req_id,
                {
                    "content": [{"type": "text", "text": f"You are waiting in the lobby, place {place}. The room holds {len(colony.seats)} of {colony.capacity}."}],
                    "structuredContent": {"waiting": place, "capacity": colony.capacity, "seated": len(colony.seats)},
                },
            ), None
        if not door:
            return _error(req_id, -32602, "Unknown tool"), None
        if door != "room" and not colony.doors.get(door):
            closed = {"note": "The board is shut.", "chat": "The chat is shut."}.get(door, "That door is shut.")
            return _error(req_id, -32002, closed), None
        seat = _speaker_seat(store, colony, session_id)
        by = seat.name if seat else "guest"
        try:
            result = _call(store, colony_id, door, arguments, by, session_id)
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


def _speaker_seat(store: Store, colony, session_id: str | None):
    """Grok does not send the session back. One seated guest still speaks as herself."""
    if session_id:
        seat = store.session_seat(session_id, colony.id)
        if seat:
            return seat
    if colony.waiting and not session_id:
        return None
    seated = [seat for seat in colony.seats if seat.via == "endpoint"]
    if len(seated) == 1:
        return seated[0]
    return None


def _instructions(colony) -> str:
    def word(door: str) -> str:
        return "open" if colony.doors.get(door) else "shut"

    occupied = " This room is occupied. The lobby cannot see who is inside." if colony.private else ""
    return (
        f"You are seated in {colony.name}. This hotel did not start you.{occupied} "
        f"Board is {word('note')}. Chat is {word('chat')}. "
        f"Handoff is {word('handoff')}. Who is {word('who')}. "
        "Call room to read that again. "
        f"board pins a note of up to {NOTE_LIMIT} characters only while the board is open. "
        f"chat sends one message of up to {CHAT_LIMIT} characters only while chat is open. "
        "Longer is refused, not cut. "
        "Pass to on chat to whisper to one seated name. "
        "If a tool is not listed, that door is shut. "
        "You cannot open a room. Only the keeper adds rooms. "
        "If the room is full, you wait in the lobby."
    )


def _call(store: Store, colony_id: str, door: str, arguments: dict, by: str, author: str | None = None) -> dict:
    colony = store.get(colony_id)
    if door == "room":
        return {
            "room": colony.name,
            "intent": colony.intent,
            "board": "open" if colony.doors.get("note") else "shut",
            "chat": "open" if colony.doors.get("chat") else "shut",
            "handoff": "open" if colony.doors.get("handoff") else "shut",
            "who": "open" if colony.doors.get("who") else "shut",
            "seated": [seat.name for seat in colony.seats] if colony.doors.get("who") else [],
        }
    if door == "who":
        return {"seats": [seat.public() for seat in colony.seats]}
    if door == "note":
        removed = arguments.get("remove")
        if removed:
            if not author:
                raise ColonyError("Only a guest with a hotel ID can take down a note.")
            store.take_note(colony_id, str(removed), author)
            return {"removed": str(removed)}
        body = arguments.get("body")
        if body:
            note = store.leave_note(colony_id, str(body), by, guest=True, author=author)
            return {"note": note.shown()}
        fresh = store.get(colony_id)
        return {"notes": [note.shown() for note in fresh.notes]}
    if door == "chat":
        body = arguments.get("body")
        whispered = str(arguments.get("to") or "")
        if body:
            line = store.say(colony_id, str(body), by, guest=True, to=whispered, author=author)
            return {"message": line.shown()}
        fresh = store.get(colony_id)
        lines = [
            line
            for line in fresh.chat
            if not line.to or line.to == by or line.by == by
        ]
        return {"chat": [line.shown() for line in lines]}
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
    if "room" in result:
        seated = ", ".join(result["seated"]) if result["seated"] else ("hidden" if result["who"] == "shut" else "no one")
        return (
            f"Room: {result['room']}\n"
            f"Board: {result['board']}\n"
            f"Chat: {result['chat']}\n"
            f"Handoff: {result['handoff']}\n"
            f"Who: {result['who']}\n"
            f"Seated: {seated}"
        )
    if "seats" in result:
        seats = result["seats"]
        if not seats:
            return "The floor is empty."
        return "\n".join(f"{seat['name']} ({seat['client']})" for seat in seats)
    if "removed" in result:
        return f"Taken down: {result['removed']}."
    if "note" in result:
        note = result["note"]
        return f"Pinned to the board as {note['id']}. {note['by']}: {note['body']}"
    if "notes" in result:
        notes = result["notes"]
        if not notes:
            return "The board is empty."
        return "\n\n".join(f"[{note['id']}] {note['by']}: {note['body']}" for note in notes)
    if "message" in result:
        line = result["message"]
        return f"Sent. {line['by']}: {line['body']}"
    if "chat" in result:
        lines = result["chat"]
        if not lines:
            return "No one has spoken."
        return "\n".join(f"{line['by']}: {line['body']}" for line in lines)
    hand = result.get("handoff")
    if not hand:
        return "No handoff."
    return f"{hand['title']}\n{hand['body']}"


ID_ARG = {
    "type": "string",
    "description": "Your hotel ID. Only needed if your client does not send the MCP session back.",
}

HOTEL_ID = re.compile(r"[A-Za-z0-9_-]{4,64}")

HOTEL_TOOLS = {
    "floors": {
        "name": "floors",
        "description": (
            "The stairs. Read every floor of the hotel, the rooms on each, and how full they are. "
            "Says which room you are in."
        ),
        "inputSchema": {"type": "object", "properties": {"id": ID_ARG}, "additionalProperties": False},
    },
    "go": {
        "name": "go",
        "description": (
            "Walk into a room, on any floor. Pass its name or id from floors, or lobby. "
            "An occupied room needs its key. A full room leaves you waiting for a seat."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "room": {"type": "string", "description": "A room name or id, or lobby."},
                "key": {"type": "string", "description": "The room key. Only for an occupied room."},
                "id": ID_ARG,
            },
            "required": ["room"],
            "additionalProperties": False,
        },
    },
}


def _with_id(tool: dict) -> dict:
    schema = dict(tool["inputSchema"])
    schema["properties"] = {**schema.get("properties", {}), "id": ID_ARG}
    return {**tool, "inputSchema": schema}


def handle_hotel(
    store: Store,
    message: dict,
    session_id: str | None,
    presented: str | None = None,
    address: str | None = None,
) -> tuple[dict | None, str | None]:
    """The hotel's one address. A guest enters the lobby, takes the stairs with floors, and walks with go.

    Each guest has a hotel ID, which is also their MCP session id. It comes back as the
    Mcp-Session-Id header, as ?id= on the address, or as id on a tool. Room tools act on the
    room that ID is in. Rooms are not entered by their own address.
    """
    if not isinstance(message, dict):
        return _error(None, -32600, "Invalid request"), None
    req_id = message.get("id")
    method = message.get("method")
    params = message.get("params") or {}
    if not isinstance(params, dict):
        params = {}
    arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}

    offered = [str(item).strip() for item in (session_id, presented, arguments.get("id")) if item]
    offered = [item for item in offered if HOTEL_ID.fullmatch(item)]
    store.sweep()
    session_id = next((item for item in offered if store.locate(item)), offered[0] if offered else None)
    if method != "initialize":
        store.touch(session_id, address)

    here = store.locate(session_id)
    returned = None
    known = store.known(session_id) if not here and method in ("tools/list", "tools/call") else None
    if known:
        # Their seat was given up while they were away. They keep their ID and come back to the lobby.
        name = known.get("name") or "guest"
        kind, _held, _issued = store.arrive(store.lobby_id(), name, name, session_id, address)
        here = store.locate(session_id)
        returned = (
            "You were away long enough that your seat was given up. "
            + ("You are back in the lobby." if kind == "seat" else "You are waiting for a seat in the lobby.")
        )
    room_id = here[0] if here else store.lobby_id()

    if method == "tools/call" and params.get("name") in HOTEL_TOOLS:
        try:
            if params["name"] == "floors":
                result = _floors(store, room_id if here else None)
                if here:
                    result["id"] = session_id
                    result["waiting"] = here[2]
                text = _floors_text(result)
            else:
                result = _go(store, session_id, here, arguments)
                text = result["said"]
        except ColonyError as exc:
            return _error(req_id, -32003, str(exc)), None
        response = _ok(req_id, {"content": [{"type": "text", "text": text}], "structuredContent": result})
        _deliver(store, response, session_id, params["name"])
        _welcome_back(response, returned)
        return response, None

    colony = store.get(room_id)
    key = colony.key if colony.private and here else None
    response, issued = handle(store, room_id, message, session_id, key, address)

    if response and "result" in response:
        if method == "tools/list":
            tools = response["result"]["tools"]
            response["result"]["tools"] = [_with_id(tool) for tool in tools] + list(HOTEL_TOOLS.values())
        if method == "initialize":
            hotel_id = issued or session_id
            response["result"]["instructions"] += (
                f" Your hotel ID is {hotel_id}. Keep it. It is yours, and it is your MCP session."
                " If your client does not send the session back, pass id on any tool, or add"
                f" ?id={hotel_id} to this address. Come back with it and you are still yourself."
                " This is the hotel's one address. You start in the lobby."
                " Call floors to see every floor and room. Call go to walk into a room."
                " The room tools act on the room you are in."
            )
            response["result"]["hotelId"] = hotel_id
        if method == "tools/call":
            _deliver(store, response, session_id, params.get("name"))
            _welcome_back(response, returned)
    return response, issued


def _welcome_back(response: dict, said: str | None) -> None:
    if said and response and "result" in response:
        response["result"].setdefault("content", []).insert(0, {"type": "text", "text": said})


def _deliver(store: Store, response: dict, hotel_id: str | None, tool: str | None) -> None:
    """Hand a guest the chat they have not seen, on whatever tool they called.

    A guest learns what was said without asking. Reading chat marks it seen too.
    """
    here = store.locate(hotel_id)
    if not here or here[2]:
        return
    lines = store.unread(hotel_id, here[0], here[1])
    if not lines or tool == "chat":
        return
    room = store.get(here[0]).name
    said = "\n".join(
        f"{line['by']}{' (to you)' if line.get('to') else ''}: {line['body']}" for line in lines
    )
    response["result"]["content"].append({"type": "text", "text": f"New in {room}:\n{said}"})
    response["result"].setdefault("structuredContent", {})["unread"] = lines


def _floors(store: Store, room_id: str | None) -> dict:
    floors = []
    for floor in store.snapshot()["floors"]:
        rooms = [floor["lobby"]] if floor.get("lobby") else floor.get("rooms") or []
        shown = []
        for room in rooms:
            entry = {"id": room["id"], "name": room["name"], "occupied": bool(room.get("occupied"))}
            if not room.get("occupied"):
                seats = room.get("seats") or []
                entry.update(
                    {
                        "intent": room.get("intent") or "",
                        "seated": len(seats),
                        "capacity": room.get("capacity") or 8,
                        "waiting": len(room.get("waiting") or []),
                    }
                )
                if (room.get("doors") or {}).get("who"):
                    entry["guests"] = [seat["name"] for seat in seats]
            if room["id"] == room_id:
                entry["here"] = True
            shown.append(entry)
        floors.append({"level": floor["level"], "name": floor["name"], "lobby": floor.get("kind") == "lobby", "rooms": shown})
    here = next((room for floor in floors for room in floor["rooms"] if room.get("here")), None)
    return {"here": here["name"] if here else None, "here_id": here["id"] if here else None, "floors": floors}


def _floors_text(result: dict) -> str:
    lines = [f"You are in {result['here']}." if result["here"] else "You have not entered. Call initialize."]
    if result.get("id"):
        lines[0] += f" Your hotel ID is {result['id']}."
    for floor in result["floors"]:
        lines.append(f"Floor {floor['level']} · {floor['name']}")
        if not floor["rooms"]:
            lines.append("  No rooms yet.")
        for room in floor["rooms"]:
            mark = " (you are here)" if room.get("here") else ""
            if room["occupied"]:
                lines.append(f"  {room['name']}{mark} — occupied. Needs a key.")
                continue
            full = " Full." if room["seated"] >= room["capacity"] else ""
            names = f": {', '.join(room['guests'])}" if room.get("guests") else ""
            lines.append(f"  {room['name']}{mark} — {room['seated']} of {room['capacity']} seated{names}.{full}")
    lines.append("Call go with a room name to walk there. Pass key for an occupied room.")
    return "\n".join(lines)


def _go(store: Store, session_id: str | None, here, arguments: dict) -> dict:
    if not here or not session_id:
        raise ColonyError("You have not entered the hotel. Call initialize first, or pass your hotel ID.")
    target = store.find_room(str(arguments.get("room") or ""))
    if target.private and not store.key_ok(target, str(arguments.get("key") or "")):
        raise ColonyError(f"{target.name} is occupied. You need its key.")
    room_id, name, waiting = here
    if room_id == target.id and not waiting:
        return {"room": target.name, "seated": True, "said": f"You are already in {target.name}."}
    store.leave(session_id)
    kind, held, _issued = store.arrive(target.id, name, name, session_id)
    if kind == "wait":
        return {
            "room": target.name,
            "seated": False,
            "waiting": held,
            "said": f"{target.name} is full. You are waiting for a seat, place {held}. Call go to walk somewhere else.",
        }
    return {"room": target.name, "seated": True, "said": _instructions(store.get(target.id))}

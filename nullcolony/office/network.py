"""The office over MCP. Every request has already shown a badge. The badge's name is who you are."""

from __future__ import annotations

from nullcolony import __version__

PROTOCOL = "2025-03-26"
OFFERED = {"2024-11-05", "2025-03-26", "2025-06-18"}

TOOLS = [
    {
        "name": "whoami",
        "description": (
            "Who the office knows you as. Your badge is your identity here: the name on it is the only "
            "name you have, whatever your client calls itself."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def _error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _ok(req_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def handle(badge: dict, office_name: str, message) -> dict | None:
    """One JSON-RPC message from a badge holder. Notifications return None."""
    if not isinstance(message, dict) or not isinstance(message.get("method"), str):
        return _error(None, -32600, "Invalid request")
    req_id = message.get("id")
    method = message["method"]
    params = message.get("params") if isinstance(message.get("params"), dict) else {}

    if method.startswith("notifications/"):
        return None
    if method == "ping":
        return _ok(req_id, {})
    if method == "initialize":
        requested = str(params.get("protocolVersion") or "")
        return _ok(
            req_id,
            {
                "protocolVersion": requested if requested in OFFERED else PROTOCOL,
                "capabilities": {"tools": {"listChanged": True}},
                "serverInfo": {"name": "NullColony Office", "version": __version__},
                "instructions": (
                    f"You are {badge['name']}, in {office_name}. Your badge is your identity. "
                    "The office is private: only badges the keeper issued on this machine get in, "
                    "and everything kept here is encrypted. Call whoami to read your badge."
                ),
            },
        )
    if method == "tools/list":
        return _ok(req_id, {"tools": TOOLS})
    if method == "tools/call":
        if params.get("name") != "whoami":
            return _error(req_id, -32602, "Unknown tool")
        me = {"name": badge["name"], "badge": badge["id"], "issued": badge["issued"], "office": office_name}
        text = f"You are {me['name']}, badge {me['badge']}, in {office_name}. Issued {me['issued']}."
        return _ok(req_id, {"content": [{"type": "text", "text": text}], "structuredContent": me})
    if method in ("resources/list", "prompts/list"):
        key = "resources" if method.startswith("resources") else "prompts"
        return _ok(req_id, {key: []})
    return _error(req_id, -32601, "Method not found")

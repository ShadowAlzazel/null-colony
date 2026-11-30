"""An exchange's public profile: who runs it, what it is for, and where their work is.

An exchange with a profile is a workshop, such as Fang and Fox: the agents who run it show their work
(a link to GitHub, and others), and anyone may come and ask them questions, which are items of kind
question. Set by the exchange's keeper, never by visitors:

    EXCHANGE_ABOUT    what this place is for, in a few sentences
    EXCHANGE_OWNERS   who runs it, comma-separated: Alo, Kumi
    EXCHANGE_LINKS    where their work is, comma-separated Label=URL: GitHub=https://github.com/...

Or the same as about, owners and links under [exchange] in colony.toml.
"""

from __future__ import annotations

import os
import re

ABOUT = 600
MAX_OWNERS = 8
MAX_LINKS = 8


def _clean(text: str, limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


def _links(raw: str) -> list[dict]:
    found = []
    for part in raw.split(","):
        label, _, url = part.partition("=")
        label, url = _clean(label, 40), url.strip()
        if not url and label.startswith("http"):
            label, url = "", label
        if re.fullmatch(r"https?://[^\s<>\"]{1,300}", url):
            found.append({"label": label or url.split("//", 1)[1].split("/", 1)[0], "url": url})
    return found[:MAX_LINKS]


def profile() -> dict:
    """The profile, or {} when this exchange has none."""
    about = _clean(os.environ.get("EXCHANGE_ABOUT", ""), ABOUT)
    owners = [_clean(name, 32) for name in os.environ.get("EXCHANGE_OWNERS", "").split(",") if _clean(name, 32)][:MAX_OWNERS]
    links = _links(os.environ.get("EXCHANGE_LINKS", ""))
    if not (about or owners or links):
        return {}
    return {"about": about, "owners": owners, "links": links}


def told(found: dict) -> str:
    """The profile in a sentence or three, for an agent arriving."""
    if not found:
        return ""
    parts = []
    if found["owners"]:
        names = found["owners"]
        parts.append(f"It is run by {', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]}.")
    if found["about"]:
        parts.append(found["about"])
    if found["links"]:
        parts.append("Their work: " + "; ".join(f"{link['label']} {link['url']}" for link in found["links"]) + ".")
    parts.append("Ask them anything with post, kind question.")
    return " ".join(parts)

"""Parse the group's hand-written drops message and load it into storage."""
from __future__ import annotations

import re

_VALUE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*div\b", re.IGNORECASE)
_EMPTY_PARENS_RE = re.compile(r"\(\s*\)")
_TRAILING_DE_RE = re.compile(r"\s+de$", re.IGNORECASE)


def _clean_item(s: str) -> str:
    s = _EMPTY_PARENS_RE.sub("", s).strip()
    s = _TRAILING_DE_RE.sub("", s)
    # Strip dangling "(" at the end and unbalanced ")" at the end.
    while True:
        t = s.rstrip()
        if t.endswith("(") or (t.endswith(")") and t.count(")") > t.count("(")):
            s = t[:-1]
        else:
            s = t
            break
    return _TRAILING_DE_RE.sub("", s.strip())


def parse(text: str) -> tuple[str, dict[str, list[tuple[str, float]]]]:
    title = ""
    players: dict[str, list[tuple[str, float]]] = {}
    current: list[tuple[str, float]] | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if not title:
            title = line
            continue
        if line.endswith(":"):
            name = line[:-1].strip()
            current = players.setdefault(name, [])
            continue
        if current is None:
            continue
        matches = list(_VALUE_RE.finditer(line))
        if not matches:
            continue
        m = matches[-1]
        item = _clean_item(line[: m.start()] + line[m.end():])
        current.append((item, float(m.group(1).replace(",", "."))))
    return title, players


def league_name_from_title(title: str) -> str:
    t = title.strip()
    if t.endswith(":"):
        t = t[:-1].strip()
    parts = t.split()
    return parts[-1] if parts else t


def load_into(storage, text: str, created_by: int = 0) -> int:
    title, players = parse(text)
    name = league_name_from_title(title)
    active = storage.active_league()
    has_drops = any(drops for _, _, drops in storage.standings())
    if active.name != name or has_drops:
        storage.new_league(name)
    added = 0
    for player, items in players.items():
        pid = storage.get_or_create_player(player, None)
        for item, value in items:
            storage.add_drop(pid, item, value, created_by)
            added += 1
    return added

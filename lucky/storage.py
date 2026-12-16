"""SQLite persistence for the lucky-drops bot (no Discord dependency)."""
from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

DEFAULT_LEAGUE = "1.0"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS leagues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 0,
    board_channel_id INTEGER,
    board_message_id INTEGER
);
CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    league_id INTEGER NOT NULL REFERENCES leagues(id),
    name TEXT NOT NULL,
    discord_id INTEGER
);
CREATE TABLE IF NOT EXISTS drops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    league_id INTEGER NOT NULL REFERENCES leagues(id),
    player_id INTEGER NOT NULL REFERENCES players(id),
    item TEXT NOT NULL,
    value REAL NOT NULL,
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
"""


@dataclass
class League:
    id: int
    name: str
    active: bool
    board_channel_id: int | None
    board_message_id: int | None


@dataclass
class Drop:
    id: int
    player_id: int
    item: str
    value: float
    created_by: int
    created_at: str


def _drop(row: sqlite3.Row) -> Drop:
    return Drop(
        id=row["id"],
        player_id=row["player_id"],
        item=row["item"],
        value=row["value"],
        created_by=row["created_by"],
        created_at=row["created_at"],
    )


class Storage:
    def __init__(self, path: str):
        if path != ":memory:":
            parent = os.path.dirname(os.path.abspath(path))
            os.makedirs(parent, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(_SCHEMA)
        self._db.commit()

    def close(self) -> None:
        self._db.close()

    # --- leagues -------------------------------------------------------
    @staticmethod
    def _league(row: sqlite3.Row) -> League:
        return League(
            id=row["id"],
            name=row["name"],
            active=bool(row["active"]),
            board_channel_id=row["board_channel_id"],
            board_message_id=row["board_message_id"],
        )

    def active_league(self) -> League:
        row = self._db.execute(
            "SELECT * FROM leagues WHERE active = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return self.new_league(DEFAULT_LEAGUE)
        return self._league(row)

    def new_league(self, name: str) -> League:
        """Start a new active league; players carry over (at 0), drops don't."""
        prev = self._db.execute(
            "SELECT id FROM leagues WHERE active = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        with self._db:
            self._db.execute("UPDATE leagues SET active = 0")
            cur = self._db.execute(
                "INSERT INTO leagues (name, active) VALUES (?, 1)", (name,)
            )
            if prev is not None:
                self._db.execute(
                    "INSERT INTO players (league_id, name, discord_id) "
                    "SELECT ?, name, discord_id FROM players "
                    "WHERE league_id = ? ORDER BY id",
                    (cur.lastrowid, prev["id"]),
                )
        row = self._db.execute(
            "SELECT * FROM leagues WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return self._league(row)

    def set_board(self, channel_id: int | None, message_id: int | None) -> None:
        lid = self.active_league().id
        with self._db:
            self._db.execute(
                "UPDATE leagues SET board_channel_id = ?, board_message_id = ? "
                "WHERE id = ?",
                (channel_id, message_id, lid),
            )

    # --- players -------------------------------------------------------
    def get_or_create_player(self, name: str, discord_id: int | None) -> int:
        lid = self.active_league().id
        row = self._db.execute(
            "SELECT id, discord_id FROM players "
            "WHERE league_id = ? AND name = ? COLLATE NOCASE ORDER BY id LIMIT 1",
            (lid, name),
        ).fetchone()
        with self._db:
            if row is not None:
                if discord_id is not None and row["discord_id"] is None:
                    self._db.execute(
                        "UPDATE players SET discord_id = ? WHERE id = ?",
                        (discord_id, row["id"]),
                    )
                return row["id"]
            cur = self._db.execute(
                "INSERT INTO players (league_id, name, discord_id) VALUES (?, ?, ?)",
                (lid, name, discord_id),
            )
            return cur.lastrowid

    def find_player_by_discord_id(self, discord_id: int) -> int | None:
        lid = self.active_league().id
        row = self._db.execute(
            "SELECT id FROM players WHERE league_id = ? AND discord_id = ? "
            "ORDER BY id LIMIT 1",
            (lid, discord_id),
        ).fetchone()
        return row["id"] if row else None

    def find_player_by_name(self, name: str) -> tuple[int, int | None] | None:
        """Non-creating lookup (case-insensitive): (player id, discord id)."""
        lid = self.active_league().id
        row = self._db.execute(
            "SELECT id, discord_id FROM players "
            "WHERE league_id = ? AND name = ? COLLATE NOCASE ORDER BY id LIMIT 1",
            (lid, name),
        ).fetchone()
        return (row["id"], row["discord_id"]) if row else None

    # --- drops ---------------------------------------------------------
    def add_drop(self, player_id: int, item: str, value: float, created_by: int) -> int:
        lid = self.active_league().id
        now = datetime.now(timezone.utc).isoformat()
        with self._db:
            cur = self._db.execute(
                "INSERT INTO drops (league_id, player_id, item, value, created_by, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (lid, player_id, item, float(value), created_by, now),
            )
        return cur.lastrowid

    def undo_last(self, created_by: int) -> Drop | None:
        lid = self.active_league().id
        row = self._db.execute(
            "SELECT * FROM drops WHERE league_id = ? AND created_by = ? "
            "ORDER BY id DESC LIMIT 1",
            (lid, created_by),
        ).fetchone()
        if row is None:
            return None
        with self._db:
            self._db.execute("DELETE FROM drops WHERE id = ?", (row["id"],))
        return _drop(row)

    def remove_drop(self, drop_id: int) -> bool:
        with self._db:
            cur = self._db.execute("DELETE FROM drops WHERE id = ?", (drop_id,))
        return cur.rowcount > 0

    def drops_for_player(self, player_id: int) -> list[Drop]:
        rows = self._db.execute(
            "SELECT * FROM drops WHERE player_id = ? ORDER BY id", (player_id,)
        ).fetchall()
        return [_drop(r) for r in rows]

    # --- standings -----------------------------------------------------
    def standings(self) -> list[tuple[str, float, list[Drop]]]:
        lid = self.active_league().id
        players = self._db.execute(
            "SELECT id, name FROM players WHERE league_id = ?", (lid,)
        ).fetchall()
        out: list[tuple[str, float, list[Drop]]] = []
        for p in players:
            drops = self.drops_for_player(p["id"])
            out.append((p["name"], sum(d.value for d in drops), drops))
        # round so float noise (0.1 + 0.2) doesn't break ties shown as equal
        out.sort(key=lambda t: (-round(t[1], 2), t[0].casefold()))
        return out

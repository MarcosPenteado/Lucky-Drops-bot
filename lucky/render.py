"""Pure text rendering of the scoreboard (no Discord dependency)."""
from __future__ import annotations

from collections.abc import Callable


def fmt_div(v: float) -> str:
    """Format a div value: round to 2 decimals, drop trailing zeros."""
    s = f"{round(float(v), 2):.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _identity(s: str) -> str:
    return s


def render_board(title: str, standings, limit: int = 4096,
                 escape: Callable[[str], str] = _identity) -> str:
    """Render the board; oldest item lines are hidden when over `limit`.

    `escape` is applied to player names and item names (not the title), e.g.
    discord.utils.escape_markdown; the limit counts the escaped text.
    """
    players = []
    for name, total, drops in standings:
        header = f"{escape(name)} — {fmt_div(total)} div"
        items = [f"• {escape(d.item)} ({fmt_div(d.value)} div)" for d in drops]
        players.append({"header": header, "items": items, "hidden": 0})

    def build() -> str:
        blocks = []
        for p in players:
            lines = [p["header"]]
            if p["hidden"]:
                lines.append(f"… +{p['hidden']} itens")
            lines.extend(p["items"][p["hidden"]:])
            blocks.append("\n".join(lines))
        return title + "\n\n" + "\n\n".join(blocks)

    text = build()
    while len(text) > limit:
        best = max(players, key=lambda p: len(p["items"]) - p["hidden"],
                   default=None)
        if best is None or len(best["items"]) - best["hidden"] <= 0:
            return text[:limit]
        best["hidden"] += 1
        text = build()
    return text

# Bot de Lucky Drops — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Discord bot that records PoE2 drops (item + div value) per player and keeps a pinned, ranked scoreboard message updated.

**Architecture:** Pure-Python core (`storage`, `render`, `importer`) with no Discord dependency, fully unit-tested; a thin `bot.py` wires slash commands to the core and edits the pinned message.

**Tech Stack:** Python 3.11+, discord.py 2.x, sqlite3 (stdlib), python-dotenv, pytest.

**Spec:** `docs/design.md`

## Global Constraints
- Values are in div, may be decimal (e.g. 4.5); displayed without trailing `.0` (`20 div`, `4.5 div`).
- Item line format: `• <item> (<valor> div)`; player header: `<Nome> — <total> div`.
- Players ordered by total desc; ties by name; players with no drops appear with 0.
- No minimum value enforced.
- Title default: `Lucky Drop da rapaziada (de qualquer fonte acima de 5 div) POE 2 <liga>`.
- Commit at the end of each task on branch `feature/lucky-bot` (stage only your task's files).
- Board title is derived from the active league name: the Global title format with `<liga>` = league name. The importer sets the league name from the pasted title's last token (`1.0`).
- Run tests with `python -m pytest`. Python 3.15 is installed.

## Review Focus
1. Pasted message has irregular values (`( 20 div)`, `20 dIv`, `6div`, `10 div` without parens, extra parens like `(mecanica da liga boss final) 8div`) — importer must parse all of them.
2. A player with an empty list (`Seedola :`) must still be imported and shown with 0.
3. Scoreboard longer than embed description limit (4096) — must truncate a player's oldest lines with `… +N itens` rather than crash.
4. Pinned message was deleted manually — next update must post a new one and pin it, not error.
5. Decimal comma typed by users (`4,5`) — `valor` accepts it.

---

### Task 1: Storage

**Files:** Create `lucky/storage.py`, `tests/test_storage.py`

**Interfaces — Produces:**
- `Storage(path: str)`; tables `leagues(id, name, active, board_channel_id, board_message_id)`, `players(id, league_id, name, discord_id NULL)`, `drops(id, league_id, player_id, item, value REAL, created_by INTEGER, created_at)`.
- `active_league() -> League` (creates `"1.0"` if none) ; `new_league(name: str) -> League` (deactivates others).
- `get_or_create_player(name: str, discord_id: int|None) -> int`
- `add_drop(player_id, item, value: float, created_by: int) -> int`
- `undo_last(created_by: int) -> Drop|None` ; `remove_drop(drop_id: int) -> bool` ; `drops_for_player(player_id) -> list[Drop]`
- `standings() -> list[tuple[str, float, list[Drop]]]` (active league, ranked).
- `set_board(channel_id, message_id)` ; `League`, `Drop` dataclasses.

- [ ] Tests: `test_standings_ranked_and_empty_players` (player with 0 appears last), `test_undo_last_only_own_drop`, `test_new_league_isolates_drops`, `test_remove_drop`.
- [ ] Run `pytest tests/test_storage.py` → FAIL; implement; → PASS.

### Task 2: Render

**Files:** Create `lucky/render.py`, `tests/test_render.py`

**Interfaces — Consumes:** `standings()` output. **Produces:** `fmt_div(v: float) -> str`, `render_board(title: str, standings, limit: int = 4096) -> str`.

- [ ] Tests: `fmt_div(20.0)=="20"`, `fmt_div(4.5)=="4.5"`; board contains `"TORTUGA — 83 div"` and `"• Ataluis Bloodletting (31 div)"`; `test_truncates_over_limit` (output ≤ limit and contains `"+"` marker).
- [ ] FAIL → implement → PASS.

### Task 3: Importer

**Files:** Create `lucky/importer.py`, `import_existing.py`, `seed/lista_atual.txt` (the user's pasted message), `tests/test_importer.py`

**Interfaces — Produces:** `parse(text: str) -> tuple[str, dict[str, list[tuple[str, float]]]]` (title, player → items in order). `import_existing.py <arquivo> [--db data/drops.db]` loads into active league.

Parsing rule: first non-empty line = title. Line ending in `:` = player header. Other lines: last match of `(\d+(?:[.,]\d+)?)\s*div` (case-insensitive) is the value; item = line with that match removed, then strip trailing `(`, `)`, spaces, and a trailing ` de`; remove an empty `()`.

- [ ] Tests using the real pasted text: 7 players incl. `Seedola` with `[]`; `("Rakiata", 20)` for Nidi from `Rakiata (20 dIv)`; `("Svalin", 6)`; `("Elmo raro", 10)`; `("Pale Sovereign (mecanica da liga boss final)", 8)`; `("jewl liga", 10)`; Tortuga has 7 drops.
- [ ] FAIL → implement → PASS.

### Task 4: Discord bot

**Files:** Create `lucky/bot.py`, `run.py`, `config.example.toml` (apelido → discord id), `.env.example` (`DISCORD_TOKEN=`), `requirements.txt`

**Interfaces — Consumes:** Tasks 1–2. Player for a Discord user: config nickname if mapped, else display name.

Commands (guild slash commands, synced on start; `GUILD_ID` in `.env`):
- `/drop item:str valor:str [pessoa:Member]` — parse `valor` with `,`→`.`, reject non-positive with ephemeral error; add; update board; reply `✅ <item> (<v> div) para <Nome>`.
- `/desfazer` — `undo_last(user.id)`; update board.
- `/remover` — ephemeral select menu of the user's player drops (max 25, newest first); on choose → `remove_drop`; update board.
- `/placar` — post board embed in current channel, pin it, `set_board`.
- `/novaliga nome:str` — `new_league`; reply with final standings of old league as an archive message; post new board.
- `update_board()`: fetch stored message; on `NotFound` post+pin new one.

- [ ] Manual check: run bot in a test server, exercise each command, delete the pinned message and run `/drop` (re-posts).

### Task 5: Setup guide

**Files:** Create `README.md` (pt-BR): create app in Discord Developer Portal, enable bot, invite URL with scopes `bot applications.commands` and permissions Send Messages, Embed Links, Manage Messages (pin), Read Message History; fill `.env`/config; `pip install -r requirements.txt`; `python import_existing.py seed/lista_atual.txt`; `python run.py`.

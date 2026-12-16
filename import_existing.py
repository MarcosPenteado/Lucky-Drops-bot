"""CLI: import an existing hand-written drops message into the database."""
from __future__ import annotations

import argparse
from pathlib import Path

from lucky.importer import load_into
from lucky.storage import Storage


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("arquivo", help="text file with the pasted message")
    ap.add_argument("--db", default="data/drops.db")
    args = ap.parse_args()
    text = Path(args.arquivo).read_text(encoding="utf-8")
    st = Storage(args.db)
    added = load_into(st, text)
    league = st.active_league()
    standings = st.standings()
    print(f"Liga {league.name}: {added} drops, {len(standings)} jogadores")
    for name, total, _ in standings:
        print(f"  {name}: {total:g} div")
    st.close()


if __name__ == "__main__":
    main()

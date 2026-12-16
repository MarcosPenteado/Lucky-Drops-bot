from pathlib import Path

import pytest

from lucky.importer import league_name_from_title, load_into, parse
from lucky.storage import Storage

SEED = Path(__file__).resolve().parent.parent / "seed" / "lista_atual.txt"


@pytest.fixture(scope="module")
def text():
    return SEED.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def parsed(text):
    return parse(text)


def test_title_and_players_in_order(parsed):
    title, players = parsed
    assert title.startswith("Lucky Drop da rapaziada")
    assert list(players) == [
        "Paylon", "Nidi", "TORTUGA", "Penemu", "Seedola", "Dread", "Rogue",
    ]


def test_empty_player_kept(parsed):
    assert parsed[1]["Seedola"] == []


def test_irregular_values(parsed):
    players = parsed[1]
    assert players["Nidi"][0] == ("Rakiata", 20.0)
    assert players["Paylon"][0] == ("Rakiata", 20.0)
    assert ("base bow 3slot", 8.0) in players["Paylon"]
    assert ("diallas  disire", 33.0) in players["Paylon"]
    assert players["Penemu"] == [("Svalin", 6.0)]
    assert ("Elmo raro", 10.0) in players["Nidi"]
    assert ("Pale Sovereign (mecanica da liga boss final)", 8.0) in players["Nidi"]
    assert ("jewl liga", 10.0) in players["Paylon"]


def test_tortuga(parsed):
    items = parsed[1]["TORTUGA"]
    assert len(items) == 7
    assert sum(v for _, v in items) == 83


def test_decimal_comma_and_ignored_lines():
    title, players = parse("T 2.0 :\nA :\nfoo 4,5 div\nsem valor aqui\n")
    assert players == {"A": [("foo", 4.5)]}


def test_league_name_from_title(parsed):
    assert league_name_from_title(parsed[0]) == "1.0"
    assert league_name_from_title("Lucky Drop X 2.5 :") == "2.5"


def test_load_into_seed(text):
    st = Storage(":memory:")
    added = load_into(st, text)
    assert added == sum(len(v) for v in parse(text)[1].values())
    standings = st.standings()
    assert len(standings) == 7
    assert dict((n, t) for n, t, _ in standings)["Seedola"] == 0
    assert st.active_league().name == "1.0"


def test_load_into_new_league_when_active_has_drops(text):
    st = Storage(":memory:")
    load_into(st, text)
    load_into(st, text)
    assert st.active_league().name == "1.0"
    assert len(st.standings()) == 7  # new league holds the second import

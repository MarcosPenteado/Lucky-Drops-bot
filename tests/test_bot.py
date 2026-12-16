import discord
import pytest

from lucky.bot import board_title, create_bot, parse_valor, resolve_player
from lucky.storage import Storage
from run import load_apelidos


@pytest.mark.parametrize(
    "text,expected",
    [("4,5", 4.5), ("4.5", 4.5), (" 20 ", 20.0), ("6", 6.0)],
)
def test_parse_valor_ok(text, expected):
    assert parse_valor(text) == expected


@pytest.mark.parametrize("text", ["abc", "", "0", "-3", "nan", "inf", "-inf", "1,2,3"])
def test_parse_valor_invalid(text):
    with pytest.raises(ValueError):
        parse_valor(text)


def test_board_title():
    assert board_title("1.0") == (
        "Lucky Drop da rapaziada (de qualquer fonte acima de 5 div) POE 2 1.0"
    )


def test_resolve_player_by_discord_id():
    s = Storage(":memory:")
    pid = s.get_or_create_player("Existente", 42)
    assert resolve_player(s, {"Paylon": 42}, 42, "Outro") == pid


def test_resolve_player_by_nickname():
    s = Storage(":memory:")
    pid = resolve_player(s, {"Paylon": 42}, 42, "DisplayName")
    assert s.standings()[0][0] == "Paylon"
    assert s.find_player_by_discord_id(42) == pid


def test_resolve_player_by_display_name():
    s = Storage(":memory:")
    pid = resolve_player(s, {"Paylon": 42}, 7, "Fulano")
    assert s.standings()[0][0] == "Fulano"
    assert s.find_player_by_discord_id(7) == pid


def test_create_bot_commands():
    s = Storage(":memory:")
    bot = create_bot(s, {}, intents=discord.Intents.default())
    names = {c.name for c in bot.tree.get_commands()}
    assert names == {"drop", "desfazer", "remover", "placar", "novaliga"}


def test_load_apelidos_example():
    assert load_apelidos("config.example.toml") == {"Paylon": 123456789012345678}


def test_load_apelidos_missing(tmp_path):
    assert load_apelidos(str(tmp_path / "nope.toml")) == {}


def test_load_apelidos_bom(tmp_path):
    p = tmp_path / "c.toml"
    p.write_bytes(b"\xef\xbb\xbf[apelidos]\nA = 1\n")
    assert load_apelidos(str(p)) == {"A": 1}
import discord
import pytest

from lucky.bot import (board_title, create_bot, lookup_player, parse_valor,
                       resolve_player)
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
    assert resolve_player(s, {"Paylon": 99}, 42, "Outro", "outro") == pid
    assert len(s.standings()) == 1


def test_resolve_player_by_nickname():
    s = Storage(":memory:")
    pid = resolve_player(s, {"Paylon": 42}, 42, "DisplayName", "dn")
    assert s.standings()[0][0] == "Paylon"
    assert s.find_player_by_discord_id(42) == pid


def test_resolve_player_by_display_name():
    s = Storage(":memory:")
    pid = resolve_player(s, {"Paylon": 42}, 7, "Fulano", "fulano")
    assert s.standings()[0][0] == "Fulano"
    assert s.find_player_by_discord_id(7) == pid


def test_resolve_player_config_added_later_wins():
    s = Storage(":memory:")
    imported = s.get_or_create_player("Paylon", None)  # importer row
    early = resolve_player(s, {}, 42, "PaylonBR", "paylon")  # before config
    assert early != imported
    # config fixed later: the imported row takes over
    assert resolve_player(s, {"Paylon": 42}, 42, "PaylonBR", "paylon") == imported
    assert s.find_player_by_name("Paylon") == (imported, 42)


def test_resolve_player_name_collision_does_not_steal():
    s = Storage(":memory:")
    owner = s.get_or_create_player("Rogue", 1)
    pid = resolve_player(s, {}, 2, "Rogue", "rogue_2")
    assert pid != owner
    assert s.find_player_by_name("Rogue (rogue_2)") == (pid, 2)
    assert resolve_player(s, {}, 2, "Rogue", "rogue_2") == pid
    assert s.drops_for_player(owner) == []


def test_resolve_player_unlinked_name_reserved_by_config():
    s = Storage(":memory:")
    imported = s.get_or_create_player("Nidi", None)
    # user 5 shows as "Nidi" but config says Nidi is user 3
    pid = resolve_player(s, {"Nidi": 3}, 5, "Nidi", "impostor")
    assert pid != imported
    assert s.find_player_by_name("Nidi") == (imported, None)


def test_lookup_player_never_creates():
    s = Storage(":memory:")
    assert lookup_player(s, {"Paylon": 42}, 42, "X") is None
    assert lookup_player(s, {}, 7, "Fulano") is None
    assert s.standings() == []


def test_lookup_player_finds_config_id_and_name():
    s = Storage(":memory:")
    paylon = s.get_or_create_player("Paylon", None)
    other = s.get_or_create_player("Rogue", 1)
    free = s.get_or_create_player("Dread", None)
    mine = s.get_or_create_player("Meu", 7)
    assert lookup_player(s, {"Paylon": 42}, 42, "X") == paylon
    assert lookup_player(s, {}, 7, "Qualquer") == mine
    assert lookup_player(s, {}, 2, "Rogue") is None  # linked to someone else
    assert lookup_player(s, {}, 3, "dread") == free
    assert lookup_player(s, {"Dread": 4}, 3, "Dread") is None
    assert len(s.standings()) == 4


def test_create_bot_commands():
    s = Storage(":memory:")
    bot = create_bot(s, {}, intents=discord.Intents.default())
    names = {c.name for c in bot.tree.get_commands()}
    assert names == {"drop", "desfazer", "remover", "placar", "novaliga"}
    # same bot instance (each create_bot emits discord.py's DeprecationWarning)
    item = bot.tree.get_command("drop").get_parameter("item")
    assert item.type == discord.AppCommandOptionType.string
    # for strings discord.py sends min/max_value as min_length/max_length
    assert (item.min_value, item.max_value) == (1, 100)
    am = bot.allowed_mentions
    assert am is not None
    assert not am.everyone and not am.users and not am.roles


def test_load_apelidos_example():
    assert load_apelidos("config.example.toml") == {}
    text = open("config.example.toml", encoding="utf-8").read()
    for nick in ("Paylon", "Nidi", "TORTUGA", "Penemu", "Seedola", "Dread", "Rogue"):
        assert f"{nick} = 0" in text


def test_load_apelidos_ignores_placeholders(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('[apelidos]\nA = 0\nB = "123"\nC = true\nD = 55\n', encoding="utf-8")
    assert load_apelidos(str(p)) == {"D": 55}


def test_load_apelidos_missing(tmp_path):
    assert load_apelidos(str(tmp_path / "nope.toml")) == {}


def test_load_apelidos_bom(tmp_path):
    p = tmp_path / "c.toml"
    p.write_bytes(b"\xef\xbb\xbf[apelidos]\nA = 1\n")
    assert load_apelidos(str(p)) == {"A": 1}
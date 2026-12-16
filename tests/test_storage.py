import pytest

from lucky.storage import Storage


@pytest.fixture
def st():
    return Storage(":memory:")


def test_active_league_default(st):
    lg = st.active_league()
    assert lg.name == "1.0" and lg.active is True
    assert lg.board_channel_id is None and lg.board_message_id is None


def test_standings_ranked_and_empty_players(st):
    a = st.get_or_create_player("Zed", None)
    b = st.get_or_create_player("alice", None)
    st.get_or_create_player("Seedola", None)
    st.add_drop(a, "Mirror", 20, 1)
    st.add_drop(b, "Orb", 4.5, 1)
    st.add_drop(b, "Orb2", 15.5, 1)
    res = st.standings()
    assert [r[0] for r in res] == ["alice", "Zed", "Seedola"]
    assert [r[1] for r in res] == [20, 20, 0]
    assert [d.item for d in res[0][2]] == ["Orb", "Orb2"]
    assert res[2][2] == []


def test_player_case_insensitive_and_discord_id(st):
    p = st.get_or_create_player("Tortuga", None)
    assert st.get_or_create_player("TORTUGA", 55) == p
    assert st.find_player_by_discord_id(55) == p
    assert st.standings()[0][0] == "Tortuga"
    assert st.find_player_by_discord_id(99) is None
    assert st.get_or_create_player("tortuga", 77) == p
    assert st.find_player_by_discord_id(77) is None


def test_undo_last_only_own_drop(st):
    p = st.get_or_create_player("A", None)
    d1 = st.add_drop(p, "x", 1, 10)
    st.add_drop(p, "y", 2, 20)
    got = st.undo_last(10)
    assert got.id == d1 and got.item == "x" and got.created_by == 10
    assert st.undo_last(10) is None
    assert len(st.drops_for_player(p)) == 1


def test_new_league_isolates_drops(st):
    p = st.get_or_create_player("A", None)
    st.add_drop(p, "x", 5, 1)
    lg = st.new_league("2.0")
    assert lg.name == "2.0" and st.active_league().id == lg.id
    assert st.standings() == []
    st.set_board(1, 2)
    assert st.active_league().board_message_id == 2
    assert st.active_league().board_channel_id == 1
    p2 = st.get_or_create_player("A", None)
    assert p2 != p
    assert st.undo_last(1) is None


def test_remove_drop(st):
    p = st.get_or_create_player("A", None)
    d = st.add_drop(p, "x", 5, 1)
    assert st.remove_drop(d) is True
    assert st.remove_drop(d) is False
    assert st.drops_for_player(p) == []


def test_file_path_creates_parent(tmp_path):
    s = Storage(str(tmp_path / "sub" / "db.sqlite"))
    assert s.active_league().name == "1.0"

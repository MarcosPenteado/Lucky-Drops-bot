from lucky.render import fmt_div, render_board
from lucky.storage import Drop


def _d(i, item, value, player_id=1):
    return Drop(id=i, player_id=player_id, item=item, value=value,
                created_by=1, created_at="2026-01-01T00:00:00")


def test_fmt_div():
    assert fmt_div(20.0) == "20"
    assert fmt_div(4.5) == "4.5"
    assert fmt_div(4.25) == "4.25"
    assert fmt_div(0.1 + 0.2) == "0.3"
    assert fmt_div(0) == "0"


def _tortuga():
    items = [("Base de crossbow", 5), ("Heart of the well", 5),
             ("The hammer of faith", 10), ("Ataluis Bloodletting", 31),
             ("Cetro de Minion azul", 20), ("Heart of the well", 6),
             ("Heart of the well", 6)]
    drops = [_d(i, n, v) for i, (n, v) in enumerate(items, 1)]
    return ("TORTUGA", 83.0, drops)


def test_board_contents():
    out = render_board("Titulo X", [_tortuga(), ("Seedola", 0.0, [])])
    lines = out.split("\n")
    assert lines[0] == "Titulo X"
    assert lines[1] == ""
    assert "TORTUGA — 83 div" in out
    assert "• Ataluis Bloodletting (31 div)" in out
    assert "\n\nSeedola — 0 div" in out
    assert out.endswith("Seedola — 0 div")
    # given order preserved (oldest first)
    assert out.index("Base de crossbow") < out.index("Cetro de Minion azul")


def test_truncates_over_limit():
    drops = [_d(i, f"Item numero {i}", 5.5) for i in range(1, 400)]
    standings = [("Big", 999.0, drops), ("Small", 5.0, [_d(1000, "Keep", 5)])]
    out = render_board("T", standings, limit=4096)
    assert len(out) <= 4096
    assert "+" in out
    assert "Big — 999 div" in out and "Small — 5 div" in out
    assert "… +" in out and " itens" in out
    # oldest dropped first: newest kept
    assert "Item numero 399" in out
    assert "Item numero 1 (" not in out
    assert "• Keep (5 div)" in out


def test_truncation_marker_count_matches_hidden():
    drops = [_d(i, f"Item {i:03d}", 5) for i in range(1, 60)]
    out = render_board("T", [("P", 295.0, drops)], limit=500)
    shown = out.count("• Item")
    assert f"… +{59 - shown} itens" in out


def test_escape_applies_to_names_and_items_only():
    esc = lambda s: s.replace("*", "\\*")  # noqa: E731
    st = [("**Bold**", 5.0, [_d(1, "*Orb*", 5)])]
    out = render_board("T *x*", st, escape=esc)
    assert out.startswith("T *x*\n\n")
    assert "\\*\\*Bold\\*\\* — 5 div" in out
    assert "• \\*Orb\\* (5 div)" in out


def test_escape_respects_limit():
    esc = lambda s: s.replace("_", "\\_")  # noqa: E731
    drops = [_d(i, "a_b_c_d_e_f", 5) for i in range(1, 200)]
    out = render_board("T", [("P_P", 995.0, drops)], limit=500, escape=esc)
    assert len(out) <= 500
    assert "P\\_P — 995 div" in out


def test_headers_alone_exceed_limit_hard_cut():
    st = [(f"Player{i}", 1.0, [_d(i, "x", 1)]) for i in range(50)]
    out = render_board("T", st, limit=100)
    assert len(out) <= 100

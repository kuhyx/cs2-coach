from coach import nadelandmark as m

MARKED = {"view": "hints", "mark": m.TEST_MARK, "throw_line": f"{m.TEST_MARK}: JUMPTHROW", "mark_pictured": None}
BLIND = {"view": "blind", "mark": None, "throw_line": "A Short: left click", "mark_pictured": m.TEST_MARK}


def passed(rows):
    return [ok for _, ok in m.checks(rows)]


def test_named_hidden_and_pictured():
    assert passed([MARKED, BLIND]) == [True, True, True]


def test_no_rows():
    assert passed([]) == [False, False, False]


def test_shown_blind_fails():
    leak = {**BLIND, "throw_line": f"{m.TEST_MARK}: left click", "mark_pictured": None}
    assert passed([MARKED, leak]) == [True, False, False]
    assert passed([{**MARKED, "view": "call"}])[:2] == [False, False]

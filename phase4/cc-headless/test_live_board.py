"""Line shape for the overnight terminal board. No databases."""
from datetime import datetime

import live_board as board


def test_change_is_blank_on_the_first_print():
    row = {
        "s2": 10, "saved": 2, "failed": 1, "next": "a.com:5 new",
        "measured": 100, "ready": 7, "pushed": 3,
        "untemplated": 4, "working": "b.com:9",
        "templated_hour": 1, "templated": 20,
    }
    text = board.render(row, None)
    assert "S2 10" in text
    assert "5m saved 2 / failed 1" in text
    assert "next a.com:5 new" in text
    assert "Cat1+Cat2 100 (—)" in text
    assert "ready 7 (—)" in text
    assert "pushed 3 (—)" in text
    assert "untemplated 4" in text
    assert "working b.com:9" in text
    assert "templated 1h 1" in text
    assert "templated 20" in text


def test_later_print_shows_the_change():
    prev = {"measured": 100, "ready": 7, "pushed": 3}
    row = {
        "s2": 9, "saved": 0, "failed": 0, "next": "none",
        "measured": 112, "ready": 7, "pushed": 8,
        "untemplated": 4, "working": "none",
        "templated_hour": 0, "templated": 20,
    }
    text = board.render(row, prev)
    assert "Cat1+Cat2 112 (+12)" in text
    assert "ready 7 (+0)" in text
    assert "pushed 8 (+5)" in text


def test_stop_is_the_next_eight_am():
    evening = datetime(2026, 10, 22, 22, 40)
    assert board.stop_at(8, evening) == datetime(2026, 10, 23, 8, 0)
    morning = datetime(2026, 10, 23, 7, 0)
    assert board.stop_at(8, morning) == datetime(2026, 10, 23, 8, 0)

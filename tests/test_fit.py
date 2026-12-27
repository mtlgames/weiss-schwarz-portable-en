"""Names are measured at their widest, so no dialogue row outgrows its box when the game puts one in."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import extract
import fit
import textcodec
from editions import EDITIONS

pytestmark = pytest.mark.skipif(not all(e["rom"].is_file() for e in EDITIONS.values()), reason="needs both dumps")


def test_every_name_token_is_measured():
    assert set(fit.values()) == set(textcodec.PLACEHOLDERS.values())
    widest = fit.width("{given}")
    assert widest == max(fit.width(c * fit.NAME_LENGTH) for c in fit.NAME_CHARS)
    assert fit.width("{p1}") == fit.width("{p2}") == fit.width("{family}") == widest
    english = {e["jp"]: e["en"] for es in extract.existing().values() for e in es if e["box"] == "name"}
    for tag, names in fit.GAME_NAMES.items():
        assert fit.width(tag) == max(fit.width(english[jp]) for jp in names)


def test_a_starter_deck_keeps_its_whole_name():
    """The player's own deck is stored with 24 bytes of name; a longer one is cut in the middle of a word."""
    names = [e["en"] for es in extract.existing().values() for e in es if e["box"] == "deckinfo" and "トライアル" in e["jp"]]
    assert len(names) == 8
    assert not [name for name in names if len(name.encode("cp932")) > 24]


def test_an_unknown_tag_has_no_width():
    with pytest.raises(ValueError, match="unknown tag"):
        fit.width("Hello, {nobody}.")


def test_no_word_stands_alone_on_the_last_row():
    line = "I'm a beginner at Weiss Schwarz, but I'll do my best. Nice to meet you all!"
    assert fit.rows(line, 384)[1] == "all!"
    assert fit.settled(fit.rows(line, 384), 384) == ["I'm a beginner at Weiss Schwarz, but I'll do my best.",
                                                     "Nice to meet you all!"]
    assert fit.settled(["All of it on one row."], 384) == ["All of it on one row."]


@pytest.mark.parametrize("ident, lost", [("ev0026-25", "or"), ("ev0060-163", "let"), ("ev0032-56", "today.")])
def test_a_long_name_takes_no_word_off_the_box(ident, lost):
    """The rows the build stores, with the widest names put in: both fit, and no word is left out."""
    table = fit.budgets()
    entry = next(e for es in extract.existing().values() for e in es if e["id"] == ident)
    stored = fit.wrapped(entry, table)
    rows = [fit.expand(row) for row in stored.split("\\n")]
    assert len(rows) <= table["dialogue"][1]
    assert all(fit.width(row) <= table["dialogue"][0] for row in rows), rows
    assert lost in stored.replace("\\n", " ").split()
    assert stored.replace("\\n", " ") == entry["en"]


@pytest.mark.parametrize("spaces, text, fault", [
    (1, "Macross Frontier", "starts left"), (12, "Kumiko Watanabe (Totonyan)", "breaks"),
    (11, "Kumiko Watanabe (Totonyan)", None)])
def test_a_credit_stays_in_one_piece_on_the_screen(spaces, text, fault):
    found = fit.faults("\u3000" * spaces + text, "credits", fit.budgets())
    assert any(fault in f for f in found) if fault else not found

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


def test_an_unknown_tag_has_no_width():
    with pytest.raises(ValueError, match="unknown tag"):
        fit.width("Hello, {nobody}.")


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

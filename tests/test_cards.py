"""tools/cards.py and tools/gfx.py: what the drawn cards and labels hold."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import cards  # noqa: E402
import gfx  # noqa: E402


def test_icons_become_words_and_other_tags_go():
    assert cards.plain("{i:ea40} When this card is {i:ea46}, <<Magic>>{br}characters") == (
        "[AUTO] When this card is REST, «Magic» characters")
    assert cards.plain("({i:ea4b}: When this card triggers)") == "(COMEBACK: When this card triggers)"


def test_rows_break_at_spaces_inside_the_width():
    f = cards.font("FiraSansCondensed-Medium.ttf", 40)
    rows = cards.wrapped("All your characters get +1000 power and +1 soul.", f, 300)
    assert " ".join(rows) == "All your characters get +1000 power and +1 soul."
    assert len(rows) > 1 and all(cards.length(r, f) <= 300 for r in rows)


@pytest.mark.parametrize("path", sorted(gfx.GFX.glob("*.tsv")), ids=lambda p: p.stem)
def test_label_tables_use_known_styles(path):
    if path.stem in ("styles", "kept"):
        return
    for key, _, _, style, text, _ in gfx.labels(path.stem):
        assert style in gfx.styles(), f"{path.stem} {key}: {text!r}"

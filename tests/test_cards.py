"""tools/cards.py and tools/gfx.py: what the drawn cards and labels hold."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import cards  # noqa: E402
import gfx  # noqa: E402


def test_icons_become_words_and_other_tags_go():
    assert cards.plain("{i:ea40} When this card is {i:ea46}, <<Magic>>{br}characters") == (
        "[AUTO] When this card is REST, «Magic» characters")
    assert cards.plain("({i:ea4b}: When this card triggers)") == "(COMEBACK: When this card triggers)"


def test_symbols_are_printed_and_unknown_codes_refused():
    assert cards.spelled("Get Well Soon{i:ea4f}") == "Get Well Soon♡"
    assert cards.plain('When "Rainbow-Colored{i:ea68}Kuma Kuma" is placed') == 'When "Rainbow-Colored♥Kuma Kuma" is placed'
    f = cards.font("Grenze-wght.ttf", 44)
    assert [part for part, _ in cards.runs("Soon♡", f)] == ["Soon", "♡"]
    for text in ("{i:ea99}", "{given}"):
        with pytest.raises(ValueError):
            cards.spelled(text)


@pytest.mark.skipif(not (ROOT / "work/gim/index.tsv").is_file(), reason="needs the unpacked textures")
def test_tilted_cards_change_only_inside_the_cards():
    """The transparent ground around them and its edge stay as they were."""
    old, new = cards.texture("7607_422A0"), cards.askew("7607_422A0")
    assert old.getchannel("A").tobytes() == new.getchannel("A").tobytes()
    assert old.crop((0, 0, 256, 160)).tobytes() == new.crop((0, 0, 256, 160)).tobytes()  # the art above the texts
    assert old.tobytes() != new.tobytes()


@pytest.mark.skipif(not (ROOT / "work/gim/index.tsv").is_file(), reason="needs the unpacked textures")
@pytest.mark.parametrize("base", ["SY_W08_075", "MK_S11_049", "NS_W04_100", "RG_W10_048", "ID_W10_100"])
def test_no_japanese_is_left_around_a_climax_name(base):
    """The rows of the plate above the letters have one colour each: the strip that lies lower, small print over a name."""
    key, strip = cards.climax(base)
    scale, left, bottom, start, wide, *_ = cards.OTHER.get(base, cards.STRIP if strip else cards.WHOLE)
    im = cards.animation(base)[key].convert("RGB")
    im = im.rotate(90, expand=True) if strip else im
    x, right, y = round(left + scale * start), round(left + scale * (start + wide)), round(bottom - scale * 23)
    rows = np.asarray(im.crop((x, y - 3, right, y)), np.int16).max(axis=2)
    assert np.abs(rows - np.median(rows, axis=1)[:, None]).max() < 60


def test_rows_break_at_spaces_inside_the_width():
    f = cards.font("FiraSansCondensed-Medium.ttf", 40)
    rows = cards.wrapped("All your characters get +1000 power and +1 soul.", f, 300)
    assert " ".join(rows) == "All your characters get +1000 power and +1 soul."
    assert len(rows) > 1 and all(cards.length(r, f) <= 300 for r in rows)


@pytest.mark.parametrize("path", sorted(gfx.GFX.glob("*.tsv")), ids=lambda p: p.stem)
def test_label_tables_use_known_styles(path):
    if path.stem not in gfx.groups():
        return
    for key, _, _, style, text, _ in gfx.labels(path.stem):
        assert style in gfx.styles(), f"{path.stem} {key}: {text!r}"

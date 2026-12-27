"""tools/leftover.py must find a Japanese string left in an otherwise translated table or program."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bin_format  # noqa: E402
import eboot  # noqa: E402
import extract  # noqa: E402
import insert  # noqa: E402
import leftover  # noqa: E402
import textcodec  # noqa: E402
from editions import EDITIONS  # noqa: E402

needs_dumps = pytest.mark.skipif(not all(e["rom"].is_file() for e in EDITIONS.values()), reason="needs both dumps")


def test_placeholders_icons_and_narrow_letters_are_not_japanese():
    for text in ("<主人公苗字>-kun, <江賀○>!", "鵝 When placed", "麩", "ｱｲｳ", "Rock・and・roll ー"):
        assert not leftover.japanese(text.encode("cp932")), text
    assert leftover.japanese("<主人公苗字>くん".encode("cp932"))


@needs_dumps
def test_one_japanese_display_string_left_in_a_translated_table():
    files, names = extract.load()
    h = next(h for h, name in names.items() if name == "TUTORIAL/TUTORIAL1/INTEGRATE.BXI")
    data = files[h][0]
    edits = {(p, i): b"English" for p, (_, _, strings) in enumerate(bin_format.pools(data))
             for i, s in enumerate(strings) if leftover.japanese(s)}
    assert leftover.bin_hits(names[h], bin_format.build(data, edits)) == []
    left = sorted(edits)[len(edits) // 2]
    del edits[left]
    hits = leftover.bin_hits(names[h], bin_format.build(data, edits))
    assert [text for _, text in hits] == [leftover.visible(bin_format.pools(data)[left[0]][2][left[1]])]


@needs_dumps
def test_one_card_name_left_japanese_in_the_program():
    """Its hidden second copy is meant; the one that is drawn is not."""
    orig = eboot.load()
    old = eboot.Elf(orig)
    refs = old.refs()
    name = next(raw for _, fields in eboot.cards(old, refs)
                if leftover.japanese(raw := old.cstr(fields[eboot.CARD_FIELDS.index("name")])))
    texts = insert.english(extract.existing())
    clean = leftover.program_hits(insert.executable("weiss", texts).finish(), orig)
    del texts[textcodec.decode(name)]
    new = leftover.program_hits(insert.executable("weiss", texts).finish(), orig)
    assert [text for _, text in set(new) - set(clean)] == [leftover.visible(name)]

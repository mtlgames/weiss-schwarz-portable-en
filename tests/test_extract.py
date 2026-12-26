"""Phase 4: script/ holds every Japanese string of the game, and each one goes back to its original bytes."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bin_format
import eboot
import extract
import luac
import luatext
import textcodec
from editions import EDITIONS

pytestmark = pytest.mark.skipif(not EDITIONS["weiss"]["rom"].is_file(), reason="needs the Weiss dump")
KANA = re.compile("[ぁ-ゖァ-ヺ]")


@pytest.fixture(scope="module")
def game():
    files, names = extract.load()
    data = eboot.load()
    elf = eboot.Elf(data)
    refs = elf.refs()
    return {"files": files, "names": names, "eboot": data, "elf": elf, "refs": refs,
            "sources": list(extract.sources(files, names, data))}


@pytest.fixture(scope="module")
def script():
    return extract.existing()


def raw_strings(game):
    """Every non-ASCII string of the game, read straight from the containers, not through extract.sources().

    The pieces card abilities are joined from are left out: test_abilities_cover_their_pieces has them."""
    pieces = eboot.pieces_of_abilities(game["refs"])
    for data, kind in game["files"].values():
        if kind == "luac":
            for f in luac.functions(luac.parse(data)):
                yield from (v for t, v in f["const"] if t == 4 and luatext.japanese(v))
        elif kind in ("bin", "gz.BIN"):
            for _, _, strings in bin_format.pools(data):
                yield from (s for s in strings if luatext.japanese(s))
    yield from (s for at, s in eboot.strings(game["elf"], game["refs"]).items() if at not in pieces)


def test_abilities_cover_their_pieces(game, script):
    """Every ability is in the script as the whole text the game joins; only pieces no ability uses are left out."""
    elf, refs = game["elf"], game["refs"]
    records = eboot.abilities(elf, refs)
    have = {e["jp"] for es in script.values() for e in es}
    assert all(textcodec.decode(text) in have for text, _ in records)
    for text, used in records:
        assert all(elf.cstr(at) in text for at in used)
        assert textcodec.encode(textcodec.decode(text)) == text
    unused = eboot.pieces_of_abilities(refs) - set().union(*(used for _, used in records))
    assert len(unused) == eboot.UNUSED_PIECES, [elf.cstr(at).decode("cp932") for at in unused]


def test_encode_decode_gives_the_original_bytes(game):
    for s in set(raw_strings(game)):
        assert textcodec.encode(textcodec.decode(s)) == s


def test_every_string_is_in_the_script(game, script):
    have = {e["jp"] for es in script.values() for e in es}
    missing = {jp for jp in map(textcodec.decode, set(raw_strings(game))) if extract.has_text(jp) and jp not in have}
    assert not missing, sorted(missing)[:10]


def test_script_is_the_current_extraction(game, script):
    fresh = extract.entries(game["sources"])
    strip = lambda files: {n: [(e["id"], e["jp"], e["box"]) for e in es] for n, es in files.items()}
    assert strip(script) == strip(fresh), "run python -X utf8 tools/extract.py"
    ids = [e["id"] for es in script.values() for e in es]
    assert len(ids) == len(set(ids))
    for es in script.values():
        for e in es:
            textcodec.encode(e["jp"])


def test_eboot_text_outside_the_region_is_not_missed(game):
    """Past the text region and in unreferenced pieces nothing reads as Japanese text."""
    elf, refs = game["elf"], game["refs"]
    for at, data in eboot.pieces(elf):
        text = eboot.japanese(data)
        if not text:
            continue
        if at not in refs:
            assert len(KANA.findall(text)) < 2, f"unreferenced text at {at:#x}"
        elif not eboot.TEXT[0] <= at < eboot.TEXT[1]:
            assert len(extract.LETTERS.findall(text)) < 2, f"text outside the region at {at:#x}"


def test_a_string_right_after_a_number_is_found(game, script):
    """No NUL parts it from the double before it, so looking between NULs missed this battle choice."""
    assert game["eboot"][game["elf"].offset(0x10C9B8) - 1] != 0
    assert any(e["jp"] == "手札交換をしない" for es in script.values() for e in es)


def test_no_pointer_lands_inside_a_string(game):
    """So a string can be moved by rewriting the pointers to its start."""
    for at, data in eboot.strings(game["elf"], game["refs"]).items():
        inside = [a for a in range(at + 1, at + len(data)) if a in game["refs"]]
        assert not inside, f"{at:#x} referenced at {[hex(a) for a in inside]}"


def test_both_editions_have_the_same_strings(game):
    other = eboot.Elf(eboot.load("schwarz"))
    assert eboot.strings(other, other.refs()) == eboot.strings(game["elf"], game["refs"])


def test_bin_tables_rebuild(game):
    tables = [d for d, kind in game["files"].values() if kind in ("bin", "gz.BIN")]
    for d in tables:
        assert bin_format.build(d, {}) == d
    d = max(tables, key=len)
    before = bin_format.pools(d)
    p = next(i for i, (_, _, ss) in enumerate(before) if ss)
    grown = bin_format.pools(bin_format.build(d, {(p, 0): b"a longer string than before"}))
    assert grown[p][2][0] == b"a longer string than before"
    assert [ss[1:] for _, _, ss in grown] == [ss[1:] for _, _, ss in before]


def test_tags():
    sample = "<主人公名前>、\n麁キャラ鹽§次＃"
    jp = "{given}、\\n{hl}キャラ{/hl}{br}次{page}"
    assert textcodec.decode(sample.encode("cp932")) == jp
    assert textcodec.encode(jp) == sample.encode("cp932")
    assert textcodec.decode(b"\xea\x46\xfb\xfc") == "{i:ea46}{x:fbfc}"
    assert textcodec.encode("{i:ea46}{x:fbfc}") == b"\xea\x46\xfb\xfc"
    assert extract.auto_english("‥‥！？") == "...!?"
    assert extract.auto_english("はい") == ""


def test_rerun_keeps_the_english(script):
    old = {"a": [{"id": "1", "jp": "はい", "en": "Yes", "box": "ui", "status": "done"}]}
    fresh = {"b": [{"id": "2", "jp": "はい", "en": "", "box": "ui"}]}
    out, lost = extract.merged(fresh, old)
    assert not lost and out["b"][0]["en"] == "Yes" and out["b"][0]["status"] == "done"
    assert extract.merged({}, old)[1] == ["はい"]

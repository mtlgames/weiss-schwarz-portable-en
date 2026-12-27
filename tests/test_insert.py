"""Phase 5: a build with every string replaced (the marker build) reads the new text wherever the game read the old one."""
import json
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bin_format
import brp
import eboot
import ebootw
import extract
import fit
import fontboxes
import gamefont
import insert
import luac
import luatext
import scenes
import textcodec
from editions import EDITIONS

pytestmark = pytest.mark.skipif(not all(e["rom"].is_file() for e in EDITIONS.values()), reason="needs both dumps")


@pytest.fixture(scope="module")
def texts():
    """{Japanese: marker text}; the same as insert.marker(), which also writes a file."""
    table, out = fit.budgets(), {}
    script = extract.existing()
    for n, e in enumerate(e for name in sorted(script) for e in script[name]):
        if e["box"] not in insert.JAPANESE:
            out[e["jp"]] = fit.ruler(e, insert.tag(n), table) or insert.marker_text(e, insert.tag(n))
    return out


def expected(texts, raw):
    text = texts.get(textcodec.decode(raw))
    return raw if text is None else textcodec.encode(insert.drawable(text))


# ---- EBOOT

@pytest.fixture(scope="module", params=sorted(EDITIONS))
def patched(request, texts):
    old = eboot.Elf(eboot.load(request.param))
    writer = insert.executable(request.param, texts)
    return old, old.refs(), eboot.Elf(writer.finish())


def address(elf, ref):
    """What a reference points at, from the words of the code themselves."""
    if ref[0] == "32":
        return elf.word(ref[1])
    low = elf.word(ref[2]) & 0xFFFF
    return ((elf.word(ref[1]) & 0xFFFF) << 16) + (low - 0x10000 if low & 0x8000 else low)


def text_at(elf, vaddr):
    """The string at an address, the blob behind .bss included (Elf.cstr knows the first segment only)."""
    start = elf.offset(vaddr)
    return elf.data[start:elf.data.index(0, start)]


def test_every_reference_reads_the_new_string(patched, texts):
    old, refs, new = patched
    pieces, seen = eboot.pieces_of_abilities(refs), 0
    for at, raw in eboot.strings(old, refs).items():
        if at in pieces:
            continue
        for ref in refs[at]:
            assert address(old, ref) == at
            want = raw if at in eboot.NAME_SEARCHES else expected(texts, raw)
            assert text_at(new, address(new, ref)) == want, (hex(at), ref)
            seen += 1
    assert seen > 3000


def test_a_cards_name_is_followed_by_the_japanese_one(patched, texts):
    """The name list of a card in battle takes the second one, so names are matched as in the original."""
    old, refs, new = patched
    for at, fields in eboot.cards(old, refs):
        raw, name = old.cstr(fields[2]), new.word(at + 8)
        assert text_at(new, name) == expected(texts, raw)
        assert text_at(new, name + len(text_at(new, name)) + 1) == raw


def test_a_string_reached_through_several_luis(patched, texts):
    """The install dialogue: four branches load the high half, one instruction adds the low half."""
    old, refs, new = patched
    assert len({ref[1] for ref in refs[0x10C648]}) == 4 and len({ref[2] for ref in refs[0x10C648]}) == 1
    assert {text_at(new, address(new, ref)) for ref in refs[0x10C648]} == {expected(texts, old.cstr(0x10C648))}


def test_abilities_are_whole_texts(patched, texts):
    old, refs, new = patched
    for k, (raw, _) in enumerate(eboot.abilities(old, refs)):
        assert text_at(new, new.word(ebootw.TABLE + 4 * k)) == expected(texts, raw)


def test_keywords_stay(patched):
    """Card searches compare them with the scripts' own copies."""
    old, _, new = patched
    for at in range(*eboot.KEYWORDS, 4):
        assert text_at(new, new.word(at)) == old.cstr(old.word(at))
    scripts = {e["jp"] for es in extract.existing().values() for e in es if e["box"] in ("keyword", "unused")}
    assert not scripts & set(insert.english(extract.existing()))


def test_code_changes_only_where_meant(patched):
    old, refs, new = patched
    changed = {at for at in range(0, eboot.TEXT[0] & ~3, 4) if old.word(at) != new.word(at)}
    meant = {at for at, _, _ in ebootw.WRAP} | {ebootw.NAME_SLOT[0]} | set(range(0x1BDE8, 0x1BE98, 4))
    meant |= {at for at, _, _ in (*ebootw.NAME_CODE, *ebootw.NAME_CALLS, *ebootw.KEYBOARD_CODE, *ebootw.OWNER_NAME)}
    install = ebootw.install_code(brp.FINAL_SIZE)
    meant |= {at for at, _, _ in install}
    relocated = {at for found in refs.values() for ref in found for at in ref[1:]}
    assert not relocated & {at for at, _, _ in (*ebootw.NAME_CODE, *ebootw.OWNER_NAME, *install)}
    meant |= relocated
    assert changed <= meant, sorted(map(hex, changed - meant))
    assert all(new.word(at) == word for at, _, word in (*ebootw.WRAP, *ebootw.OWNER_NAME, ebootw.NAME_SLOT, *install))


# ---- archive

@pytest.fixture(scope="module")
def archive(texts):
    files, names = extract.load()
    return files, names, insert.archive(texts)


def test_tables_and_scripts_hold_the_new_strings(archive, texts):
    files, _, changed = archive
    replaced = 0
    for h, (data, kind) in files.items():
        new = changed.get(h, data)
        if kind == "luac":
            pairs = []
            for a, b in zip(luac.functions(luac.parse(data)), luac.functions(luac.parse(new)), strict=True):
                searched = luatext.name_searches(a)
                assert all(a["const"][i] == b["const"][i] for i in searched)
                pairs.append([[v for i, (t, v) in enumerate(f["const"]) if t == 4 and i not in searched] for f in (a, b)])
        elif kind in ("bin", "gz.BIN"):
            pairs = [(a, b) for (_, _, a), (_, _, b) in zip(bin_format.pools(data), bin_format.pools(new), strict=True)]
            if h in insert.RIVALS[0]:  # its own test below
                del pairs[insert.RIVALS[0][h]]
        else:
            continue
        for old_strings, new_strings in pairs:
            for a, b in zip(old_strings, new_strings, strict=True):
                assert b == (expected(texts, a) if luatext.japanese(a) else a)
                replaced += a != b
    assert replaced > 30000


def test_opponents_are_named_in_western_order():
    """The scripts join strings 33-42 and 63-72, 43-52 and 73-82 (title and name), 53-62 and 83-92, 93 and 94."""
    files, _ = extract.load()
    family = "小林".encode("cp932")
    assert {h: p for h, (data, kind) in files.items() if kind in ("bin", "gz.BIN")
            for p, (_, _, strings) in enumerate(bin_format.pools(data)) if family in strings} == insert.RIVALS[0]
    texts = insert.english(extract.existing())

    def find(raw):
        text = texts.get(raw.decode("cp932"))
        return None if text is None else text.encode("cp932")

    for h, pool in insert.RIVALS[0].items():
        names = bin_format.pools(insert.tables({h: files[h]}, find)[h])[pool][2]
        assert (names[33], names[63]) == (b"Ai", b"Sato")
        assert (names[40], names[66]) == (b"Naoto", b"Tanaka")
        assert (names[48], names[77]) == (b"Mysterious", b"Hayate")
        assert (names[60], names[90]) == (b"Shogo", b"Tokudaiji")
        assert (names[93], names[94]) == (b"Asao", b"Kishi")


def test_card_effects_select_the_same_cards():
    """Every search of the scripts by name, trait or whole name, on both editions of the text: the original's cards."""
    files, names = extract.load()
    english = insert.english(extract.existing())
    old = eboot.Elf(eboot.load("weiss"))
    new = eboot.Elf(insert.executable("weiss", english).finish())
    records = [at for at, _ in eboot.cards(old, old.refs())]

    def card(elf, at):
        """What the game puts in the name list and the trait list of a card in battle."""
        name = text_at(elf, elf.word(at + 8))
        if elf is new:
            name = text_at(elf, elf.word(at + 8) + len(name) + 1)
        return name, [t for t in (text_at(elf, elf.word(at + 4 * i)) for i in (6, 7)) if t]

    def selected(cards, kind, what):
        match = {1: lambda name, traits: any(t.startswith(what) for t in traits),
                 2: lambda name, traits: what in name, 34: lambda name, traits: what == name}[kind]
        return {n for n, (name, traits) in enumerate(cards) if match(name, traits)}

    def string(chunk, path, i):
        for n in path:
            chunk = chunk["protos"][n]
        return chunk["const"][i][1]

    named = {e["jp"] for es in extract.existing().values() for e in es if e["box"] in ("key", "card-name") and e["en"]}
    before, after, seen = [card(old, at) for at in records], [card(new, at) for at in records], set()
    effects = {h: (data, kind) for h, (data, kind) in files.items() if kind == "luac" and b"EXTRACTION" in data}
    changed = insert.scripts(effects, insert.Lookup(english), names)
    for h, (data, _) in effects.items():
        chunk = luac.parse(changed.get(h, data))
        for path, i, a, uses, _ in luatext.constants(data):
            for m in filter(None, (re.fullmatch(re.escape(luatext.SEARCH) + r"\((1|2|34)\)#5", u) for u in uses)):
                kind, b = int(m[1]), string(chunk, path, i)
                if (kind, a, b) not in seen:
                    seen.add((kind, a, b))
                    assert kind == 1 or textcodec.decode(a) in named, a.decode("cp932")  # an entry of its own, as a name
                    assert selected(before, kind, a) == selected(after, kind, b), (names[h], a.decode("cp932"), b)
    assert {textcodec.decode(a) for _, a, _ in seen} >= {"凛", "士郎", "なのは", "愛", "舞", "椎菜"} and len(seen) > 150
    assert (1, "愛".encode("cp932"), b"Love") in seen and (2, *["愛".encode("cp932")] * 2) in seen


def test_a_scene_line_holds_in_its_scene_only_and_corrects_the_speaker():
    """The hero's "ああ。" is "Yeah."; Minami's in ev0291 is not. ev0328 credits a line of Serina's to the hero."""
    files, names = extract.load()
    lines = extract.scene_lines()
    shared = insert.english(extract.existing())
    assert not {e["id"] for e in lines} & {e["id"] for es in extract.existing().values() for e in es}
    assert all(e["en"] != shared[e["jp"]] or "name" in e for e in lines), "a scene line that says what every scene says"
    changed = insert.scripts(files, insert.Lookup(shared), names, lines)
    hashes = {extract.scene(name): h for h, name in names.items()}

    def said(scene):
        return [(rest[0], rest[1]) for _, kind, *rest in scenes.rows(scenes.flow(changed[hashes[scene]])) if kind == "line"]

    assert "Indeed." in [textcodec.decode(text) for _, text in said("ev0291")]
    assert "Yeah." in [textcodec.decode(text) for _, text in said("ev0218")]
    speaker = {textcodec.decode(text)[:9]: textcodec.decode(who) for who, text in said("ev0328")}
    assert speaker["Yup, it's"] == "Serina"
    with pytest.raises(ValueError, match="not in that scene"):
        insert.scripts(files, insert.Lookup(shared), names, [{**lines[0], "scene": "ev0012"}])


def test_listings_give_the_new_lengths(archive):
    """X/Y.BXI names each table with its unpacked length; the loader reads that many bytes."""
    files, names, changed = archive
    checked = 0
    for h, new in changed.items():
        parent = brp.name_hash(names.get(h, "").rsplit("/", 1)[0] + ".BXI")
        if files[h][1] == "luac" or parent not in changed or parent == h:
            continue
        records = list(insert.LISTED.finditer(changed[parent]))
        assert struct.unpack_from("<I", changed[parent], records[-1].end() - 4)[0] == len(new), names[h]
        checked += 1
    assert checked > 10


# ---- font and boxes

def test_fonts_only_change_the_latin_letters(archive):
    files, _, changed = archive
    for name in gamefont.FONTS:
        h = brp.name_hash(name)
        (height, old), (_, new) = gamefont.load(files[h][0]), gamefont.load(changed[h])
        assert len(files[h][0]) == len(changed[h])
        gone, narrow = set(old) - set(new), set(map(ord, gamefont.NARROW.values()))
        assert set(new) - set(old) == narrow and len(gone) == len(narrow) and all(0x4E00 <= c <= 0x9FFF for c in gone)
        assert {c for c in old if c in new and old[c] != new[c]} <= {*map(ord, gamefont.ASCII), *gamefont.ALIASES}
        assert all(len(pixels) == width * height for width, pixels in new.values())
        assert set(map(ord, gamefont.ASCII)) <= set(new)


def test_no_font_loses_a_glyph_the_english_draws(archive):
    """The hearts, the copyright sign and the bear lie in the places of kanji; a missing glyph shows a star."""
    files, _, changed = archive
    drawn = {c for es in extract.existing().values() for e in es if e["en"] and e["box"] not in ("keyword", "unused")
             for c in map(ord, textcodec.encode(insert.drawable(e["en"])).decode("cp932"))}
    assert {ord(bytes.fromhex(code).decode("cp932")) for code in ("ea4f", "ea5e", "ea5f", "ea68")} <= drawn
    for h in map(brp.name_hash, gamefont.FONTS):
        assert not drawn & (set(gamefont.load(files[h][0])[1]) - set(gamefont.load(changed[h])[1]))


def test_budgets_stay_inside_the_games_canvases(archive):
    """The engine draws into a canvas per box and wraps or cuts there, so a budget is never wider."""
    files, names, _ = archive
    table, seen = fit.budgets(), set()
    for box, records in fontboxes.boxes(files, names).items():
        group = fit.named_group(box)
        if group not in table or group in fit.PAGE_LIMITS:
            continue
        for screen, _, width, _, _ in records:
            assert table[group][0] <= width, (group, screen, box)
        seen.add(group)
    assert len(seen) > 40
    sizes = {b: min(r[2] for r in records) for b, records in fontboxes.boxes(files, names).items()}
    assert fit.PAGE_LIMITS["profile-data"] == tuple(sizes[f"CARD_{n}TEXT"] for n in ("BIRTH", "BLOOD", "CLASS"))


def test_names_kept_in_ram_fit_their_slot():
    """FONT TEXTRAMSET copies a drawn name into 256 x 16 pixels without a check: a wider one overwrites the heap."""
    table = fit.budgets()
    assert all(table[g][0] <= 256 for g in ("deck-name", "trial-deck", "rival-label", "rival-name"))


def test_narrow_letters_only_where_the_normal_ones_overflow():
    deck = next(e for e in json.loads((ROOT / "script/bin/menu.json").read_text(encoding="utf-8")) + json.loads(
        (ROOT / "script/bin/database.json").read_text(encoding="utf-8")) if e["id"] == "b:4801729b.111.4")
    table = fit.budgets()
    long = "THE IDOLM@STER Trial Deck Custom"
    assert fit.drawn(deck, "Mono-Red", table) == "Mono-Red"
    assert fit.drawn(deck, long, table) == fit.gamefont.narrow(long) != long
    assert fit.entry_faults(deck, long, table) == []
    talk = {"id": "ev1-1", "jp": "あ", "box": "message"}
    assert fit.drawn(talk, "a long line of talk " * 20, table) == "a long line of talk " * 20


def test_layout_breaks_at_spaces():
    assert fit.rows("aa bb", fit.width("aa bb")) == ["aa bb"]
    assert fit.rows("aa bb", fit.width("aa bb") - 1) == ["aa", "bb"]
    assert fit.rows("aa  bb", fit.width("aa")) == ["aa", "bb"]
    table = {"dialogue": (100, 2)}
    assert fit.faults("W" * 40, "dialogue", table) and not fit.faults("Hi there", "dialogue", table)
    assert re.match("page 1 takes 3 rows", fit.faults("a{br}b{br}c", "dialogue", table)[0])
    assert fit.faults("November 12{page}Type AB{page}Class 2-3", "profile-data", {"profile-data": (64, 1)}) == []

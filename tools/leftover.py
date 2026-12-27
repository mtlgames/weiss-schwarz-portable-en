"""No Japanese left in the built text: the program each image selects and every script and table of its archive.

  leftover.py [weiss|schwarz ...]     the images in build/; exit 1 on an unexplained hit (check.py inserted runs it)

It reads what was built, not what was extracted, so a string extraction never saw is found too. Every reference of the
program is also followed: it must read the English of what it read in the original. What may stay Japanese, each by its
use:
- program: keyword pieces and trigger marks searches compare (D13), the names battle code searches for and every card's
  hidden second name (D30), the debug messages no working game shows, name substitution codes;
- scripts: the arguments of card name searches (D30);
- anything else: one row in script/leftover_ok.tsv for that place and string: place, string, why."""
import re
import sys
import tempfile
from pathlib import Path

import bin_format
import brp
import eboot
import ebootw
import extract
import insert
import luac
import luatext
import textcodec
import verify
from editions import EDITIONS, ROOT

OK = ROOT / "script/leftover_ok.tsv"
JAPANESE = re.compile("[ぁ-ゖァ-ヺ㐀-鿿々]")  # not ・ー, full-width signs or the half-width codes of the narrow letters
NAME_MARKS = ("麥", "麩")  # what {p1} and {p2} turn into: the game draws the player's name there


def visible(raw):
    """A string as it is drawn: without placeholders, icons and colour codes (cp932 files them under kanji)."""
    try:
        text = textcodec.decode(raw)
    except ValueError:
        text = raw.decode("cp932", "replace")
    text = textcodec.TOKEN.sub("", text)
    for mark in NAME_MARKS:
        text = text.replace(mark, "")
    return text


def japanese(raw):
    return bool(JAPANESE.search(visible(raw)))


def lua_hits(name, data):
    """[(place, string)] of a Lua chunk; what a card name search takes as its argument is meant to be Japanese."""
    out = []
    for f in luac.functions(luac.parse(data)):
        searched = luatext.name_searches(f)
        out += [(f"lua {name}", visible(v)) for i, (t, v) in enumerate(f["const"])
                if t == 4 and v and i not in searched and japanese(v)]
    return out


def bin_hits(name, data):
    """[(place, string)] of the string pools of a BIN table file."""
    return [(f"bin {name} {visible(strings[0])}", visible(s))
            for _, _, strings in bin_format.pools(data) for s in strings if japanese(s)]


def archive_hits(entries, names):
    """[(place, string)] of {hash: stored bytes}."""
    out = []
    for h, stored in entries.items():
        data, kind = brp.unpacked(stored)
        name = names.get(h, f"{h:08x}")
        if kind == "luac":
            out += lua_hits(name, data)
        elif kind in ("bin", "gz.BIN"):
            out += bin_hits(name, data)
    return out


def is_text(raw):
    """Whether bytes outside the string area read as a Japanese string and not as binary data."""
    try:
        text = raw.decode("cp932")
    except UnicodeDecodeError:
        return False
    if any(c < " " and c != "\n" or "｡" <= c <= "ﾟ" for c in text):  # the original has no half-width katakana
        return False
    return len(JAPANESE.findall(visible(raw))) > 1


def string_at(elf, vaddr):
    """The string at an address, the strings behind .bss included (Elf.cstr knows the first segment only)."""
    start = elf.offset(vaddr)
    return elf.data[start:elf.data.index(0, start)]


def target(elf, ref):
    """What a reference of the original points at in `elf`, from its words."""
    if ref[0] == "32":
        return elf.word(ref[1])
    low = elf.word(ref[2]) & 0xFFFF
    return ((elf.word(ref[1]) & 0xFFFF) << 16) + low - (low >> 15 << 16)


def ref_hits(new, old, refs, texts):
    """[(place, string)] of the references that don't read their intended text: the English of the string they read in the
    original, or that string where it stays (D13 keyword table, D30 name searches). A hidden name copy is never it."""
    find = insert.Lookup(texts)
    strings = eboot.strings(old, refs)  # and every card's name, Latin ones too: each moves to hold its hidden copy
    for _, fields in eboot.cards(old, refs):
        name = fields[eboot.CARD_FIELDS.index("name")]
        strings[name] = old.cstr(name)
    abilities = [raw if (text := find(raw)) is None else text for raw, _ in eboot.abilities(old, refs)]
    code = range(0x1BDE8, 0x1BE98)  # ebootw.py's ability lookup: its two address pairs are checked on their own
    out = []

    def check(place, address, want):
        got = string_at(new, address)
        if got != want:
            out.append((f"eboot {place}", visible(got)))

    for (lui, low), want in (((0x1BE24, 0x1BE28), eboot.RECORDS), ((0x1BE64, 0x1BE68), ebootw.TABLE)):
        if target(new, ("hi", lui, low)) != want:
            out.append((f"eboot code {lui:#x}", "the ability lookup reads another table"))
    for k in range((eboot.ABILITIES[1] - ebootw.TABLE) // 4):  # the whole ability texts, then cleared pointers
        at = ebootw.TABLE + 4 * k
        check(f"ref {at:#x}", new.word(at), abilities[k] if k < len(abilities) else b"")
    for old_target, found in refs.items():
        for ref in found:
            site = ref[-1]
            if site in code or ref[0] == "32" and (eboot.ABILITIES[0] <= site < eboot.KEYWORDS[0]
                                                   or ebootw.TABLE <= site < eboot.ABILITIES[1]):
                continue  # the first pieces' pointers are dead: the patched lookup returns TABLE's
            address = target(new, ref) + old_target - target(old, ref)  # the loader adds the segment's base
            if old_target in strings:
                raw = strings[old_target]
                keyword = eboot.KEYWORDS[0] <= site < eboot.KEYWORDS[1]
                stays = keyword or old_target in eboot.NAME_SEARCHES
                check(f"ref {site:#x}", address, raw if stays or (text := find(raw)) is None else text)
            elif address != old_target:  # not a Japanese string: it must not move
                out.append((f"eboot ref {site:#x}", f"moved from {old_target:#x} to {address:#x}"))
            elif eboot.TEXT[0] <= old_target < eboot.TEXT[1]:
                check(f"ref {site:#x}", address, old.cstr(old_target))
    return out


def program_hits(built, orig, texts):
    """[(place, string)] of a built program; `built` and `orig` are plain ELFs, `texts` {Japanese: English}."""
    old, new = eboot.Elf(orig), eboot.Elf(built)
    refs = old.refs()

    def at(vaddr):
        return string_at(new, vaddr)

    meant = {old.word(a) for a in range(*eboot.KEYWORDS, 4)}
    meant |= {*eboot.NAME_SEARCHES, *eboot.DEBUG, eboot.TRIGGER_NONE}
    meant |= {a for a in refs if a in eboot.TRIGGER_MARKS}
    allowed = {a for a in meant if a in refs and at(a) == old.cstr(a)}
    for record, fields in eboot.cards(old, refs):
        name = new.word(record + 4 * eboot.CARD_FIELDS.index("name"))
        hidden = name + len(at(name)) + 1
        if at(hidden) == old.cstr(fields[eboot.CARD_FIELDS.index("name")]):
            allowed.add(hidden)

    found = {}
    bss = old.segments[1]
    blob = (bss[2] + bss[5] + 15) // 16 * 16  # where ebootw.py puts the strings that need new room
    _, off, base, _, filesz, *_ = new.segments[1]
    areas = [(eboot.TEXT[0], new.data[new.offset(eboot.TEXT[0]):new.offset(eboot.TEXT[1])])]
    if base + filesz > blob:
        areas.append((blob, new.data[off + blob - base:off + filesz]))
    words = {ref[1] for found_at in new.refs().values() for ref in found_at if ref[0] == "32"}  # pointers, not text
    for start, area in areas:
        area = bytearray(area)
        for word in words:
            if start <= word < start + len(area):
                area[word - start:word - start + 4] = bytes(len(area[word - start:word - start + 4]))
        for raw in bytes(area).split(b"\0"):
            if japanese(raw) and start not in allowed:
                found[start] = raw
            start += len(raw) + 1
    for target in new.refs():
        if not eboot.TEXT[0] <= target < eboot.TEXT[1] and target < old.size and is_text(raw := at(target)):
            found[target] = raw
    return [(f"eboot {a:#x}", visible(raw)) for a, raw in sorted(found.items())] + ref_hits(new, old, refs, texts)


def program(image):
    """The plain ELF of the program an image's directory selects."""
    import pyeboot
    with tempfile.TemporaryDirectory() as tmp:
        encrypted, plain = Path(tmp) / "EBOOT.BIN", Path(tmp) / "EBOOT.ELF"
        encrypted.write_bytes(verify.read(image, verify.listing(image), verify.EBOOT))
        pyeboot.decrypt(str(encrypted), str(plain))
        return plain.read_bytes()


def explained():
    """{(place, string): why}"""
    rows = (line.split("\t") for line in OK.read_text(encoding="utf-8").splitlines() if line and line[0] != "#")
    return {(place, text): why for place, text, why in rows}


def main(argv):
    editions = argv or list(EDITIONS)
    names = dict(line.split("\t") for line in (ROOT / "work/names.tsv").read_text(encoding="utf-8").splitlines())
    names = {int(h, 16): n for h, n in names.items()}
    ok, used, bad = explained(), set(), []
    texts = insert.english(extract.existing())
    for edition in editions:
        image = EDITIONS[edition]["out"]
        files = verify.listing(image)
        data = verify.read(image, files, verify.ARCHIVE)
        entries = {h: data[o:o + n] for h, o, n, _ in brp.index(verify.read(image, files, verify.INDEX))}
        hits = archive_hits(entries, names) + program_hits(program(image), eboot.load(edition), texts)
        used |= set(hits)
        bad += [f"{edition}: {place}: {text!r}" for place, text in dict.fromkeys(hits) if (place, text) not in ok]
    bad += [f"{OK.name}: {place}: {text!r} is not in any image" for place, text in ok if (place, text) not in used]
    print(*bad, sep="\n", end="\n" * bool(bad))
    print(f"{len(editions)} images, {len(used)} places meant to stay Japanese, {len(bad)} unexplained")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

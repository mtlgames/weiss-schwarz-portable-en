"""script/*.json -> the changed game files, for build.py.

The script holds one entry per Japanese string, so every table here is {Japanese: text}: whatever string of the game
decodes to that Japanese takes the text, wherever it is. No English = the Japanese stays. script/scene_lines.json is the
exception: its lines hold in one event scene only ("ああ。" is "Yeah." or Minami's "Indeed.").

marker(): the marker build. Every string becomes a short tag and filler; work/marker.tsv says which string a tag is.
Command line: python -X utf8 tools/insert.py marker     writes work/marker.tsv only"""
import re
import struct
import sys

import bin_format
import brp
import eboot
import ebootw
import extract
import fit
import gamefont
import luac
import luatext
import textcodec
from editions import ROOT

# Stay Japanese in every build: compared with the EBOOT's own copy; never shown; looked for in the cards' hidden Japanese
# names (ebootw.NAME_CODE), and the entry's English is only how the ability texts write it
JAPANESE = ("keyword", "unused", "key")
LAYOUT = re.compile(r"(\\n|\{br\}|\{page\})")
# English characters a marker line gets per Japanese character: about what a translation needs
FACTOR = 2.2
# A record of a listing with two values: the file name (string number) and the file's unpacked length
LISTED = re.compile(rb"\xcc{4}.{4}\x02\0\0\0\x01\0\0\0.{4}.{4}", re.S)
# The tournament opponents' names, on the screens before and after a match: {table: pool}, then (first family name, first
# given name, how many)
RIVALS = {0x40102674: 77, 0x2381FEE1: 25}, ((33, 63, 10), (53, 83, 10), (93, 94, 1))
AI = "愛".encode("cp932"), b"Ai"  # one of the given names, and the trait "Love" everywhere else


def english(script):
    """{Japanese: English} of everything translated."""
    table = fit.budgets()
    return {e["jp"]: fit.wrapped(e, table) for es in script.values() for e in es
            if e.get("en") and e["box"] not in JAPANESE}


def tag(n):
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while n or not out:
        n, r = divmod(n, 36)
        out = digits[r] + out
    return out


def fill(n):
    return (fit.FILLER * (n // len(fit.FILLER) + 1))[:n].strip()


def marker_text(entry, name):
    """The entry's tag and filler, with the same lines, pages, icons and placeholders as the Japanese."""
    out, named = [], False
    for part in LAYOUT.split(entry["jp"]):
        if LAYOUT.fullmatch(part):
            out.append(part)
            continue
        codes = "".join(textcodec.TOKEN.findall(part))
        plain = textcodec.plain(part)
        words = plain.strip(" 　")
        if not words:
            out.append(part)
            continue
        lead = plain[:len(plain) - len(plain.lstrip(" 　"))]
        text = fill(max(3, round(len(words) * FACTOR)))
        if not named:
            text, named = f"{name} {text}", True
        out.append(lead + codes + text)
    return "".join(out)


def marker(script):
    """{Japanese: marker}, and writes work/marker.tsv: tag, id, box, Japanese."""
    out, rows, table = {}, [], fit.budgets()
    for n, e in enumerate(e for name in sorted(script) for e in script[name]):
        if e["box"] in JAPANESE:
            continue
        out[e["jp"]] = fit.ruler(e, tag(n), table) or marker_text(e, tag(n))
        rows.append(f"{tag(n)}\t{e['id']}\t{e['box']}\t{e['jp']}\n")
    (ROOT / "work/marker.tsv").write_text("".join(rows), encoding="utf-8", newline="\n")
    return out


def drawable(text):
    """The text with the two ASCII characters the game can't draw as their full-width codes (gamefont.WIDE)."""
    return "\\n".join(part.translate(str.maketrans(gamefont.WIDE)) for part in text.split("\\n"))


class Lookup:
    """{Japanese: text} asked with the game's bytes."""

    def __init__(self, texts):
        self.texts = texts
        self.cache = {}

    def __call__(self, raw):
        """The new bytes for a string of the game, or None to leave it."""
        if raw not in self.cache:
            text = self.texts.get(textcodec.decode(raw))
            new = None if text is None else textcodec.encode(drawable(text))
            self.cache[raw] = None if new == raw else new
        return self.cache[raw]


def rival_name(h, p, i, strings):
    """The string whose English goes into string i of a table's pool p: the string itself, but for the opponents of the
    tournaments. The scripts put their names together as first half, space, second half, each picked at random out of ten;
    trading the halves of real names gives the Western order. The titles ("Mysterious Hayate") keep theirs."""
    if RIVALS[0].get(h) == p:
        for family, given, count in RIVALS[1]:
            for a, b in ((family, given), (given, family)):
                if a <= i < a + count:
                    return strings[b + i - a]
    return strings[i]


def tables(files, find):
    """{hash: new BIN table}, and their parent listings with the new lengths."""
    out = {}
    for h, (data, kind) in files.items():
        if kind in ("bin", "gz.BIN"):
            edits = {}
            for p, (_, _, strings) in enumerate(bin_format.pools(data)):
                for i, s in enumerate(strings):
                    if luatext.japanese(s):
                        source = rival_name(h, p, i, strings)
                        new = find(source)
                        if source is not s and source == AI[0] and new is not None:
                            new = AI[1]
                        if new is not None:
                            edits[p, i] = new
            if edits:
                out[h] = bin_format.build(data, edits)
    return out


def listings(files, names, changed):
    """{hash: listing} for changed tables whose length is listed: X/Y/Z.BXI is listed in X/Y.BXI with its unpacked
    length, and the game reads that many bytes (a longer file hangs the loader without this)."""
    out = {}
    for h, new in changed.items():
        old, name = files[h][0], names[h]
        parent = brp.name_hash(name.rsplit("/", 1)[0] + ".BXI")
        if parent in out or parent in changed:
            raise ValueError(f"{name}: its listing is changed twice")
        data = files[parent][0]
        records = list(LISTED.finditer(data))
        if data.count(name.encode("ascii") + b"\0") != 1 or not records:
            raise ValueError(f"{name} is not listed as expected")
        at = records[-1].end() - 4  # the last record is the table
        listed = struct.unpack_from("<I", data, at)[0]
        if listed == 0:  # no length given: the game reads the whole file
            continue
        if listed != len(old):
            raise ValueError(f"{name} is listed with {listed} bytes, it has {len(old)}")
        out[parent] = data[:at] + struct.pack("<I", len(new)) + data[at + 4:]
    return out


def rename_speaker(f, text, name):
    """Gives the message window showing `text` the speaker `name`, which the function already uses elsewhere; -> how
    many windows. A window is a table: messagename is set in the instruction before messagetext. The plate keeps its
    colour, which comes from the window opened before (ASQ_OPENP: the hero's, blue; ASQ_OPENC: the others', pink)."""
    const = {value: i for i, (t, value) in enumerate(f["const"]) if t == 4}
    keys = [const.get(k) for k in (b"messagename", b"messagetext")]
    if text not in const or None in keys or const.get(name, 256) > 255:
        return 0
    code, done = [w for w, in struct.iter_unpack("<I", f["code"])], 0
    for at in range(1, len(code)):
        # SETTABLE A B C: opcode 9 in bits 0-5, A 6-13, C 14-22, B 23-31; B and C count constants from 256
        if all(w & 63 == 9 and w >> 23 == 256 + k for w, k in zip(code[at - 1:at + 1], keys)) \
                and code[at] >> 14 & 511 == 256 + const[text]:
            code[at - 1] = code[at - 1] & ~(511 << 14) | (256 + const[name]) << 14
            done += 1
    f["code"] = struct.pack(f"<{len(code)}I", *code)
    return done


def scripts(files, find, names, lines=()):
    """{hash: new Lua chunk}; `lines` are extract.scene_lines()."""
    out, by_scene, used, renamed = {}, {}, set(), set()
    table = fit.budgets() if lines else {}
    for e in lines:
        by_scene.setdefault(e["scene"], []).append(e)
    for h, (data, kind) in files.items():
        if kind != "luac":
            continue
        chunk, changed, own = luac.parse(data), False, by_scene.get(extract.scene(names.get(h, "")), [])
        here = Lookup({e["jp"]: fit.wrapped(e, table) for e in own})
        for f in luac.functions(chunk):
            for e in own:
                if "name" in e and rename_speaker(f, textcodec.encode(e["jp"]), textcodec.encode(e["name"])):
                    renamed.add(e["id"])
            searched = luatext.name_searches(f)
            for i, (t, value) in enumerate(f["const"]):
                if t != 4 or i in searched or not luatext.japanese(value):
                    continue
                if own and (jp := textcodec.decode(value)) in here.texts:
                    used.update(e["id"] for e in own if e["jp"] == jp)
                    new = here(value)
                else:
                    new = find(value)
                if new is not None:
                    f["const"][i] = (t, new)
                    changed = True
        if changed:
            out[h] = luac.dump(chunk)
    lost = [e["id"] for e in lines if e["id"] not in used or "name" in e and e["id"] not in renamed]
    if lost:
        raise ValueError(f"script/scene_lines.json: not in that scene: {lost}")
    return out


def fonts(files):
    return {h: gamefont.english(files[h][0]) for h in map(brp.name_hash, gamefont.FONTS)}


def archive(texts, lines=()):
    """{name hash: new plain content} for the archive entries; `lines` are the lines one scene words differently."""
    files, names = extract.load()
    find = Lookup(texts)
    changed = tables(files, find)
    return {**changed, **listings(files, names, changed), **scripts(files, find, names, lines),
            **fonts(files)}


def executable(edition, texts):
    """The Writer holding an edition's plain EBOOT with the text and the code patches."""
    find = Lookup(texts)
    w = ebootw.Writer(eboot.load(edition))
    pieces = eboot.pieces_of_abilities(w.refs)
    keywords = {w.elf.word(at) for at in range(*eboot.KEYWORDS, 4)}
    edits = {}
    for at, raw in eboot.strings(w.elf, w.refs).items():
        if at not in pieces and at not in eboot.NAME_SEARCHES and (new := find(raw)) is not None:
            edits[at] = new
    for _, fields in eboot.cards(w.elf, w.refs):
        name = fields[eboot.CARD_FIELDS.index("name")]
        raw = w.elf.cstr(name)
        edits[name] = (find(raw) or raw) + b"\0" + raw
    # the joined pieces' slots are free once abilities are whole strings; one that other code reads too stays
    drop = {at for at in pieces - keywords if all(r[0] == "32" and eboot.ABILITIES[0] <= r[1] < eboot.ABILITIES[1]
                                                  for r in w.refs[at])}
    records = eboot.abilities(w.elf, w.refs)
    w.replace(edits, drop)
    w.abilities([raw if (new := find(raw)) is None else new for raw, _ in records])
    w.word_wrap()
    w.name_slot()
    w.owner_name()
    w.keyboard()
    w.hidden_names()
    w.install_data(brp.FINAL_SIZE)
    return w


if __name__ == "__main__":
    if sys.argv[1:] != ["marker"]:
        sys.exit(__doc__)
    print(len(marker(extract.existing())), "markers -> work/marker.tsv")

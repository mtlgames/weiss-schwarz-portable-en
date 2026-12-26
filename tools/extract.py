"""Dump every Japanese string into script/ (docs/re/text.md): python -X utf8 tools/extract.py

One entry per unique Japanese string: {id, jp, en, box, speaker?, card?, status?}. The build looks the English up by
the Japanese, so a line repeated in another route, a card trait the Lua scripts search for and the tutorial's copy
of a card's text all take the one translation. The id names the first place the string is found, in this order:
speaker names, the EBOOT (cards, abilities, the rest), the BIN tables, the Lua menus, the events in number order.

Rerunning keeps the English already written (matched by the Japanese) and refuses to drop any."""
import json
import re
import sys

import bin_format
import brp
import eboot
import luatext
import textcodec
from editions import ROOT

SCRIPT = ROOT / "script"
SCENE_LINES = SCRIPT / "scene_lines.json"
KEEP = ("en", "status", "note", "max", "dup")  # fields a rerun carries over

# punctuation the English build draws as ASCII with no translator involved
PUNCTUATION = {"‥": "...", "…": "...", "・": ".", "、": ",", "。": ".", "～": "~", "〜": "~", "　": " ",
               "―": "-", "—": "-", "ー": "-", "−": "-", "「": '"', "」": '"', "『": '"', "』": '"', "“": '"', "”": '"',
               "‘": "'", "’": "'"}
PUNCTUATION.update({chr(c): chr(c - 0xFEE0) for c in range(0xFF01, 0xFF5F)})
SYMBOLS = "♪♥♡★☆●○◎◇◆□■△▲▽▼※→←↑↓×÷±∞①②③④⑤⑥⑦⑧⑨⑩Ⅰ Ⅱ Ⅲ"
LETTERS = re.compile("[ぁ-ゖァ-ヺ㐀-䶿一-鿿々〆\uf900-\ufaff]")  # kana and kanji, no private-use glyphs


def load():
    """The unpacked archive entries, {hash: (content, kind)}, and the path of each named one."""
    files = {h: brp.unpacked(data) for h, data in brp.entries()}
    table = ROOT / "work/names.tsv"
    if not table.is_file():
        unpacked = ROOT / "work/unpacked"
        unpacked.mkdir(parents=True, exist_ok=True)
        for h, (data, kind) in files.items():
            (unpacked / f"{h:08x}.{kind}").write_bytes(data)
        (ROOT / "work/eboot").mkdir(parents=True, exist_ok=True)
        (ROOT / "work/eboot/Weiss.elf").write_bytes(eboot.load())
        brp.main(["names"])
    rows = [line.split("\t") for line in table.read_text(encoding="utf-8").splitlines()]
    return files, {int(h, 16): name for h, name in rows}


def _event(name):
    m = re.fullmatch(r"LUA/EVENT/EVENT(\d+)\.LUA", name)
    return m and int(m[1])


def scene(name):
    """The scene (ev0339) an event script plays, "" for other files."""
    number = _event(name)
    return "" if number is None else f"ev{number:04d}"


def lua_sources(files, names):
    """Yield (script file, string dict, speaker bytes) for every Japanese constant: menus first, then events."""
    def order(h):
        name = names.get(h, "~")
        number = _event(name)
        return (1, number, name) if number is not None else (0, 0, name)

    for h in sorted((h for h, (_, kind) in files.items() if kind == "luac"), key=lambda h: (order(h), h)):
        name = names.get(h, f"{h:08x}")
        number = _event(name)
        if number is not None:
            out, stem = f"events/ev{number:04d}", f"ev{number:04d}"
        else:
            stem = re.sub(r"^lua/|\.lua$", "", name.lower()).replace("/", "_")
            parts = name.lower().split("/")
            out = "lua/" + (parts[1] if len(parts) > 2 else "menus")
        for path, i, data, uses, speaker in luatext.constants(files[h][0]):
            ident = stem + "".join(f".{n}" for n in path) + f"-{i}"
            yield out, {"id": ident, "data": data, "box": luatext.box(uses)}, speaker


def bin_sources(files, names):
    tables = [h for h, (_, kind) in files.items() if kind in ("bin", "gz.BIN")]
    for h in sorted(tables, key=lambda h: (names.get(h, "~"), h)):
        out = "bin/" + (names[h].split("/")[0].lower() if h in names else "other")
        for p, (_, _, strings) in enumerate(bin_format.pools(files[h][0])):
            head = strings[:2]
            box = head[1] if head and head[0] == b"DATABASEINFO" else head[0] if head else b"?"
            if head == [b"CARDLAYERINFO", b"CHECKTEXTSTRING"]:  # card names for a layout test no code or script names
                box = b"unused"
            for i, data in enumerate(strings):
                if luatext.japanese(data):
                    yield out, {"id": f"b:{h:08x}.{p}.{i}", "data": data, "box": box.decode("cp932").lower()}


def eboot_sources(data):
    elf = eboot.Elf(data)
    refs = elf.refs()
    strings = eboot.strings(elf, refs)
    boxes = {"name": "card-name", "trait": "card-trait", "flavor": "card-flavor"}
    for _, fields in eboot.cards(elf, refs):
        code = elf.cstr(fields[1]).decode("cp932")
        for field, at in zip(eboot.CARD_FIELDS, fields):
            if field in boxes and at in strings:
                yield "eboot/cards", {"id": f"e:{at:x}", "data": strings[at], "box": boxes[field], "card": code}

    def pointed(start, end):
        return {t for t, found in refs.items() for r in found if r[0] == "32" and start <= r[1] < end}

    pieces, choices = eboot.pieces_of_abilities(refs), pointed(*eboot.CHOICES)
    owner = eboot.ability_cards(elf, refs)
    for n, (s, _) in enumerate(eboot.abilities(elf, refs)):  # whole abilities: the build stops the game joining pieces
        yield "eboot/abilities", {"id": f"a:{n + 1}", "data": s, "box": "ability", **({"card": owner[n]} if n in owner else {})}
    for at, s in strings.items():
        if at in pieces:
            continue
        if eboot.PLACEHOLDER_VALUES[0] <= at < eboot.PLACEHOLDER_VALUES[1]:
            yield "names", {"id": f"e:{at:x}", "data": s, "box": "name"}
        else:
            box = ("choice" if at in choices else "key" if at in eboot.NAME_SEARCHES else "unused" if at in eboot.DEBUG
                   else "keyword" if at in eboot.TRIGGER_MARKS else "ui" if at == eboot.TRIGGER_NONE else "system")
            yield "eboot/system", {"id": f"e:{at:x}", "data": s, "box": box}


def sources(files=None, names=None, elf=None):
    """Every occurrence of a Japanese string: (script file, {id, data, box, speaker?, card?}), in priority order."""
    if files is None:
        files, names = load()
    lua = list(lua_sources(files, names))
    speakers = {}
    for _, s, speaker in lua:
        if speaker:
            s["speaker"] = speaker
            speakers.setdefault(speaker, s["id"])
    for _, s, _ in lua:
        if s["box"] == "name":
            speakers.setdefault(s["data"], s["id"])
    for data, ident in speakers.items():
        yield "names", {"id": "n:" + ident, "data": data, "box": "name"}
    data = elf or eboot.load()
    keywords = eboot.keywords(eboot.Elf(data))
    for _, s, _ in lua:
        if s["box"] == "key" and s["data"] in keywords:
            s["box"] = "keyword"  # compared with the EBOOT's own copy, never drawn: both stay Japanese
    cards_first = list(eboot_sources(data))
    for out in ("eboot/cards", "eboot/abilities", "names", "eboot/system"):
        yield from (x for x in cards_first if x[0] == out)
    yield from bin_sources(files, names)
    for out, s, _ in lua:
        yield out, s


def has_text(jp):
    """False for a string of control codes and blanks only: nothing to translate."""
    return bool(textcodec.plain(jp).strip(" 　"))


def auto_english(jp):
    """ASCII for a line with no kana or kanji ("‥‥！" -> "...!"), else ""."""
    text = textcodec.plain(jp)
    if LETTERS.search(text):
        return ""
    out = []
    for part in re.split(r"(\{[^{}]*\}|\\n)", jp):
        if part.startswith(("{", "\\")):
            out.append(part)
            continue
        part = re.sub("[‥…]+|・{2,}", "...", part)
        part = "".join(PUNCTUATION.get(c, c) for c in part)
        part = re.sub(r"\.\.\.\.(?!\.)", "...", part)  # "……。" is one ellipsis in English
        out.append(re.sub(r'(?<=[A-Za-z0-9])"(?=[A-Za-z])', ' "', part))
    en = "".join(out)
    drawable = all(" " <= c <= "~" or c in SYMBOLS for c in textcodec.plain(en))
    return en if drawable and en != jp else ""


def same(box, jp):
    """Strings of the game with the same value share one entry."""
    return box == "key", jp


def entries(found=None):
    """-> {script file: [entry]}."""
    seen, whole, out = set(), set(), {}
    for name, s in found or sources():
        jp = textcodec.decode(s["data"])
        if s["box"] == "card-name":
            whole.add(jp)
        # a piece of a name has an entry of its own beside the same Japanese elsewhere: 愛 is the trait Love and the name Ai
        if same(s["box"], jp) in seen or not has_text(jp) or s["box"] == "key" and jp in whole:
            continue
        seen.add(same(s["box"], jp))
        entry = {"id": s["id"], "jp": jp, "en": "", "box": s["box"]}
        if s.get("speaker"):
            speaker = textcodec.decode(s["speaker"])
            if has_text(speaker):
                entry["speaker"] = speaker
        if "card" in s:
            entry["card"] = s["card"]
        if s["box"] not in ("key", "credits", "unused") and (en := auto_english(jp)):
            entry.update(en=en, status="auto")
        out.setdefault(name, []).append(entry)
    return out


def existing():
    """-> {script file: [entry]} as committed, without the scene lines."""
    return {p.relative_to(SCRIPT).with_suffix("").as_posix(): json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(SCRIPT.rglob("*.json")) if p != SCENE_LINES}


def scene_lines():
    """-> [entry with `scene`, and `name` where the scene names the wrong speaker]: the English a line of an event takes
    in that scene only, instead of the one every scene with the same Japanese shares. Written by hand."""
    return json.loads(SCENE_LINES.read_text(encoding="utf-8"))


def merged(fresh, old):
    """`fresh` with the English of `old`; -> (entries, translated Japanese that no source has any more)."""
    done = {same(e["box"], e["jp"]): e for es in old.values() for e in es if e.get("en") and e.get("status") != "auto"}
    for es in fresh.values():
        for e in es:
            if prior := done.pop(same(e["box"], e["jp"]), None):
                e.update({k: prior[k] for k in KEEP if k in prior})
                if "status" not in prior:
                    e.pop("status", None)
    return fresh, sorted(jp for _, jp in done)


def main(argv):
    old = existing()
    fresh, lost = merged(entries(), old)
    if lost and "--force" not in argv:
        sys.exit(f"{len(lost)} translated strings are no longer extracted (--force drops them): {lost[:5]}")
    for name, es in fresh.items():
        path = SCRIPT / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(es, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name in set(old) - set(fresh):
        (SCRIPT / f"{name}.json").unlink()
    total = [e for es in fresh.values() for e in es]
    boxes = {}
    for e in total:
        boxes[e["box"]] = boxes.get(e["box"], 0) + 1
    print(f"{len(fresh)} files, {len(total)} strings, {sum(len(textcodec.plain(e['jp'])) for e in total)} characters, "
          f"{sum(e.get('status') == 'auto' for e in total)} automatic")
    print(dict(sorted(boxes.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main(sys.argv[1:])

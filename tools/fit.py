"""The width gate: which box every script string is drawn in, and whether its English fits (docs/re/text.md, Boxes).

    python -X utf8 tools/fit.py             the phase 5 check: every group has a measured box with a shot, no English
                                            overflows; exit 1 on any fault
    python -X utf8 tools/fit.py groups      each group: strings, budget, the Japanese's own widest line and most rows
    python -X utf8 tools/fit.py show GROUP ...  the groups' strings

docs/boxes.tsv holds the budgets: group, wrap (px: this lint owns the width), pixels a row, shot, "N rows; note".
A row breaks at spaces by itself (tools/ebootw.py word_wrap); {br} and \\n break it too, {page} starts a new page."""
import collections
import functools
import re
import string
import subprocess
import sys

import bin_format
import extract
import fontboxes
import gamefont
import textcodec
from editions import ROOT
from skill import SCRIPTS

BOXES = ROOT / "docs/boxes.tsv"
FONT, SYSTEM_FONT = "FONT/FONTSTORY2/FONTSTORY2.PGF", None
UNBOXED = ("key", "keyword", "unused")  # compared or never shown
PARTNERS = ("涼花", "翠子", "天珀", "美波", "柴", "瀬利奈", "江賀", "アリア", "菜々", "呉尾", "英", "襟沢", "史緒")

# Groups whose text the game hands over from a table or the EBOOT, by the script's own box name
BY_BOX = {"message": "dialogue", "choice": "choice", "name": "name-plate", "card-name": "card-name",
          "card-trait": "card-trait", "ability": "card-ability", "deckinfo": "deck-name", "credits": "credits",
          "system": "system-dialog"}
# FONTINFO box name -> group, first match wins; a name with no rule here must hold numbers only
BY_NAME = [(re.compile(f"(?:{pattern})$"), group) for pattern, group in (
    ("MAINMESS", "dialogue"),
    ("CHOICEMESS.*", "choice"),
    ("CHARANAME|MESSAGETALKNAME", "name-plate"),
    ("ONEGAI_NAMETEXT", "partner-name"),
    ("HELPTEXT.*|HELPINFOTEXT|FBATTLE_HELPTEXT|NET_HELPWINDOWTEXT", "help-bar"),
    ("CAPTIONTEXT", "caption"),
    ("SUBTEXT|NET_ADHOC_SUBTEXT", "gallery-caption"),
    ("FBATTLE_SUBTEXT|NET_RULE_SUBTEXT", "rule-note"),
    ("FBATTLE_CPURULE_TEXT|NET_RULETEXT|FBATTLE_CPURULE.*", "rule-line"),
    ("FBATTLE_LIMITTITLETEXT|NET_LIMITTITLETEXT", "title-limit"),
    ("[GTC]_FORMTEXT.*|T_FORMCANCELTEXT|T_ONECANCELTEXT", "match-format"),
    ("DECISIONTEXT|(FBATTLE|NET)_DECISIONTEXT01", "confirm"),
    ("(FBATTLE|NET)_DECISIONTEXT0[23]", "yes-no"),
    ("CHOICETEXT.*", "confirm-choice"),
    ("SUBWINDOWTEXT", "result-line"),
    ("PRIZE_TEXT.*", "prize-line"),
    ("INFOMATIONTEXT", "deck-message"),
    ("INFOTEXT", "item-text"),
    ("LISTNAME.*", "item-name"),
    ("LISTTEXT", "list-question"),
    ("LISTCHOICE.*", "list-choice"),
    ("LIST2CHOICE.*", "list-choice-wide"),
    ("SEARCHTEXT.*", "search-label"),
    ("COFFINBOXTEXT.*", "coffin-box"),
    ("TRADEEXTEXT.*", "trade-line"),
    ("INPUTWISH.*", "wish-line"),
    ("(INPUT|UPDATE)DAY.*", "wish-day"),
    ("(EDIT|SELECT)DECKRULE.*", "deck-rule"),
    ("BOXNAME", "box-name"),
    ("(EDIT|SELECT)?DECKNAME|FBATTLE_.*DECK.*|NET_SONDECKTEXT|1P_DECKNAME", "deck-name"),
    ("MOVIETEXT.*", "movie-name"),
    ("CARD_CHARATEXT", "profile-text"),
    ("CARD_(BIRTH|BLOOD|CLASS)TEXT", "profile-data"),
    ("CHARALIATTEXT.*|2P_BESTOFPARTNER_.*", "character-name"),
    ("PAUSEPHASE|PAUSETURNSIDE|PAUSE(PLAYER|RIVAL)DECK", "pause-label"),
    ("PAUSETURNNUM", "pause-turn"),
    ("PAUSETOKUONEGAI(ANSWER)?", "request-line"),
    ("ONEGAITEXT", "battle-request"),
    ("ONEGAI_CONTENTTEXT.*|ONEGAIEXT", "request-line"),
    ("ANSWERTEXT.*", "request-answer"),
    ("MESSAGETALKTEXT", "tutorial"),
    ("MESSAGEQUESTION", "battle-question"),
    ("MESSAGECHOICE.*", "battle-choice"),
    ("MESSAGETEXT", "battle-message"),
    ("CARDABILITYCARDPLACE.*", "card-place"),
    ("CARDABILITYCARDTEXT.*", "ability-list"),
    ("CARDINFOTEXT(CX)?", "card-ability"),
    ("CARDLISTTABBOARD.*", "list-tab"),
    ("(CARDINFO|SUBCARD|EDITSELECTCARD|CARDLISTCARD|CARDABILITYCARD)NAME.*|COMBO_NAMETEXT.*", "card-name"),
    ("(CARDINFO|SUB|EDITSELECTCARD)FEATURE.*", "card-trait"),
    ("CARDINFOFLAVOR(CX)?", "card-flavor"),
    ("NAME\\d?TEXT.*|NAME", "credits"),
    ("MVCCARDTEXT|FINISHCARDTEXT|4P_.*CARDTEXT.*", "result-card"),
)]
# Database columns, (table, field) with "" for any table
BY_FIELD = {("", "NAME"): "item-name", ("", "TEXT"): "item-text", ("", "COMMENT"): "item-text"}
# Message tables whose numbers a script computes: pool name -> group, or a function of (text, message number)
CONFIRM = re.compile("[？]$|(さい|下さい)$")


def _battle(text, number):
    return "battle-question" if CONFIRM.search(text) else "battle-choice"


def _match(text, number):
    for group, first, last in (("caption", 447, 447), ("match-format", 448, 453), ("match-rank", 454, 456),
                               ("match-format", 510, 520), ("rival-title", 521, 550), ("rival-name", 551, 580)):
        if first <= number <= last:
            return group
    raise ValueError(f"message {number}: {text}")


def _gallery(text, number):
    return "character-name" if number > 1000 else "profile-data" if "{page}" in text else "profile-text"


def _coffin(text, number):
    return "coffin-title" if number < 600 else "coffin-box"


def _battle_help(text, number):
    """HELPKEYWINDOW.LUA glues up to five key hints into the 480 px help bar."""
    return "help-key" if text.startswith("{i:") else "help-bar"


BY_POOL = {"BATTLEFIELDCHOICE": _battle, "CARDEFFECT": _battle, "BATTLEFIELDHELP": _battle_help,
           "BATTLERULE": _match, "GALLERYDATA": _gallery, "SPOTCOFFINROOM": _coffin,
           "CARDCOLLECTION": lambda text, number: "help-bar" if number == 37 else "caption",
           "CHARAMAKE": lambda text, number: "keyboard" if number < 141 or number in (173, 174) else "caption",
           "DECKEDIT": lambda text, number: "keyboard" if number > 350 else "box-name" if number == 342 else "deck-name",
           "DECKSELECT": lambda text, number: "deck-prefix" if number == 1091 else "deck-name",
           # LUA/COMPONENTS/DEMOALLOWANCE.LUA speaks 315-317 and 439
           "SPOTMYROOM": lambda text, number: "dialogue" if number in (315, 316, 317, 439) else "caption",
           "SPOTSHOP": lambda text, number: "wish-line" if number > 700 else "list-question", "FREEBATTLE": lambda *_: "rival-label",
           "SAVEDATA": lambda *_: "save-data",
           "DATAINSTALL": lambda text, number: "system-dialog" if number > 1000 else "save-data"}

# Tables whose strings are drawn by a computed number, or by the console's keyboard, besides the boxes calls name
ALSO = {"BATTLEFIELDHELP": range(10000), "CHARAMAKE": (173, 174), "SPOTSHOP": range(705, 716)}


def named_group(box):
    return next((group for pattern, group in BY_NAME if pattern.match(box)), None)


def _fields(files, names):
    """{string: {(table, field)}} for the database tables' text columns."""
    out = collections.defaultdict(set)
    for _, strings, recs in fontboxes.tables(files, names, b"DATABASEINFO"):
        fields = ()
        for r in recs:
            kind = strings[r[0] - 3] if 3 <= r[0] < len(strings) + 3 else b""
            if kind == b"FIELD":
                fields = [strings[v - 3].decode() for v in r[3:]]
            elif kind == b"RECORD":
                for i, (field, v) in enumerate(zip(fields, r[3:])):
                    if r[2] >> i & 1:
                        out[strings[v - 3]].add((strings[1].decode(), field))
    return out


@functools.cache
def _uses():
    """What the scripts and tables say of each string: ({string: boxes}, {string: columns}, {string: message table})."""
    files, names = fontboxes.load()
    texts = fontboxes.messages(files, names)
    boxes, pool = collections.defaultdict(set), collections.defaultdict(set)
    for _, strings, recs in fontboxes.tables(files, names, b"MESSDATAINFO"):
        for r in recs:
            if r[:1] == [5] and len(r) == 5 and r[1] == 2:
                pool[strings[r[4] - 3]].add((strings[1].decode(), r[3]))
    for _, box, text in fontboxes.calls(files, names):
        if box and isinstance(text, bytes):
            boxes[text].add(box)
        elif box and isinstance(text, tuple) and text[0] == "msg":
            for string in texts.get(text[1], ()):
                boxes[string].add(box)
    return boxes, _fields(files, names), pool


def groups(entry):
    """The box groups an entry is drawn in, sorted; raises when a string has none."""
    box, jp = entry["box"], entry["jp"]
    if box in UNBOXED:
        return []
    if re.fullmatch(r"tutorial\d+message", box) or entry["id"].startswith("battlefield_tutorial_tutorialwindow"):
        return ["tutorial"]
    if box == "choice" and entry["id"].startswith("e:"):  # what the partner asks for during a fight
        return ["battle-request"]
    if box == "card-flavor":
        return ["card-flavor"]
    if box == "system" and "ＵＭＤ" not in jp and "OFF" not in jp:
        return ["battle-request"] if "パラメータ" in jp else ["save-data"]
    boxes, fields, pool = _uses()
    raw = textcodec.encode(jp)
    found = {group for b in boxes.get(raw, ()) if (group := named_group(b))}
    for table, field in fields.get(raw, ()):
        if table.startswith("TUTORIAL"):
            found.add("tutorial")
        elif table.startswith("DBONEGAISPEC"):
            found.add("request-answer" if table.endswith("ANSWER") else
                      "request-goal" if table.endswith("ACHIEVEMENT") else "request-line")
        elif group := BY_FIELD.get((table, field)) or BY_FIELD.get(("", field)):
            found.add(group)
    if box in BY_BOX:
        found.add(BY_BOX[box])
    if jp in PARTNERS:
        found.add("partner-name")
    if "deck-name" in found and jp.endswith("トライアル"):  # drawn with message 1091 in front of it
        found.add("trial-deck")
    tables = pool.get(raw, ())
    if "result-line" in found and any(name.startswith("GALLERY") for name, _ in tables):
        found = {"gallery-caption"}
    unknown = not found
    for name, number in tables:
        if name in BY_POOL and (unknown or number in ALSO.get(name, ())):
            found.add(BY_POOL[name](jp, number))
    if not found and box == "ui" and entry["id"].startswith("staffroll"):
        found.add("credits")
    if not found:
        raise ValueError(f"{entry['id']}: no box known for {jp!r} ({box})")
    return sorted(found)


# ---- layout

# What the name entry accepts in the English build (ebootw.py KEYBOARD_CODE): at most NAME_LENGTH of these. It asks
# for Latin letters and digits; PPSSPP's keyboard offers the ASCII signs all the same, so they are measured too.
NAME_CHARS, NAME_LENGTH = string.ascii_letters + string.digits + string.punctuation, 6
# What the game puts in a name's place (0x2d510-0x2d7a8): the player's own names, or one of the EBOOT's strings
# (their Japanese here), by the player's choices. {p1} and {p2} stand for the given or the family name.
PLAYER_NAMES = ("{given}", "{family}", "{p1}", "{p2}")
GAME_NAMES = {"{eg}": ("江賀さん", "瀬利奈", "セリなん"), "{kishi}": ("岸", "麻雄")}
SILENT = ("{br}", "{page}", "{hl}", "{/hl}", "{hl2}", "{/hl2}")


def glyphs():
    return gamefont.widths(FONT)


def _pixels(text):
    table = glyphs()
    return sum(table.get(ord(c), 16) for c in text)


@functools.cache
def game_names():
    """{name tag: the English names the game picks from}, for the two that aren't the player's own."""
    english = {e["jp"]: e["en"] or e["jp"] for es in extract.existing().values() for e in es if e["box"] == "name"}
    return {tag: [english[jp] for jp in names] for tag, names in GAME_NAMES.items()}


@functools.cache
def values():
    """{name tag: its widest value in the game's font}."""
    out = dict.fromkeys(PLAYER_NAMES, max(NAME_CHARS, key=_pixels) * NAME_LENGTH)
    for tag, names in game_names().items():
        out[tag] = max(names, key=_pixels)
    return out


def expand(text):
    """Tags as what they draw: icons become their glyph, colour codes nothing, names their widest value."""
    def one(m):
        tag = m[0]
        if tag.startswith(("{i:", "{x:")):
            return bytes.fromhex(tag[3:-1]).decode("cp932")
        if tag in SILENT:
            return ""
        if tag not in values():
            raise ValueError(f"unknown tag {tag} in {text!r}")
        return values()[tag]
    return textcodec.TOKEN.sub(one, text)


def width(text):
    return _pixels(expand(text))


def rows(line, limit):
    """`line` (no breaks in it) as the game wraps it at `limit` pixels: at spaces only."""
    out, row = [], ""
    for word in re.split(r"(?<= )", line):
        if row and width((row + word).rstrip(" ")) > limit:
            out.append(row.rstrip(" "))
            row = word
        else:
            row += word
    return out + [row.rstrip(" ")]


def settled(out, limit):
    """Rows with no lone word at the end: when the last row is one word or under a quarter of the box, words move down
    to it from the row before, up to the first break after a comma or full stop within reach. Never more rows."""
    if len(out) < 2 or (" " in out[-1] and width(out[-1]) >= limit / 4):
        return out
    words, best = re.split(r"(?<= )", out[-2]), None
    for n in range(len(words) - 1, 0, -1):
        above, below = "".join(words[:n]).rstrip(" "), "".join(words[n:]) + " " + out[-1]
        if width(below) > limit * 0.75 or (best and width(above) < limit * 0.4):
            break
        if width(below) >= limit / 4:
            if re.search(r"[.,!?;:)\"]$", above):
                best = above, below
                break
            best = best or (above, below)
    return [*out[:-2], *best] if best else out


# Pages drawn in boxes of their own, a limit for each: birthday, blood type, class
PAGE_LIMITS = {"profile-data": (160, 48, 64)}


def page_limits(here, table, pages):
    """The pixels a row of each page, for a string drawn in the groups `here`."""
    limits = [PAGE_LIMITS.get(group, (table[group][0],)) for group in here]
    return [min(each[min(n, len(each) - 1)] for each in limits) for n in range(pages)]


def layout(text, limits):
    """-> [[row, ...] per page]; limits: page_limits()."""
    return [[r for line in re.split(r"\{br\}|\\n", page) for r in rows(line, limit)]
            for page, limit in zip(text.split("{page}"), limits, strict=True)]


def budgets():
    """{group: (pixels a row, rows)} from docs/boxes.tsv."""
    out = {}
    for line in BOXES.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            group, _, limit, _, note = line.split("\t")
            out[group] = int(limit), int(re.match(r"(\d+) rows?;", note)[1])
    return out


def menu_rows(entry):
    """How many rows a popup with choices has: the cursor counts rows, so English must keep each choice on its own.
    None for any other text."""
    menu = "{br}\u3000" in entry["jp"] and "deck-message" in groups(entry)
    return entry["jp"].count("{br}") + 1 if menu else None


def faults(text, group, table, menu=None):
    """What is wrong with English drawn in a group's box."""
    most = table[group][1]
    limits = page_limits([group], table, text.count("{page}") + 1)
    out = ["a backslash has no glyph"] if "\\" in text.replace("\\n", "") else []
    for n, (page, limit) in enumerate(zip(layout(text, limits), limits), 1):
        if text and menu and len(page) != menu:
            out.append(f"{len(page)} rows, the menu has {menu}")
        elif len(page) > most:
            out.append(f"page {n} takes {len(page)} rows, the box has {most}")
        out += [f"{width(r)} px of {limit}: {r}" for r in page if width(r) > limit]
    if group == "credits":  # the roll starts 16 px left of the screen, and a name broken in two reads as two names
        for row in re.split(r"\{(?:br|page)\}", text):
            if width(row) > table[group][0]:
                out.append(f"{width(row)} px, breaks: {row}")
            if row.strip() and not row.startswith("\u3000\u3000"):
                out.append(f"starts left of the screen: {row}")
    return out


# Labels and short descriptions: these take the narrow alphabet when their text is too long for the normal one
NARROW = {"caption", "card-name", "coffin-title", "confirm-choice", "deck-name", "item-name", "item-text", "match-format",
          "name-plate", "profile-text", "request-goal", "request-line", "rival-name", "rival-title", "rule-line",
          "title-limit", "trade-line", "trial-deck", "wish-line"}


# The fight's card panel shows less of a name than the lists do (the Japanese game cuts its longest names there too):
# a name wider than this is drawn narrow as well.
PANEL = {"card-name": 157}


def drawn(entry, text, table):
    """The text in the letters the build draws it with: narrow only where the normal ones overflow a box."""
    here = groups(entry)
    if not here or not set(here) <= NARROW:
        return text
    slim = gamefont.narrow(text)
    wide = any(width(text) > PANEL[g] for g in here if g in PANEL)
    return slim if (wide or _entry_faults(entry, text, table)) and not _entry_faults(entry, slim, table) else text


def entry_faults(entry, text, table):
    """faults() of `text`, as drawn(), in every box the entry is drawn in: [(group, fault)]."""
    return _entry_faults(entry, drawn(entry, text, table), table)


def _entry_faults(entry, text, table):
    return [(g, f) for g in groups(entry) if g in table for f in faults(text, g, table, menu_rows(entry))]


ENGINE_WRAPS = ("card-ability", "ability-list")  # drawn in boxes of several widths that break at spaces themselves


def _newline(entry):
    """The line break of the place the text comes from: a real newline in scripts and the EBOOT, a code in tables."""
    return "\\n" if entry["box"] in ("message", "system") else "{br}"


def wrapped(entry, table):
    """The entry's English as the build stores it: broken into rows for its narrowest box."""
    here = groups(entry)
    if not here or set(here) & {*ENGINE_WRAPS, "deck-prefix"} or not all(g in table for g in here):  # it ends in a space
        return entry["en"]
    text, newline = drawn(entry, entry["en"], table), _newline(entry)
    limits = page_limits(here, table, text.count("{page}") + 1)
    return "{page}".join(newline.join(r for line in re.split(r"\{br\}|\\n", page) for r in settled(rows(line, limit), limit))
                         for page, limit in zip(text.split("{page}"), limits, strict=True))


def filled(start, limit):
    """`start` and as much filler as fits in `limit` pixels with the closing bar."""
    table, text = glyphs(), ""
    left = limit - width(start + "|")
    for c in FILLER * 3:
        left -= table[ord(c)]
        if left < 0:
            break
        text += c
    return start + text.rstrip(" ") + "|"


def ruler(entry, name, table):
    """The marker build's text for an entry: `name` and filler to the last pixel of every row its box has, each row
    closed by a bar, so a shot shows whether the whole budget is visible. None where that doesn't apply."""
    here = groups(entry)
    if not here or set(here) & {*ENGINE_WRAPS, "credits", "save-data", "system-dialog"}:
        return None
    most = menu_rows(entry) or min(table[g][1] for g in here)
    newline = _newline(entry)
    pages, jp_pages = [], entry["jp"].split("{page}")
    for page, limit in zip(jp_pages, page_limits(here, table, len(jp_pages))):
        codes = "".join(t for t in textcodec.TOKEN.findall(page) if t.startswith("{i:"))
        lines = []
        for n in range(most):
            lines.append(filled(codes + name + " " if not pages and not n else "", limit))
        pages.append(newline.join(lines))
    return "{page}".join(pages)


FILLER = "The quick brown fox jumps over the lazy dog while seven wizards mix big potions. "


def strings(script=None):
    """Yield (entry, group) for every string and box."""
    for e in (e for es in script.values() for e in es) if script else shipped():
        for group in groups(e):
            yield e, group


def shipped():
    """Every entry of the script, the lines one scene words differently too."""
    return [*(e for es in extract.existing().values() for e in es), *extract.scene_lines()]


def export(path):
    """TEXT.tsv for the skill's boxes.py: id, group, jp, en."""
    seen = collections.Counter()
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for e, group in strings():
            seen[e["id"]] += 1
            ident = e["id"] if seen[e["id"]] == 1 else f"{e['id']}#{seen[e['id']]}"
            texts = (textcodec.TOKEN.sub(lambda m: values().get(m[0], " "), e.get(k) or "") for k in ("jp", "en"))
            f.write("\t".join((ident, group, *texts)) + "\n")


def check():
    text = ROOT / "work/boxes_text.tsv"
    export(text)
    gate = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/boxes.py", str(text), str(BOXES), "--root", str(ROOT)],
                          stdin=subprocess.DEVNULL).returncode
    table, bad = budgets(), 0
    for e in (e for e in shipped() if e.get("en")):
        for group, fault in entry_faults(e, e["en"], table):
            bad += 1
            print(f"{e['id']} ({group}): {fault}")
    print(f"{bad} English lines over their box")
    return 1 if gate or bad else 0


def main(argv):
    if not argv:
        sys.exit(check())
    table = budgets() if BOXES.is_file() else {}
    by_group = collections.defaultdict(list)
    for e, group in strings():
        by_group[group].append(e)
    if argv[0] == "show":
        for group in argv[1:]:
            for e in by_group[group]:
                print(group, e["id"], e["jp"])
        return
    for group, es in sorted(by_group.items()):
        lines = [r for e in es for r in re.split(r"\{br\}|\\n|\{page\}", e["jp"])]
        most = max(len(re.split(r"\{br\}|\\n", page)) for e in es for page in e["jp"].split("{page}"))
        wide = max(lines, key=lambda r: 16 * len(expand(r)))
        print(f"{group}\t{len(es)}\tbudget {table.get(group)}\tJapanese {16 * len(expand(wide))} px, {most} rows\t{wide[:40]}")


if __name__ == "__main__":
    main(sys.argv[1:])

"""Text coverage (phase 8): which strings of script/ the game was seen to draw, from the draws logs of the QA runs.

    python -X utf8 tools/textcov.py [LOGDIR ...]          convert the logs, then the skill's textcover.py; its exit code
    python -X utf8 tools/textcov.py missing [GROUP ...]   what was never drawn, by box group (all: counts only)

A draws.log (warp.Game.write_draws) holds every text the renderer was handed. Each text is looked up among the strings as
the build stores them; a text glued from pieces (docs/re/text.md) counts for the pieces in it. work/qa/cover/<run>/log.txt
gets "TEXT <number of the string>" and work/qa/cover/strings.tsv lists the numbers. docs/text_unshown.tsv lists strings
nothing can show, with the reason: among them those of the console's own dialogs (save list, message box, keyboard), which
the game's renderer never gets."""
import collections
import re
import subprocess
import sys
import zlib
from pathlib import Path

import fit
import insert
import textcodec
from editions import ROOT
from skill import SCRIPTS

LOGS = ROOT / "work/qa/draws", ROOT / "work/qa/events", ROOT / "work/qa/lines"
COVER = ROOT / "work/qa/cover"
WAIVED = ROOT / "docs/text_unshown.tsv"
NAME = "\x01"  # the player's name in either spelling
# Groups whose strings can be a part of a drawn text, however short. Of the others (but dialogue, always drawn whole) only
# strings of LONG letters and more count as a part.
GLUED = {"ability-list", "box-name", "card-ability", "deck-prefix", "help-key", "keyboard", "list-tab", "pause-turn", "prize-line",
         "rival-name", "rival-title", "save-data", "system-dialog", "trial-deck", "pause-label", "card-trait"}
WHOLE = {"dialogue", "choice", "name-plate", "card-name", "card-flavor"}
LONG = 8


def number(ident):
    return zlib.crc32(ident.encode()) or 1


def normal(text):
    """A drawn text in the form the strings are compared in: no highlight in front, one mark for the player's names, and
    one for a line break, which some scripts turn from the tables' code into a real one."""
    return re.sub("[麩麥]", NAME, text.lstrip("鹽鸛")).replace("\\n", "§")


def stored(entry, table):
    """Every form an entry's English can be drawn in, as warp.shown() writes it."""
    raw = insert.drawable(fit.wrapped(entry, table))
    forms = [re.sub(r"\{(given|family|p1|p2)\}", NAME, raw)]
    for tag, names in fit.game_names().items():
        if tag in raw:
            forms = [form.replace(tag, name) for form in forms for name in names]
    return [normal(show(form)) for form in forms]


def show(tagged):
    """A string with the script's tags as a draws log shows it."""
    return "".join(NAME if part == NAME else textcodec.encode(part).decode("cp932", "backslashreplace").replace("\n", "\\n")
                   for part in re.split(f"({NAME})", tagged) if part)


def wanted():
    """[(entry, groups)] of every string that some box draws."""
    out = []
    for e in fit.shipped():
        if e.get("en") and (groups := fit.groups(e)):
            out.append((e, groups))
    return out


def index(entries):
    """({drawn form: ids}, [(form, id)] of the strings that can be part of a longer text)."""
    table, exact, parts = fit.budgets(), collections.defaultdict(set), []
    for e, groups in entries:
        for whole in stored(e, table):
            exact[whole].add(e["id"])
            exact[whole.split("＃")[-1]].add(e["id"])  # the last page: the first ones can be shared
            for form in whole.split("＃"):  # each page is a text of its own
                if set(groups) & GLUED and form:
                    parts.append((form, e["id"]))
                elif len(form) >= LONG and not set(groups) & WHOLE:
                    parts.append((form, e["id"]))
    return exact, parts


def convert(folders):
    """Write one log.txt per draws.log; -> the ids seen, and the texts that no string explains."""
    entries = wanted()
    exact, parts = index(entries)
    COVER.mkdir(parents=True, exist_ok=True)
    (COVER / "strings.tsv").write_text("".join(f"{e['id']}\t{number(e['id']):X}\n" for e, _ in entries), encoding="utf-8")
    for old in COVER.rglob("log.txt"):
        old.unlink()
    cache, seen, strange = {}, set(), collections.Counter()
    for folder in folders:
        for log in sorted(Path(folder).rglob("draws.log")):
            ids = set()
            for line in log.read_text(encoding="utf-8").splitlines():
                _, _, text = line.partition("\t")
                if line.startswith("SHOT") or not text or text.startswith("@@"):
                    continue
                text = normal(text)
                if text not in cache:
                    cache[text] = exact.get(text) or {i for form, i in parts if form in text}
                    if not cache[text] and re.search("[A-Za-z]{2}|[ぁ-ん一-鿿]", text):
                        strange[text] += 1
                ids |= cache[text]
            seen |= ids
            run = COVER / log.parent.relative_to(ROOT / "work/qa")
            run.mkdir(parents=True, exist_ok=True)
            (run / "log.txt").write_text("".join(f"TEXT {number(i):X}\n" for i in sorted(ids)), encoding="utf-8")
    (COVER / "strange.txt").write_text("".join(f"{n}\t{t}\n" for t, n in strange.most_common()), encoding="utf-8")
    return entries, seen, strange


def main(argv):
    missing = argv[:1] == ["missing"]
    entries, seen, strange = convert(LOGS if missing or not argv else [Path(a).resolve() for a in argv])
    print(f"{len(strange)} drawn texts match no string (work/qa/cover/strange.txt)")
    if missing:
        waived = {line.split("\t")[0] for line in WAIVED.read_text(encoding="utf-8").splitlines()} if WAIVED.exists() else set()
        lost = collections.defaultdict(list)
        total = collections.Counter(g for _, groups in entries for g in groups)
        for e, groups in entries:
            if e["id"] not in seen and e["id"] not in waived:
                for g in groups:
                    lost[g].append(e)
        for g in sorted(lost):
            print(f"{g}: {len(lost[g])} of {total[g]} never drawn")
            if g in argv[1:]:
                for e in lost[g]:
                    print(f"    {e['id']}\t{e['en']}")
        return 1 if lost else 0
    if not WAIVED.exists():
        WAIVED.write_text("# id\twhy nothing can show it (tools/textcov.py)\n", encoding="utf-8")
    return subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/textcover.py", str(COVER), str(COVER / "strings.tsv"),
                           "--waive", str(WAIVED)], stdin=subprocess.DEVNULL).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

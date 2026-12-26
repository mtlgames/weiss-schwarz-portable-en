"""Every Critical and Important finding of the translation reviews and what became of it: docs/findings.tsv.

  findings.py collect           files the findings of work/review/*.md and work/qa/story/reports/*.md (run it after each
                                round, before a new report overwrites the old one); a finding whose suggested English
                                is in the script is settled at once
  findings.py open              the unsettled ones: finding, suggested and present English
  findings.py settle FILE       rows `id<TAB>reason`: the line stays as it is now (reworded, or the finding is ruled out)
  findings.py unchecked         the settled ones no reviewer has confirmed yet
  findings.py confirm FILE      rows `id<TAB>ok|no<TAB>note` from the reviewer; `no` opens the finding again
  findings.py check             exit 1 while one is open, unconfirmed, or its line changed since it was settled

Columns: report, id, level, state (open, applied, settled), text (hash of the English it was settled with), confirmed,
reason, finding, wanted. Minor notes are in docs/polish.md.
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
import batches  # noqa: E402

LEDGER = ROOT / "docs/findings.tsv"
COLUMNS = "report id level state text confirmed reason finding wanted".split()
REPORTS = (ROOT / "work/review", ROOT / "work/qa/story/reports")
ID = r"[a-z]+\d*[:-][\w.]+(?:-\d+)?"
ITEM = re.compile(r"^(?:[-*]|\d+\.) +(.*(?:\n(?![-*#`]|\d+\.).+)*)", re.M)


def items(report, *levels):
    """[(level, [ids], text)] of a report, under headings of any depth (reviewers use ### and ####)."""
    out = []
    for section in re.split(r"^#{2,5} +", report, flags=re.M)[1:]:
        head, _, body = section.partition("\n")
        level = (re.match(r"\W*(\w+)", head) or [0, ""])[1].lower()
        if level in levels:
            for item in ITEM.findall(body.split("\n```")[0]):
                text = " ".join(item.split())
                ids = re.findall(ID, text.split(" - ")[0])
                if ids or not re.match(r"\W*none\b", text, re.I):
                    out.append((level, ids, text))
    return out


def wanted(path):
    """{id: suggested English} of a report."""
    fixes = path.with_name(f"fix_{path.stem}.tsv")
    lines = fixes.read_text(encoding="utf-8").splitlines() if fixes.exists() else []
    return dict(line.split("\t", 1) for line in lines if "\t" in line)


def load():
    if not LEDGER.exists():
        return []
    rows = [line.split("\t") for line in LEDGER.read_text(encoding="utf-8").splitlines()[1:]]
    for n, row in enumerate(rows, 2):
        if len(row) != len(COLUMNS):
            raise SystemExit(f"{LEDGER.name}:{n}: {len(row)} columns, not {len(COLUMNS)}")
    return [dict(zip(COLUMNS, row)) for row in rows]


def save(rows):
    lines = ["\t".join(COLUMNS), *("\t".join(row[c] for c in COLUMNS) for row in rows)]
    LEDGER.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def in_scenes(key, script):
    """[(scene, English)] of the scenes that word the line differently (script/scene_lines.json: ids KEY.SCENE), with
    the speaker third where the scene corrects the name plate."""
    return [(e["scene"], e["en"], *([e["name"]] if e.get("name") else []))
            for i, e in script.items() if "scene" in e and i.rsplit(".", 1)[0] == key]


def stamp(key, script, seen={}):
    """Changes with the line and with its wording and speaker in single scenes."""
    if seen.get("of") is not script:
        special = {i.rsplit(".", 1)[0] for i, e in script.items() if "scene" in e}
        seen.update(of=script, special=special)
    text = [script[key]["en"], *map(str, in_scenes(key, script) if key in seen["special"] else [])]
    return hashlib.md5("\n".join(text).encode()).hexdigest()[:8]


def refresh(rows, script):
    """A line that reads as the reviewer wanted is settled; one that changed after it was settled is open again, also when
    only a scene's wording or speaker did: then the wanted English alone doesn't settle it a second time."""
    for row in rows:
        now = stamp(row["id"], script)
        if row["state"] == "settled" and row["text"] == now:
            continue
        if script[row["id"]]["en"] == row["wanted"] and row["text"] in ("", now):
            row.update(state="applied", text=now, confirmed="", reason="")
        elif row["state"] != "open" and row["text"] != now:
            row.update(state="open", confirmed="")


def collect():
    script, rows = batches.index(), load()
    known = {(r["id"], r["finding"]) for r in rows}
    lost = 0
    for path in sorted(p for folder in REPORTS for p in folder.glob("*.md")):
        fixes = wanted(path)
        for level, ids, text in items(path.read_text(encoding="utf-8"), "critical", "important"):
            for key in ids or ["?"]:
                if key not in script:
                    print(f"{path.name}: no such line: {text[:150]}")
                    lost += 1
                elif (key, text.replace("\t", " ")) not in known:
                    known.add((key, text.replace("\t", " ")))
                    rows.append(dict.fromkeys(COLUMNS, "") | {
                        "report": path.stem, "id": key, "level": level, "state": "open",
                        "finding": text.replace("\t", " "), "wanted": fixes.get(key, "")})
    refresh(rows, script)
    save(rows)
    print(f"{len(rows)} findings, {sum(r['state'] == 'open' for r in rows)} open, {lost} without a line")
    return int(lost > 0)


def show(rows, script):
    for r in rows:
        entry = script[r["id"]]
        print(f"## {r['id']} ({r['report']}, {r['level']})\nJP {entry['jp']}\nEN {entry['en']}")
        print(*(f"EN in {scene} only{f' (name plate corrected to {name[0]})' if name else ''}: {en}\n"
                for scene, en, *name in in_scenes(r["id"], script)), sep="", end="")
        print(f"FINDING {r['finding']}")
        print(f"SUGGESTED {r['wanted']}" + (f"\nWHY IT STAYS {r['reason']}" if r["reason"] else ""))


def update(path, confirm):
    script, rows = batches.index(), load()
    refresh(rows, script)
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        key, *rest = line.split("\t")
        mine = [r for r in rows if r["id"] == key and r["state"] == ("settled" if confirm else "open")]
        if not mine:
            print(f"{key}: nothing to {'confirm' if confirm else 'settle'}")
        for row in mine:
            if not confirm:
                row.update(state="settled", text=stamp(key, script), confirmed="", reason=rest[0])
            elif rest[0] == "ok":
                row["confirmed"] = "yes"
            else:
                row.update(state="open", confirmed="", reason=f"{row['reason']} / reviewer: {rest[-1]}")
    save(rows)
    return check()


def check():
    script, rows = batches.index(), load()
    refresh(rows, script)
    bad = [f"{r['id']}: {'open' if r['state'] == 'open' else 'not confirmed by a reviewer'}: {r['finding'][:140]}"
           for r in rows if r["state"] == "open" or r["state"] == "settled" and r["confirmed"] != "yes"]
    print(*bad[:40], sep="\n", end="\n" * bool(bad))
    count = {s: sum(r["state"] == s for r in rows) for s in ("applied", "settled", "open")}
    print(f"{len(rows)} Critical and Important findings: {count['applied']} applied, {count['settled']} settled otherwise, "
          f"{count['open']} open; {len(bad)} problems")
    return 1 if bad or not rows else 0


def main(argv):
    command = argv[0] if argv else "check"
    if command in ("settle", "confirm"):
        return update(argv[1], command == "confirm")
    if command in ("open", "unchecked"):
        script, rows = batches.index(), load()
        refresh(rows, script)
        state = {"open": "open", "unchecked": "settled"}[command]
        show([r for r in rows if r["state"] == state and r["confirmed"] != "yes"], script)
        return 0
    return {"collect": collect, "check": check}[command]()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

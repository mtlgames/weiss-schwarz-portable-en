"""The Minor review notes of docs/polish.md, worked off in chunks.

  polish.py split N      work/polish/pNN.tsv from the unticked notes, N lines of text a chunk:
                         id, speaker, box, limit, Japanese, current English, notes
  polish.py check pNN    work/polish/pNN.out.tsv: every input id once with its new English or KEEP (a reason may
                         follow), more ids if a note asks for the same change there; the new English passes the lint
  polish.py merge pNN..  puts the English into script/ and ticks the notes
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches  # noqa: E402

POLISH = ROOT / "docs/polish.md"
WORK = ROOT / "work/polish"
NOTE = re.compile(r"- \[ \] (\S+) - (.*)")


def notes():
    """{id: [notes]} of the unticked lines, in the file's order."""
    out = {}
    for line in POLISH.read_text(encoding="utf-8").splitlines():
        if m := NOTE.fullmatch(line):
            out.setdefault(m[1], []).append(m[2])
    return out


def split(size):
    entries, found = batches.index(), notes()
    if unknown := [i for i in found if i not in entries]:
        sys.exit(f"notes on unknown ids: {unknown}")
    WORK.mkdir(parents=True, exist_ok=True)
    ids = list(found)
    for n in range(0, len(ids), size):
        rows = []
        for i in ids[n:n + size]:
            e = entries[i]
            rows.append("\t".join((i, e.get("speaker", ""), e.get("box", ""), batches.limit_label(e), e["jp"], e["en"],
                                   " / ".join(found[i]))))
        (WORK / f"p{n // size + 1:02d}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(ids)} lines with notes in {len(range(0, len(ids), size))} chunks")


def answers(name):
    rows = batches.read_tsv(WORK / f"{name}.out.tsv")
    return {r[0]: r[1] if len(r) > 1 else "" for r in rows}, [r[0] for r in rows]


def check(name):
    entries, terms = batches.index(), batches.glossary()
    asked = [r[0] for r in batches.read_tsv(WORK / f"{name}.tsv")]
    new, ids = answers(name)
    bad = [f"{i}: missing" for i in asked if i not in new]
    bad += sorted({f"{i}: twice" for i in ids if ids.count(i) > 1})
    for i, en in new.items():
        if i not in entries:
            bad.append(f"{i}: no such id")
        elif en != "KEEP":
            bad += [f"{i}: {p}: {en!r}" for p in batches.problems(entries[i], en, terms)]
    print(*bad, sep="\n", end="\n" * bool(bad))
    print(f"{name}: {len(new)} answers, {sum(v != 'KEEP' for v in new.values())} changes, {len(bad)} problems")
    return 1 if bad else 0


def merge(names):
    new, done = {}, set()
    for name in names:
        got = answers(name)[0]
        done |= {r[0] for r in batches.read_tsv(WORK / f"{name}.tsv")} & set(got)
        for i, en in got.items():
            if en != "KEEP":
                if new.get(i, en) != en:
                    print(f"{i}: two chunks differ, {new[i]!r} stays, not {en!r}")
                else:
                    new[i] = en
    batches.merge(new, True)
    lines = POLISH.read_text(encoding="utf-8").splitlines()
    for n, line in enumerate(lines):
        if (m := NOTE.fullmatch(line)) and m[1] in done:
            lines[n] = "- [x]" + line[5:]
    POLISH.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(done)} lines done, {sum(1 for line in lines if NOTE.fullmatch(line))} notes left")


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    if command == "split":
        split(int(args[0]))
    elif command == "check":
        sys.exit(check(args[0]))
    elif command == "merge":
        merge(args)
    else:
        sys.exit(__doc__)

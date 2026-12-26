"""Reviews of translated batches by the project's review agent (docs/decisions.md).

  review.py batches b001-b003 b046-b048 ...   one review per argument, 3 at a time:
      work/review/<name>.txt (pairs), <name>.md (report), fix_<name>.tsv (its Critical and Important fixes)
  review.py story [CHAPTER...]                the story pass, for chapters without a current verdict
  review.py apply NAME...                     writes the fixes that pass batches.py, prints the others
  review.py recheck CHAPTER...                after the fixes and `batches.py chapters`: are its findings solved? writes
                                              work/qa/story/verdicts/<chapter>.tsv (a chapter that was ok at once:
                                              `qa_gate.py verdict`)
  review.py rulings                           the reviewer confirms or rejects the findings settled in another way than
                                              it asked for (tools/findings.py, docs/findings.tsv)
  review.py minors                            files the Minor notes in docs/polish.md

Run `findings.py collect` after each round: the next report of a chapter overwrites the last one.
"""
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import qa_gate  # noqa: E402

ONE_AT_A_TIME = threading.Lock()
AGENT = "codex"
REVIEW, STORY = ROOT / "work/review", ROOT / "work/qa/story"
FIXES = """
## Machine-readable fixes (this project)
Everything you need is in this prompt; run no commands. After the Assessment, end the report with this block, one row for
each Critical and Important issue, with a real tab and the complete new English line. Keep every {tag} of the Japanese,
the glossary's words, {given}/{family} with their honorific, and stay under 135 letters for a dialogue line:
```fixes
id<TAB>English
```
If there are none, leave the block empty. List Minor issues as `- id - note` lines under Minor, all of them.
"""
RULINGS = """# Second opinion on review findings
A Japanese to English fan translation of a PSP card game was reviewed. The findings below were not taken over word for
word: the translator reworded the line, or kept it for the reason given (box sizes are measured: a claim that a text does
not fit its box is true). Decide for each from the Japanese, the present English, the glossary and the reason:
`ok` - the problem is solved, or the reason holds; another wording than the suggested one is fine when it solves it;
`no` - the reading of the Japanese is wrong, or the problem is still there: say what is wrong and give English that solves
it in the same length.
A line that several scenes share has one English (`EN`) and, where that does not suit a scene, its own there (`EN in
ev0291 only`): judge the wording the scenes of the finding really show.
Everything you need is in this prompt; run no commands. Report one row for every finding, with real tabs, in this block:
```verdicts
id<TAB>ok or no<TAB>note
```
"""
RECHECK = """# Re-check of a story review
You reviewed one chapter of a Japanese to English fan translation of a PSP card game. The findings below were then
fixed. For each Critical and Important finding decide from the current lines (`>> id | speaker | JP` / `EN`) whether the
problem is gone; another wording than the suggested one counts when it solves the problem, and a speaker label that is
wrong in the Japanese original stays. Judge only these findings and errors the fixes brought in; no new wishes.
Report: `### Issues` with `#### Critical` and `#### Important` (`- id - what is still wrong`; "None." if nothing), then
`### Assessment` and on the next line `ok` (all solved) or `issue`, with one sentence why.
"""


def names(spec):
    first, _, last = spec.partition("-")
    return [f"b{n:03d}" for n in range(int(first[1:]), int((last or first)[1:]) + 1)]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def ask(prompt, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    run = subprocess.run([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/review_agent.py"), AGENT, "--out", str(out)],
                         input=prompt, encoding="utf-8", capture_output=True, cwd=ROOT)
    if run.returncode or not out.exists():
        return f"FAILED: {(run.stderr or run.stdout).strip()[-300:]}"
    report = out.read_text(encoding="utf-8")
    block = re.search(r"```fixes\n(.*?)```", report, re.S)
    rows = [line for line in (block[1].splitlines() if block else []) if "\t" in line and not line.startswith("id\t")]
    fixes = out.with_name(f"fix_{out.stem}.tsv")
    fixes.write_text("".join(r + "\n" for r in rows), encoding="utf-8", newline="\n")
    verdict = re.search(r"### Assessment\s*\n+(.*)", report)
    return f"{len(rows)} fixes; {verdict[1][:160] if verdict else 'NO ASSESSMENT'}"


def batch_review(spec):
    pairs = REVIEW / f"{spec}.txt"
    REVIEW.mkdir(parents=True, exist_ok=True)
    made = subprocess.run([sys.executable, "-X", "utf8", "tools/batches.py", "pairs", *names(spec), "--out", str(pairs)],
                          capture_output=True, encoding="utf-8", cwd=ROOT)
    if made.returncode:
        return spec, f"no pairs: {made.stderr[-200:]}"
    parts = [read("docs/reviewer-brief.md"), FIXES, "# glossary.md\n" + read("glossary.md"),
             "# docs/style-reference.md\n" + read("docs/style-reference.md"),
             "# Pairs file\n" + pairs.read_text(encoding="utf-8")]
    if any("ability" in row for n in names(spec) for row in read(f"work/tl/{n}.tsv").splitlines()):
        parts.insert(3, "# docs/card-text.md\n" + read("docs/card-text.md"))
    return spec, ask("\n\n".join(parts), REVIEW / f"{spec}.md")


def story_review(name):
    chapter = STORY / "chapters" / f"{name}.txt"
    head = read("docs/synopsis.md").split("\n## Common scenes 1")[0]
    parts = [read("docs/story-reviewer-brief.md"), FIXES, head, "# glossary.md\n" + read("glossary.md"),
             "# docs/style-reference.md\n" + read("docs/style-reference.md"),
             f"# Chapter file {name}\n" + chapter.read_text(encoding="utf-8")]
    return name, ask("\n\n".join(parts), STORY / "reports" / f"{name}.md")


def recheck(name):
    """A second look, at the chapter's Critical and Important findings only; writes its verdict: fixed or issue."""
    report = read(STORY / "reports" / f"{name}.md")
    found = re.search(r"### Issues.*?(?=#### Minor|### Assessment)", report, re.S)[0]
    lines = re.findall(r"^(?:(?:>>|==) .*\n   .*|##.*|\[\d+\] .*)$", read(STORY / "chapters" / f"{name}.txt"), re.M)
    # a line one scene words differently has the scene behind its id: ev0016-89.0291
    ids = [re.sub(r"\.\d{4}$", "", line.split(" | ")[0][3:]) for line in lines]
    wanted = set(re.findall(r"[a-z]+\d*[:-][\w.]+(?:-\d+)?", found))
    near = {n for i, key in enumerate(ids) if key in wanted for n in range(i - 5, i + 6)}
    shown = "\n".join(line for i, line in enumerate(lines) if i in near)
    out = STORY / "reports" / f"{name}.recheck.md"
    said = ask("\n\n".join([RECHECK, FIXES, "# glossary.md\n" + read("glossary.md"),
                            f"# The findings on {name}\n" + found, "# The lines now\n" + shown]), out)
    verdict = re.search(r"### Assessment\s*\n+\W*(ok|issue)\b\W*(.*)", read(out), re.I) if out.exists() else None
    if verdict and not said.startswith("FAILED"):
        word = "fixed" if verdict[1].lower() == "ok" else "issue"
        path = STORY / "verdicts" / f"{name}.tsv"
        path.parent.mkdir(exist_ok=True)
        with ONE_AT_A_TIME:  # the gate keeps the verdicts' times in one file
            path.write_text(f"{name}\t{word}\t{verdict[2].strip()}\n", encoding="utf-8", newline="\n")
            qa_gate.forget_time(str(path))  # else a verdict with the same words as the last one counts as that one
    return name, said


def rulings():
    """The reviewer's word on the findings of docs/findings.tsv that were settled without its own wording."""
    listed = subprocess.run([sys.executable, "-X", "utf8", "tools/findings.py", "unchecked"], capture_output=True,
                            encoding="utf-8", cwd=ROOT, check=True).stdout
    if not listed.strip():
        print("nothing to confirm")
        return 0
    out = REVIEW / "rulings.report"
    said = ask("\n\n".join([RULINGS, "# glossary.md\n" + read("glossary.md"),
                            "# docs/decisions.md\n" + read("docs/decisions.md"), "# The findings\n" + listed]), out)
    if said.startswith("FAILED"):
        print(said)
        return 1
    block = re.search(r"```verdicts\n(.*?)```", read(out), re.S)
    verdicts = REVIEW / "rulings.tsv"
    verdicts.write_text(block[1] if block else "", encoding="utf-8", newline="\n")
    print(*(line for line in (block[1].splitlines() if block else []) if "\tok" not in line), sep="\n")
    return subprocess.run([sys.executable, "-X", "utf8", "tools/findings.py", "confirm", str(verdicts)], cwd=ROOT).returncode


def minors():
    """Files the reports' Minor notes in docs/polish.md, each once."""
    import findings
    polish = ROOT / "docs/polish.md"
    text = polish.read_text(encoding="utf-8") if polish.exists() else "# Polish: Minor review notes\n\n"
    new = 0
    for report in sorted([*REVIEW.glob("b*.md"), *(STORY / "reports").glob("*.md")]):
        for _, _, line in findings.items(report.read_text(encoding="utf-8"), "minor"):
            if line not in text:
                text += f"- [ ] {line}\n"
                new += 1
    polish.write_text(text, encoding="utf-8", newline="\n")
    print(f"{new} new notes in docs/polish.md")
    return 0


def apply(specs):
    """Writes the fixes that pass batches.py, prints the others and the lines edited since the review."""
    import batches
    entries, terms = batches.index(), batches.glossary()
    good = {}
    for spec in specs:
        story = spec[0].isdigit()  # a chapter: 01_common_scenes_1
        path = (STORY / "reports" if story else REVIEW) / f"fix_{spec}.tsv"
        rows = [(r[0], "\t".join(r[1:])) for r in batches.read_tsv(path)]
        if re.match(r"b\d", spec):
            old, rows = batches.stale(rows, f"work/review/{spec}.txt")
            print(*(f"{spec} {i}: edited since the review" for i, _ in old), sep="\n", end="\n" * bool(old))
        for i, en in rows:
            bad = batches.problems(entries[i], en, terms) if i in entries else ["unknown id"]
            print(*(f"{spec} {i}: {p}: {en!r}" for p in bad), sep="\n", end="\n" * bool(bad))
            good.update({} if bad else {i: en})
    batches.merge(good, True)
    return 0


def main(argv):
    if argv[0] == "apply":
        return apply(argv[1:])
    if argv[0] in ("minors", "rulings"):
        return {"minors": minors, "rulings": rulings}[argv[0]]()
    job = {"batches": batch_review, "story": story_review, "recheck": recheck}[argv[0]]
    with ThreadPoolExecutor(3) as pool:
        bad = 0
        for name, result in pool.map(job, argv[1:]):
            print(f"{name}: {result}", flush=True)
            bad |= result.startswith(("FAILED", "no pairs")) or "NO ASSESSMENT" in result
    return int(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

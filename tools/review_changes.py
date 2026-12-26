"""A second reader for edited lines: every line whose English differs from a commit goes to the review agent, which
names the ones the edit made wrong.

  review_changes.py COMMIT      work/review/changes_NN.md and fix_changes_NN.tsv, 250 lines a report
                                (then `review.py apply changes_01 ...`)"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import review

BRIEF = """# Review of edits to a finished translation
A Japanese to English fan translation of a PSP card battle and school romance game was reviewed and finished. Then
about 1,200 lines were edited from old review notes, some of which were out of date. Below is every edited line:
id | speaker | Japanese, then OLD and NEW English. Report a line only when NEW is wrong: a mistranslation or lost
information, a broken speaker voice, a glossary term not used, an error of English, or clearly worse than OLD. Matters
of taste are not findings. For each, give the complete English that should stand (OLD again, when OLD was right).
Report: `### Issues` with `#### Critical` and `#### Important` (`- id - what is wrong`; "None." if nothing), then
`### Assessment` and one line.
"""


def changed(commit):
    """[(id, speaker, Japanese, old, new)]"""
    out = []
    files = subprocess.run(["git", "ls-files", "script"], capture_output=True, text=True, cwd=review.ROOT).stdout.split()
    for f in files:
        if not f.endswith(".json"):
            continue
        was = subprocess.run(["git", "show", f"{commit}:{f}"], capture_output=True, encoding="utf-8", cwd=review.ROOT).stdout
        old = {e["id"]: e.get("en", "") for e in json.loads(was)} if was else {}
        out += [(e["id"], e.get("speaker", ""), e["jp"], old[e["id"]], e.get("en", ""))
                for e in json.loads(review.read(f)) if e["id"] in old and old[e["id"]] != e.get("en", "")]
    return out


def one(job):
    n, rows = job
    lines = "\n".join(f">> {i} | {who} | {jp}\n   OLD {old}\n   NEW {new}" for i, who, jp, old, new in rows)
    prompt = "\n\n".join([BRIEF, review.FIXES, "# glossary.md\n" + review.read("glossary.md"),
                          "# docs/style-reference.md\n" + review.read("docs/style-reference.md"),
                          "# docs/card-text.md\n" + review.read("docs/card-text.md"), "# Edited lines\n" + lines])
    return n, review.ask(prompt, review.REVIEW / f"changes_{n:02d}.md")


def main(argv):
    rows = changed(argv[0])
    jobs = [(n // 250 + 1, rows[n:n + 250]) for n in range(0, len(rows), 250)]
    bad = 0
    with ThreadPoolExecutor(3) as pool:
        for n, said in pool.map(one, jobs):
            print(f"changes_{n:02d}: {said}", flush=True)
            bad |= said.startswith("FAILED") or "NO ASSESSMENT" in said
    print(f"{len(rows)} edited lines in {len(jobs)} reports")
    return int(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""One-command check (the pre-commit hook runs it): the jobs below, five at a time; exit 1 when any fails.

`check.py translated`: the whole script, every surveyed picture and card is in English, the story pass is current and no
Critical or Important review finding is open.

`check.py inserted` (phase 7): all of the above, then a fresh build of both images, verified against the originals byte
for byte (tools/verify.py) and scanned for Japanese left in their text (tools/leftover.py), no lettering sticking out of
a redrawn label (tools/rects.py) and docs/polish.md ticked.

`check.py played` (phase 8): both images boot, every sheet of the tours in work/qa/screens has a passing verdict that
belongs to the image in build/, and the game was seen to draw every string that docs/text_unshown.tsv doesn't explain.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]
JOBS = {t.stem: PY + ["-m", "pytest", "-q", "-m", "not slow", str(t)] for t in sorted(ROOT.glob("tests/test_*.py"))}
JOBS |= {"fit": PY + ["tools/fit.py"], "batches": PY + ["tools/batches.py", "check"]}
LONG = ("test_insert", "test_extract")  # start first, so the short ones fill the gaps
ALONE = ("test_identity",)  # it rebuilds a whole image in memory: beside the others it died
TRANSLATED = {"text": PY + ["tools/batches.py", "lint"], "pictures": PY + ["tools/gfx.py", "check"],
              "cards": PY + ["tools/cards.py", "check"],
              "findings": PY + ["tools/findings.py", "check"],
              "chapters": PY + ["tools/batches.py", "chapters", "--check"],
              "story": PY + ["tools/skill.py", "qa_gate.py", "check", "work/qa/story/manifest.tsv", "work/qa/story/verdicts"]}


def run(item):
    name, cmd = item
    p = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL,  # the harness has no valid stdin handle to inherit
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, p.returncode, (p.stdout + p.stderr).strip()


INSERTED = {"rects": PY + ["tools/rects.py"],
            "polish": PY + ["-c", "import sys; sys.exit('- [ ] ' in open('docs/polish.md', encoding='utf-8').read())"]}
# one after the other, after the rest: the build and the reading of the images each take most of the memory
IMAGES = (("build", PY + ["tools/build.py"]), ("verify", PY + ["tools/verify.py"]),
          ("leftover", PY + ["tools/leftover.py"]))  # Japanese left in the built program, scripts and tables
PLAYED = {"smoke": PY + ["tools/smoke.py"], "coverage": PY + ["tools/textcov.py"],
          "sheets": PY + ["tools/skill.py", "qa_gate.py", "check", "work/qa/manifest.tsv", "work/qa/verdicts"]}
MODES = {"translated": TRANSLATED, "inserted": JOBS | TRANSLATED | INSERTED, "played": PLAYED}


def report(name, code, out):
    print(f"== {name}: {'ok' if code == 0 else f'FAIL ({code})'}\n{out}", flush=True)
    return code != 0


if __name__ == "__main__":
    what = sys.argv[1:]
    if len(what) > 1 or what and what[0] not in MODES:
        sys.exit(f"modes: {', '.join(MODES)}")
    jobs = MODES[what[0]] if what else JOBS
    failed = False
    order = sorted((job for job in jobs.items() if job[0] not in ALONE), key=lambda job: job[0] not in LONG)
    with ThreadPoolExecutor(5) as ex:  # more at once ran out of memory beside another project's emulators
        for result in ex.map(run, order):
            failed |= report(*result)
    for job in jobs.items():
        if job[0] in ALONE:
            failed |= report(*run(job))
    if what == ["inserted"]:
        for job in IMAGES:
            name, code, out = run(job)
            failed |= report(name, code, out[-3000:])
            if code:
                break
    sys.exit(failed)

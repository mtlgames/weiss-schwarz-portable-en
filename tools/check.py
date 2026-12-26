"""One-command check (the pre-commit hook runs it): every job below at once; exit 1 when any fails.

`check.py translated`: the whole script, every surveyed picture and card is in English, the story pass is current.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]
JOBS = {t.stem: PY + ["-m", "pytest", "-q", "-m", "not slow", str(t)] for t in sorted(ROOT.glob("tests/test_*.py"))}
JOBS |= {"fit": PY + ["tools/fit.py"], "batches": PY + ["tools/batches.py", "check"]}
TRANSLATED = {"text": PY + ["tools/batches.py", "lint"], "pictures": PY + ["tools/gfx.py", "check"],
              "cards": PY + ["tools/cards.py", "check"],
              "story": PY + ["tools/skill.py", "qa_gate.py", "check", "work/qa/story/manifest.tsv", "work/qa/story/verdicts"]}


def run(item):
    name, cmd = item
    p = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL,  # the harness has no valid stdin handle to inherit
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, p.returncode, (p.stdout + p.stderr).strip()


if __name__ == "__main__":
    failed, jobs = 0, TRANSLATED if sys.argv[1:] == ["translated"] else JOBS
    with ThreadPoolExecutor(len(jobs)) as ex:
        for name, code, out in ex.map(run, jobs.items()):
            print(f"== {name}: {'ok' if code == 0 else f'FAIL ({code})'}\n{out}")
            failed |= code != 0
    sys.exit(failed)

"""One-command check (the pre-commit hook runs it): every job below at once; exit 1 when any fails."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]
JOBS = {t.stem: PY + ["-m", "pytest", "-q", "-m", "not slow", str(t)] for t in sorted(ROOT.glob("tests/test_*.py"))}
JOBS |= {"fit": PY + ["tools/fit.py"], "batches": PY + ["tools/batches.py", "check"]}


def run(item):
    name, cmd = item
    p = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL,  # the harness has no valid stdin handle to inherit
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, p.returncode, (p.stdout + p.stderr).strip()


if __name__ == "__main__":
    failed = 0
    with ThreadPoolExecutor(len(JOBS)) as ex:
        for name, code, out in ex.map(run, JOBS.items()):
            print(f"== {name}: {'ok' if code == 0 else f'FAIL ({code})'}\n{out}")
            failed |= code != 0
    sys.exit(failed)

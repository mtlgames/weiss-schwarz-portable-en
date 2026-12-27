"""All phase 8 tours on the images in build/, in the order docs/re/debug.md gives, stopping at the first failure.

    python -X utf8 tools/debug/chain.py          about 35 minutes; logs in work/qa/chain_<step>.log

Then: qa_gate.py init ... --build, todo, vqa.py codex, check (docs/re/debug.md)."""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STEPS = [("p0", ["tools/debug/playevents.py", "--answer", "0"]),
         ("p1", ["tools/debug/playevents.py", "--answer", "1"]),
         ("tour", ["tools/debug/tour.py"]),
         ("calls", ["tools/debug/calls.py"]),
         ("schwarz", ["tools/debug/tour.py", "--schwarz", "schwarz-myroom", "schwarz-shop", "schwarz-freefight",
                      "schwarz-prologue", "schwarz-result"]),
         ("climax", ["tools/debug/calls.py", "climax"]),
         ("fill", ["tools/debug/playevents.py", "--fill"]),  # reads the logs of all the tours before it
         ("lines", ["tools/debug/linesheets.py"]),
         ("textcov", ["tools/textcov.py"])]

if __name__ == "__main__":
    first = [name for name, _ in STEPS].index(sys.argv[1]) if sys.argv[1:] else 0  # chain.py calls: resume there
    for name, command in STEPS[first:]:
        with open(ROOT / f"work/qa/chain_{name}.log", "wb") as log:
            code = subprocess.run([sys.executable, "-X", "utf8", *command], cwd=ROOT, stdin=subprocess.DEVNULL,
                                  stdout=log, stderr=subprocess.STDOUT).returncode
        print(f"{name} exit {code} {time.strftime('%H:%M')}", flush=True)
        if code:
            sys.exit(code)

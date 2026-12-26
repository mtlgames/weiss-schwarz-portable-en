"""Cold-boot both built ISOs to the title menu, side by side: python -X utf8 tools/smoke.py [weiss|schwarz ...]

Exit 0 only when every edition passes emu.py --smoke. Shots land in work/qa/smoke/<edition>/."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from editions import EDITIONS, ROOT
from skill import SCRIPTS


def run(name):
    p = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/emu.py", str(EDITIONS[name]["out"]),
                        "--out", f"work/qa/smoke/{name}", "--route", "tools/routes/boot.txt", "--smoke"],
                       cwd=ROOT, stdin=subprocess.DEVNULL,  # the harness has no valid stdin handle to inherit
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, p.returncode, (p.stdout + p.stderr).strip()


if __name__ == "__main__":
    names = sys.argv[1:] or list(EDITIONS)
    with ThreadPoolExecutor(2) as ex:
        results = list(ex.map(run, names))
    for name, code, out in results:
        print(f"{name}: exit {code}\n{out}")
    sys.exit(max(code != 0 for _, code, _ in results))

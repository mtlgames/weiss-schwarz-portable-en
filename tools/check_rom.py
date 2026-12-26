"""check_rom.py: refuse to build from a dump that isn't the one listed in rom.sha1.

A wrong revision or an already-patched copy otherwise builds fine and breaks at random offsets in game.
Call check() at the top of build.py; run it alone to check a fresh dump. Exit 1 on a missing or wrong file."""
import hashlib
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha1(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha1").hexdigest()


def check(listing=ROOT / "rom.sha1"):
    want = {}
    for line in listing.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            digest, name = line.split(None, 1)
            want[name.strip().lstrip("*")] = digest.lower()
    for name in want:
        if not (ROOT / name).is_file():
            sys.exit(f"missing {name}: copy your dump there (see README)")
    with ThreadPoolExecutor(2) as ex:   # two 1.2 GB discs: hash them side by side
        for (name, digest), got in zip(want.items(), ex.map(sha1, [ROOT / n for n in want])):
            if got != digest:
                sys.exit(f"{name}: SHA-1 {got}, expected {digest}. Wrong revision, a header, or already patched?")


if __name__ == "__main__":
    check()
    print("rom ok")

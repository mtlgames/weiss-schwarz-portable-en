"""Build the English ISOs: python -X utf8 tools/build.py [weiss|schwarz ...]   (default: both, side by side)

Checks the dumps against rom.sha1, repacks the archive and the install data, and writes
build/wsp_boost_<edition>_en.iso."""
import sys
from concurrent.futures import ThreadPoolExecutor

import brp
import check_rom
import iso9660
import pgd
from editions import EDITIONS

BRP = brp.FILES + "__FINAL.BRP"
BRH = brp.FILES + "_FINAL.BRH"
INSTALL = "/PSP_GAME/INSDIR/INSTALL.BIN"


def changes():
    """{name hash: new plain content} for the archive entries. Empty until the text pipeline exists."""
    return {}


def replacements(changed):
    """{path in the image: new bytes}. The data files are the same in both editions, so this runs once.

    The install data is a copy of the archive, so it gets the same content (docs/re/archive.md)."""
    data, header = brp.read_disc("weiss", BRP), brp.read_disc("weiss", BRH)
    new_data, new_header = brp.pack(data, header, changed)
    install = pgd.rewrite(brp.read_disc("weiss", INSTALL), data, new_data)
    return {BRP: new_data, BRH: new_header, INSTALL: install}


def build(edition, files):
    e = EDITIONS[edition]
    e["out"].parent.mkdir(exist_ok=True)
    iso9660.patch(str(e["rom"]), str(e["out"]), files)
    return e["out"]


def main(names):
    bad = [n for n in names if n not in EDITIONS]
    if bad:
        sys.exit(f"unknown edition {bad}: use {list(EDITIONS)}")
    check_rom.check()
    files = replacements(changes())
    with ThreadPoolExecutor(2) as ex:
        for out in ex.map(build, names or EDITIONS, [files] * len(names or EDITIONS)):
            print("built", out, out.stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1:])

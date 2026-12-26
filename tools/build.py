"""Build the English ISOs: python -X utf8 tools/build.py [weiss|schwarz ...]   (default: both, side by side)

Checks the dumps against rom.sha1, then writes build/wsp_boost_<edition>_en.iso."""
import sys
from concurrent.futures import ThreadPoolExecutor

import check_rom
import iso9660
from editions import EDITIONS


def replacements(edition):
    """{path in the image: new bytes} for one edition. Empty until the text pipeline exists."""
    return {}


def build(edition):
    e = EDITIONS[edition]
    e["out"].parent.mkdir(exist_ok=True)
    iso9660.patch(str(e["rom"]), str(e["out"]), replacements(edition))
    return e["out"]


def main(names):
    bad = [n for n in names if n not in EDITIONS]
    if bad:
        sys.exit(f"unknown edition {bad}: use {list(EDITIONS)}")
    check_rom.check()
    with ThreadPoolExecutor(2) as ex:
        for out in ex.map(build, names or EDITIONS):
            print("built", out, out.stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1:])

"""Build the English ISOs: python -X utf8 tools/build.py [weiss|schwarz ...] [--marker]   (default: both, side by side)

Checks the dumps against rom.sha1, puts script/ into the archive, the install data and the EBOOTs, the drawn pictures
(tools/textures.py) and climax movies (tools/movies.py, needs ffmpeg with libx264) beside them, and writes
build/wsp_boost_<edition>_en.iso. --marker writes build/marker_<edition>.iso instead: every string is a tag and filler
(work/marker.tsv lists the tags)."""
import sys
from concurrent.futures import ThreadPoolExecutor

import brp
import check_rom
import ebootw
import extract
import gfx
import insert
import iso9660
import movies
import pgd
import textures
from editions import EDITIONS

BRP = brp.FILES + "__FINAL.BRP"
BRH = brp.FILES + "_FINAL.BRH"
INSTALL = "/PSP_GAME/INSDIR/INSTALL.BIN"
EBOOT = "/PSP_GAME/SYSDIR/EBOOT.BIN"


def replacements(changed):
    """{path in the image: new bytes}. The data files are the same in both editions, so this runs once.

    The install data is a copy of the archive, so it gets the same content (docs/re/archive.md)."""
    data, header = brp.read_disc("weiss", BRP), brp.read_disc("weiss", BRH)
    new_data, new_header = brp.pack(data, header, changed)
    install = pgd.rewrite(brp.read_disc("weiss", INSTALL), data, new_data)
    return {BRP: new_data, BRH: new_header, INSTALL: install}


def build(edition, files, out=None, films=()):
    """One image: the files replaced, then the movies written over the originals."""
    e = EDITIONS[edition]
    out = out or e["out"]
    out.parent.mkdir(exist_ok=True)
    iso9660.patch(str(e["rom"]), str(out), files)
    movies.write(out, films)
    return out


def pictures(changed):
    """The archive entries with the drawn textures and save icons put in, on top of the changed text files."""
    entries = extract.load()[0]

    def now(h):
        return changed[h] if h in changed else entries[h][0]

    changed = {**changed, **textures.archive(now)}
    for edition, name in gfx.SAVE_ICONS.items():
        h = int(name, 16)
        changed[h] = textures.save_pack(edition, now(h))
    return changed


def main(argv):
    names = [a for a in argv if a != "--marker"] or list(EDITIONS)
    bad = [n for n in names if n not in EDITIONS]
    if bad:
        sys.exit(f"unknown edition {bad}: use {list(EDITIONS)}")
    marked = "--marker" in argv
    script = extract.existing()
    texts = insert.marker(script) if marked else insert.english(script)
    with ThreadPoolExecutor(4) as ex:
        dumps = ex.submit(check_rom.check)
        eboots = {n: ebootw.sign(insert.executable(n, texts).finish()) for n in names}  # pyeboot is not thread-safe
        changed = insert.archive(texts, [] if marked else extract.scene_lines())
        films, own = [], {n: {EBOOT: eboots[n]} for n in names}
        if not marked:  # the marker build shows text boxes: the pictures stay Japanese
            changed = pictures(changed)
            films = movies.patches()
            for n in names:
                own[n].update(textures.disc(n))
        files = replacements(changed)
        dumps.result()
        outs = [EDITIONS[n]["out"].with_name(f"marker_{n}.iso") if marked else EDITIONS[n]["out"] for n in names]
        for out in ex.map(build, names, [{**files, **own[n]} for n in names], outs, [films] * len(names)):
            print("built", out, out.stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1:])

"""String viewer: show any strings in the game's own dialogue box, one screenshot each.

    python -X utf8 tools/debug/viewer.py --text "line 1" --text "line 2\\nsecond row"
    python -X utf8 tools/debug/viewer.py --tsv FILE          # rows: id<TAB>text  (\\n in text = new row)
    python -X utf8 tools/debug/viewer.py --check             # sample strings; used by regen.py

It warps to event 109 (107 KB, one of the longest) with that event's message constants replaced by the strings, so
typing, fonts, wrapping and the box are the game's. More than one batch means one cold boot per batch.
Shots land in --out as b<batch>_<n>_<id>.png. Strings are encoded cp932."""
import argparse
import struct
import sys
from pathlib import Path

from PIL import Image

import warp
from editions import EDITIONS, ROOT

import gamefont  # tools/ is on sys.path via warp
import luac

HOST = "LUA/EVENT/EVENT0109.LUA"
SETTABLE = 9
BOOT = "900 -"  # from New Game until the first line is up
SAMPLE = [("s1", "これは文字列ビューアのテストです。"), ("s2", "The quick brown fox jumps over the lazy dog."),
          ("s3", "Two rows:\nABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz 0123456789")]


def message_slots(chunk):
    """The constant index of each message text of the main function, in display order (shared constants once)."""
    slots = []
    consts = chunk["const"]
    for (ins,) in struct.iter_unpack("<I", chunk["code"]):
        op, c, b = ins & 63, ins >> 14 & 511, ins >> 23
        if op == SETTABLE and b >= 256 and c >= 256 and consts[b - 256] == (4, b"messagetext") and c - 256 not in slots:
            slots.append(c - 256)
    return slots


def host_chunk(rows):
    """-> (chunk bytes showing as many of `rows` as fit, how many)."""
    original = (ROOT / "work/unpacked" / f"{_hash()}.luac").read_bytes()
    chunk = luac.parse(original)
    slots = message_slots(chunk)
    count = min(len(rows), len(slots))
    while count:
        const = list(luac.parse(original)["const"])
        for slot, (ident, text) in zip(slots, rows[:count]):
            const[slot] = (4, text.translate(str.maketrans(gamefont.WIDE)).encode("cp932"))
        for slot in slots[count:]:
            const[slot] = (4, b" ")
        data = luac.dump({**chunk, "const": const})
        if len(data) <= len(original):
            return data, count
        count -= 1
    raise ValueError(f"a string too long for the host chunk: {rows[0][0]}")


def _hash():
    import brp
    return f"{brp.name_hash(HOST):08x}"


def box_pixels(shot):
    """The text rows' dark pixels (the backdrop moves, the page arrow bobs): changes when another line is up."""
    with Image.open(shot) as image:
        rows = image.convert("L").crop((40, 230, 440, 268))
    return rows.point(lambda v: 255 * (v < 60)).tobytes()


def show(rows, iso, out, step=150):
    """One boot per batch from the title state; -> list of screenshot paths."""
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("b*.png"):
        old.unlink()
    shots, batch = [], 0
    while rows:
        data, count = host_chunk(rows)
        game = warp.Game(iso, out, {warp.HOOK: warp.source(HOST), HOST: data}, state=warp.title_state(iso),
                         limit=120 + count * 10)
        try:
            frame = warp.warp(game, BOOT)
            previous = None
            for n, (ident, _) in enumerate(rows[:count]):
                shot = game.shot(f"b{batch:02d}_{n:03d}_{ident}.png")
                for _ in range(8):  # a character walks on or a sound plays before the next line: wait for a new one
                    if (now := box_pixels(shot)) != previous:
                        break
                    frame = game.play(f"{step} -", 0, frame)
                    shot = game.shot(Path(shot).name)
                else:
                    raise RuntimeError(f"viewer stuck before string {n} ({ident}): the box did not change")
                previous = now
                shots.append(shot)
                frame = game.play(f"6 circle;{step} -", 0, frame)
            if game.errors or HOST not in game.loaded:
                raise RuntimeError(f"viewer failed: {game.errors[:2]}, loaded {game.loaded[-3:]}")
        finally:
            game.close()
        rows, batch = rows[count:], batch + 1
    return shots


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--tsv")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--iso", default=str(EDITIONS["weiss"]["out"]))
    ap.add_argument("--out", default="work/qa/viewer")
    a = ap.parse_args()
    rows = [(f"t{i}", t.replace("\\n", "\n")) for i, t in enumerate(a.text)]
    if a.tsv:
        with open(a.tsv, encoding="utf-8") as f:
            rows += [(i, t.replace("\\n", "\n")) for i, t in (line.rstrip("\n").split("\t", 1) for line in f if "\t" in line)]
    if a.check:
        rows = SAMPLE
    if not rows:
        sys.exit(__doc__)
    shots = show(rows, a.iso, ROOT / a.out)
    blank = [s for s in shots if warp.psp.blank(s)]
    print(f"{len(shots)} strings shown -> {a.out}" + (f"; blank: {blank}" if blank else ""))
    sys.exit(1 if blank or len(shots) != len(rows) else 0)


if __name__ == "__main__":
    main()

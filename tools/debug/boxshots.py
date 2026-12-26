"""Proof shots of every text box, for docs/boxes.tsv: plays the routes in boxshots.tsv on a marker build.

    python -X utf8 tools/build.py weiss --marker
    python -X utf8 tools/debug/boxshots.py [ROUTE ...] [--iso ISO] [--jobs 6] [--out DIR]

Each route is a scene from scenes.tsv (its own route is played first), event:N or a script path, then words as in
explore.py: a button presses it and waits, a number waits that many frames, "word*N" repeats it, and "@group" saves the
screen as docs/boxes/<group>.png. In a marker shot every text starts with its id (work/marker.tsv) and each row ends in
a bar at the last pixel of its budget, so a missing bar means the box is narrower than docs/boxes.tsv says.
Exit 1 when a route fails or a group of docs/boxes.tsv has no route."""
import argparse
import re
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

import explore
import warp
from editions import ROOT

import fit  # tools/ is on sys.path via warp

ROUTES = ROOT / "tools/debug/boxshots.tsv"
SHOTS = ROOT / "docs/boxes"
MARKER = ROOT / "build/marker_weiss.iso"


def routes():
    """-> {name: (scene, vars, [word, ...])}"""
    out = {}
    for line in ROUTES.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, scene, variables, words = line.split("\t")
            full = []
            for word in words.split():
                m = re.fullmatch(r"(.+)\*(\d+)", word)
                full += [m[1]] * int(m[2]) if m else [word]
            out[name] = scene, variables, full
    return out


def play(name, iso, out=SHOTS):
    scene, variables, words = routes()[name]
    target, base_vars, route = warp.scenes().get(scene, (scene, "-", "900 -"))[:3]
    game, saved = None, []
    try:
        swaps = {warp.HOOK: warp.source(target, base_vars if variables == "=" else variables)}
        game = warp.Game(iso, ROOT / "work/qa/boxshots" / name, swaps, state=warp.title_state(iso), limit=500)
        frame = warp.warp(game, route)
        for word in words:
            if word.startswith("@"):
                shot = game.shot(f"{word[1:]}.png")
                with Image.open(shot) as image:
                    image.convert("RGB").quantize(64).save(out / f"{word[1:]}.png", optimize=True)
                saved.append(word[1:])
            else:
                frame = game.play(f"{word} -" if word.isdigit() else f"6 {word};{explore.WAIT} -", 0, frame)
        return saved, "; ".join(game.errors[:1])
    except Exception as e:
        traceback.print_exc()
        return saved, f"{type(e).__name__}: {e}"
    finally:
        if game:
            game.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("route", nargs="*")
    ap.add_argument("--iso", default=str(MARKER))
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--out", type=Path, default=SHOTS, help="another folder, for shots of the English build")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    table = routes()
    names = a.route or list(table)
    bad = 0
    warp.title_state(a.iso)
    with ThreadPoolExecutor(a.jobs) as ex:
        for name, (saved, fault) in zip(names, ex.map(lambda n: play(n, a.iso, a.out), names)):
            bad += bool(fault)
            print(f"{name}: {', '.join(saved)}{'  FAILED ' + fault if fault else ''}")
    missing = set(fit.budgets()) - {w[1:] for _, _, words in table.values() for w in words if w.startswith("@")}
    if missing:
        print("no route for", ", ".join(sorted(missing)))
    sys.exit(1 if bad or missing else 0)


if __name__ == "__main__":
    main()

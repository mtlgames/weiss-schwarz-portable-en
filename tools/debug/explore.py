"""Try key routes from known scenes and see each step: how new boxes and warps are found.

    python -X utf8 tools/debug/explore.py ISO OUT "NAME=SCENE:KEYS" ... [--jobs 6] [--vars NAME=G:DATEID=40]

SCENE is a scenes.tsv name (its own route is played first), event:N or a script path. KEYS are words: a button name
presses it and waits, a number waits that many frames ("circle down 300 circle"). A shot after every word lands in
OUT/NAME/ and OUT/NAME.png is the sheet, in order."""
import argparse
import subprocess
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor

import warp
from editions import ROOT
from skill import SCRIPTS

WAIT = 60  # frames after a press


def explore(job, iso, out, variables):
    name, _, rest = job.partition("=")
    scene, _, keys = rest.rpartition(":")
    target, base_vars, route = warp.scenes().get(scene, (scene, "-", "900 -"))[:3]
    folder = out / name
    shots, note = [], ""
    game = None
    try:
        swaps = {warp.HOOK: warp.source(target, variables.get(name, base_vars))}
        game = warp.Game(iso, folder, swaps, state=warp.title_state(iso), limit=400)
        for old in folder.glob("s*.png"):
            old.unlink()
        frame = warp.warp(game, route)
        shots.append(game.shot("s000.png"))
        for n, word in enumerate(keys.split(), 1):
            frame = game.play(f"{word} -" if word.isdigit() else f"6 {word};{WAIT} -", 0, frame)
            shots.append(game.shot(f"s{n:03d}_{word}.png"))
        note = "; ".join(game.errors[:1])
    except Exception as e:
        traceback.print_exc()
        note = f"{type(e).__name__}: {e}"
    finally:
        if game:
            game.close()
    if shots:
        subprocess.run([sys.executable, f"{SCRIPTS}/sheet.py", *map(str, shots), "--cols", "4", "--div", "2",
                        "--max", "24", "--out", str(out / f"{name}.png")], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL)
    return f"{name}: {len(shots)} shots {note}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("iso")
    ap.add_argument("out")
    ap.add_argument("route", nargs="+")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--vars", action="append", default=[])
    a = ap.parse_args()
    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    variables = dict(v.split("=", 1) for v in a.vars)
    warp.title_state(a.iso)
    with ThreadPoolExecutor(a.jobs) as ex:
        for line in ex.map(lambda job: explore(job, a.iso, out, variables), a.route):
            print(line)


if __name__ == "__main__":
    main()

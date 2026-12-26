"""Reach every scene of scenes.tsv from a cold boot; the phase 2 check.

    python -X utf8 tools/debug/regen.py [SCENE ...] [--iso ISO] [--jobs 6]

For each scene: cold boot, warp, play its route, and require that the target script was loaded, the game is still
running and the last frame is not blank. Writes work/states/<scene>.ppst, work/qa/warp/<scene>/final.png and
work/qa/warp/sheet.png (all the final frames). Exit 0 only when every scene passed. Then the string viewer
(viewer.py --check) must show its sample strings."""
import argparse
import subprocess
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import warp
from editions import EDITIONS, ROOT
from skill import SCRIPTS

OUT = ROOT / "work/qa/warp"


def run(name, spec, iso, tour=None):
    """`tour`: a folder for a warm run's shots (from the ISO's title state, one every 150 frames); no state is saved."""
    target, variables, route, want = spec
    out = (tour or OUT) / name
    state = ROOT / f"work/states/{name}.ppst"
    if not tour:
        state.unlink(missing_ok=True)
    (out / "final.png").unlink(missing_ok=True)
    game = None
    try:
        swaps = {} if target == "-" else {warp.HOOK: warp.source(target, variables)}
        game = warp.Game(iso, out, swaps, state=warp.title_state(iso) if tour else None, limit=300)
        frame = 0
        if not tour:
            game.play(warp.TITLE_ROUTE)
            frame = sum(n for n, _ in warp.psp.parse_route(warp.TITLE_ROUTE))
        if swaps:
            warp.warp(game, route, 150 if tour else 0, frame)
        else:  # the title menu itself: don't pick New Game
            game.play(route, 0, frame)
        game.shot("final.png")
        if not tour:
            game.save_state(str(state))
        if game.errors:
            return name, f"script error: {game.errors[0]}"
        if want != "-" and want not in game.loaded:
            return name, f"{want} was never loaded; last loads {game.loaded[-4:]}"
        if warp.psp.blank(str(out / "final.png")):
            return name, "final frame is blank"
        return name, None
    except Exception as e:
        traceback.print_exc()
        return name, f"{type(e).__name__}: {e}"
    finally:
        if game:
            game.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--iso", default=str(EDITIONS["weiss"]["out"]))
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--tour", help="quick look instead of the check: start warm, put the shots in this folder")
    a = ap.parse_args()
    tour = ROOT / a.tour if a.tour else None
    # a fresh clone has neither: the built ISO to boot, and the unpacked scripts the viewer and script log need
    for missing, tool in ((not Path(a.iso).exists(), ["tools/build.py"]),
                          (not (ROOT / "work/unpacked").exists(), ["tools/brp.py", "unpack"])):
        if missing:
            subprocess.run([sys.executable, "-X", "utf8", *tool], cwd=ROOT, check=True, stdin=subprocess.DEVNULL)
    all_scenes = warp.scenes()
    names = a.names or list(all_scenes)
    if tour:
        warp.title_state(a.iso)  # once, before the jobs that share it
    with ThreadPoolExecutor(a.jobs) as ex:
        results = list(ex.map(lambda n: run(n, all_scenes[n], a.iso, tour), names))
    failed = [(n, why) for n, why in results if why]
    out = tour or OUT
    shots = [str(out / n / "final.png") for n, _ in results if (out / n / "final.png").exists()]
    if shots:
        subprocess.run([sys.executable, f"{SCRIPTS}/sheet.py", *shots, "--cols", "4", "--div", "2", "--max", "32",
                        "--out", str(out / "sheet.png")], check=True, stdin=subprocess.DEVNULL)
    for n, why in failed:
        print("FAIL", n, why)
    print(f"{len(names) - len(failed)}/{len(names)} scenes reached")
    if failed:
        sys.exit(1)
    if not a.names and not tour:
        sys.exit(subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools/debug/viewer.py"), "--check",
                                 "--iso", a.iso], cwd=ROOT, stdin=subprocess.DEVNULL).returncode)


if __name__ == "__main__":
    main()

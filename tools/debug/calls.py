"""What a fight throws over the field: its end, level up and refresh on every battle skin, and the climax animations.

    python -X utf8 tools/debug/calls.py [SKIN ... | climax | CARD ...] [--jp] [--jobs 3]

Each skin (the player's setting OPTIONSKINID: 1 and 3-13; 2 is an empty entry of the game's table) has its own pictures,
cut into tiles by its 3D models, and a fight shows most of them only at its end. So the script of the first Stand Phase is
replaced by one that starts the four animations one after the other: sheet calls-NN. `climax` plays the animation or
movie of every climax card the same way, a dozen a fight: sheets climax-NN; a picture name (NA_W12_105) plays that one.
Without an argument: all skins. Sheets: work/qa/screens, the original's in work/qa/screens_jp."""
import argparse
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor

import tour
import warp
import cards  # tools/ is on sys.path via warp
import movies
from editions import EDITIONS, ROOT
from PIL import Image

PHASE = "LUA/BATTLEFIELD/BATTLEPHASE/PHASE1STAND.LUA"
EACH = 110  # script steps an animation gets, two frames each
SKINS = 1, *range(3, 14)
CALLS = "WIN", "LOSE", "LEVEL1", "REFRESH"
WAIT = 'c=be.com function y(n) for i=1,n do c("LUA2","YIELD") end end '
SKIN = WAIT + """c("SCENE","SWITCH","SWITCHGAMEPANEL","ON")
function p(x) c("ASQ","SET","BATTLEGAMEPANEL","ASQ_"..x) end
while true do %s end""" % " ".join(f'p("OPEN{name}") y({EACH})' for name in CALLS)
CLIMAX = WAIT + """c("GAMECORE","RAMSET","DBRAMNAMESTAGE","PLAYINGCLIMAXSETTING",0)
d="LUA/BATTLEFIELD/COMPONENTS/DEMOCLIMAX.LUA"
function show(folder,name) c("LUA2","DOFILE",d,folder,name,"PLAYER") y(2)
while c("LUA2","ISBUSY",d)==true do y(1) end y(150) end
y(250)
%s
while true do y(1) end"""
TOGETHER = 12  # climaxes a fight
LOADING = 9000  # frames a fight may take to load
IDLE = 900  # frames without a new picture: the last climax is over
LONGEST = 1500  # frames of one climax, movies included
LAST = 3  # shots of a climax on the sheet


def shot(game):
    with Image.open(game.shot("now.png")) as image:
        return image.convert("RGB")


def loading(image):
    """Black, or the loading picture: grey tones that a line from corner to corner parts from black."""
    dark = max(high for _, high in image.getextrema()) < 32
    greys = ((10, 60), 202), ((10, 150), 226), ((240, 20), 192), ((470, 60), 11), ((470, 130), 30)
    return dark or all(abs(value - grey) < 12 for at, grey in greys for value in image.getpixel(at))


def still(image):
    """The picture without the line across the field, which pulses all the time."""
    image = image.copy()
    image.paste((0, 0, 0), (30, 30, 480, 42))
    return image


def endings(shots):
    """[the last pictures of a climax, where its card lies open]: what comes before the empty field (the last shot)."""
    out, run, field = [], [], still(shots[-1])
    for image in shots:
        if not tour.differs(field, still(image)):
            out += [run[-LAST:]] if run else []
            run = []
        else:
            run.append(image)
    return out


def jobs_of(words):
    """[(sheet, skin, script, frames between two shots, frames in all, frames without a new picture that end it)]"""
    out = [(f"calls-{skin:02d}", skin, SKIN, 24, (len(CALLS) + 1) * EACH * 2, None)
           for skin in ([int(word) for word in words if word.isdigit()] if words else SKINS)]
    names = [word for word in words if not word.isdigit()]
    if names == ["climax"]:
        names = sorted(base for base in cards.pictures() if cards.files(base)["climax"])
    # a movie right after a climax without one is skipped at times, on the original disc too: movies get their own fights
    kinds = [[base for base in names if (base in movies.MOVIES.values()) == movie] for movie in (False, True)]
    parts = [kind[n:n + TOGETHER] for kind in kinds for n in range(0, len(kind), TOGETHER)]
    for n, part in enumerate(parts, 1):
        script = CLIMAX % " ".join(f'show("{base[:2]}","{base}")' for base in part)
        out.append((f"climax-{n:02d}", 1, script, 50, len(part) * LONGEST, IDLE))
    return out


def play(job, pool, sheets, folder):
    name, skin, script, every, longest, idle = job
    where = folder / name
    where.mkdir(parents=True, exist_ok=True)
    target, variables, route = warp.scenes()["freefight"][:3]
    swaps = {warp.HOOK: warp.source(target, f"{variables},G:OPTIONSKINID={skin}"), PHASE: script.encode("ascii")}
    game, fault, kept = None, "", []
    try:
        game = pool.start(where, swaps)
        frame = warp.warp(game, route)
        frame = start = game.play("6 square;300 -", 0, frame)
        while loading(shot(game)):
            if frame > start + LOADING:
                raise RuntimeError("the fight never loaded")
            frame = game.play("30 -", 0, frame)
        last, begun, changed = None, frame, frame
        while frame < begun + longest and not (idle and frame > changed + idle):  # the field shows before the first call
            frame = game.play(f"{every} -", 0, frame)
            image = shot(game)
            if idle and max(high - low for low, high in image.getextrema()) < 60:
                continue  # a white or black flash, or no picture yet: a busy emulator shows one now and then
            seen = still(image) if idle else image
            if tour.differs(last, seen):
                kept.append(image)
                last, changed = seen, frame
        fault = "; ".join(game.errors[:1])
    except Exception as e:
        traceback.print_exc()
        fault = f"{type(e).__name__}: {e}"
    finally:
        if game:
            pool.done(game)
    if idle and kept:
        runs = endings(kept)
        kept = sum(runs, [])
        if len(runs) != longest // LONGEST:
            fault = fault or f"{len(runs)} climaxes seen, not {longest // LONGEST}"
    tour.sheet(kept, name, sheets, tour.FILLED)
    return name, len(kept), fault


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="*")
    ap.add_argument("--jp", action="store_true")
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    iso, end = str(EDITIONS["weiss"]["rom" if a.jp else "out"]), "_jp" * a.jp
    warp.title_state(iso)
    todo = jobs_of(a.what)
    pool, bad = tour.Pool(iso, a.jobs, len(todo)), 0
    sheets, folder = ROOT / f"work/qa/screens{end}", ROOT / f"work/qa/draws{end}"
    with ThreadPoolExecutor(a.jobs) as ex:
        for name, count, fault in ex.map(lambda job: play(job, pool, sheets, folder), todo):
            bad += bool(fault) or not count
            print(f"{name}: {count} shots{'  FAILED ' + fault if fault else ''}", flush=True)
    pool.close()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

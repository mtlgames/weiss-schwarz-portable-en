"""Screen tour (phase 8): play the routes of tour.tsv and boxshots.tsv, log every text drawn, shoot every new screen.

    python -X utf8 tools/debug/tour.py [ROUTE ...] [--jp] [--schwarz] [--jobs 5]
    python -X utf8 tools/debug/tour.py --serve FOLDER [--jp]     try routes out in one emulator that stays up

A route is a scene of scenes.tsv (its own route is played first), event:N, a script path or "lua:CODE", then words: a
button presses it and waits, "button/20" waits 20 frames instead, a number waits that many frames, "word*N" repeats it,
"(a b c)*N" repeats a group, "@name" is only for boxshots.py. A leading "~" takes no shot (the texts are still logged).
"=GROUP,GROUP|x,y,w,h" repeats the words behind it, with every string of those groups in turn in the place of the ones
the game draws (filler.py), and shoots that part of the screen after each word; "~" words there leave the game's own
strings. With no word behind it, it takes the way there over and over, for strings a screen sets only as it opens.
A scene can end in "|SCRIPT.LUA|CODE": Lua source that runs in the place of that script of the game.
A shot is kept when the screen differs from the last kept one. Results: work/qa/draws/<route>/ (draws.log, scripts.log,
s*.png) and the sheets work/qa/screens/<route>[__n].png (--sheets only makes these again from the shots); --jp runs the original disc into
work/qa/screens_jp under the same names, --schwarz the other edition as "schwarz-<route>". Exit 1 when a route fails or
the game reports a script error.

--serve plays every FOLDER/<name>.job (one line in tour.tsv's form) as it appears, into FOLDER/<name>/ and
FOLDER/<name>*.png, then writes FOLDER/<name>.done with the result; FOLDER/stop ends it."""
import argparse
import functools
import queue
import re
import shutil
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops

import filler
import warp
from editions import EDITIONS, ROOT

TABLES = ROOT / "tools/debug/tour.tsv", ROOT / "tools/debug/boxshots.tsv"
WAIT = 60  # frames after a press
# A sheet's most pixels. Codex sees at most 2048 x 768 of a picture and shrinks a larger one, until the texts can't be read.
SHEET = 484, 552  # two whole screens: vqa.py doubles a sheet this narrow and puts the original's beside it
SKIN = 968, 552  # two by two for the long fights of the battle skins, where the lettering matters, not the small text
FILLED = 1936, 768  # the many strings of a "=" route, which have no original beside them


def words(text):
    """The words of a route with the repeats written out."""
    while m := re.search(r"\(([^()]*)\)\*(\d+)", text):
        text = text[:m.start()] + " ".join([m[1]] * int(m[2])) + text[m.end():]
    out = []
    for word in text.split():
        m = re.fullmatch(r"(.+)\*(\d+)", word)
        out += [m[1]] * int(m[2]) if m else [word]
    return out


def parsed(line):
    """A line of tour.tsv: (name, (scene, vars, [word, ...]))."""
    name, scene, variables, text = line.split("\t")
    return name, (scene, variables, words(text))


def routes():
    """-> {name: (scene, vars, [word, ...])}; tour.tsv wins over a route of the same name in boxshots.tsv."""
    out = {}
    for table in TABLES:
        for line in table.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                name, spec = parsed(line)
                out.setdefault(name, spec)
    for name in warp.scenes():
        out.setdefault(name, (name, "=", []))
    return out


def cut(keys):
    """(x, y, w, h): the part of the screen a route's sheets show."""
    area = next((w.partition("|")[2] for w in keys if w.startswith("=")), "")
    return tuple(map(int, area.split(","))) if area else (0, 0, 480, 272)


def size(name, keys):
    return FILLED if any(w.startswith("=") for w in keys) else SKIN if "skin-" in name else SHEET


def differs(a, b):
    """Whether two screens differ by more than a blinking cursor."""
    if a is None:
        return True
    box = ImageChops.difference(a, b).convert("L").point(lambda v: 255 * (v > 40)).resize((120, 68), Image.BOX)
    return sum(box.point(lambda v: v > 60).get_flattened_data()) > 12


class Pool:
    """Emulators that stay up from route to route, so a route doesn't wait for a free slot again."""

    def __init__(self, iso, jobs, routes=1 << 30):
        self.iso, self.free = iso, queue.SimpleQueue()
        self.waiting = routes - jobs  # routes nobody has started when all the workers are busy

    def start(self, out, swaps, limit=900):
        """An emulator on the title menu with the texts logged."""
        state = warp.title_state(self.iso)
        while True:
            try:
                game = self.free.get_nowait()
            except queue.Empty:
                game = filler.Game(self.iso, out, swaps, state=state, limit=limit)
                game.log_draws()
                return game
            try:
                game.restart(out, swaps, state, limit)
                return game
            except Exception:  # it died while it waited
                game.close()

    def done(self, game):
        """Take an emulator back, or close it: one that died, and one that no route is left for (it would hold a slot)."""
        self.waiting -= 1
        if game.p.poll() is None and self.waiting >= 0:
            self.free.put(game)
        else:
            game.close()

    def close(self):
        while not self.free.empty():
            self.free.get().close()


def play(name, spec, pool, folder, sheets):
    scene, variables, keys = spec
    scene, *instead = scene.split("|", 2)
    target, base_vars, route = warp.scenes().get(scene, (scene, "-", "900 -"))[:3]
    where = folder / name
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(parents=True, exist_ok=True)
    game, kept, last = None, [], None
    fault = "not started"
    try:
        keys = [w for w in keys if not w.startswith("@")]
        at = next((i for i, w in enumerate(keys) if w.startswith("=")), None)
        swaps = {} if target == "-" else {warp.HOOK: warp.source(target, base_vars if variables == "=" else variables)}
        if instead:
            swaps[instead[0]] = instead[1].encode("cp932")
        game = pool.start(where, swaps, 900 if at is None else 3600)

        def press(frame, word):
            key, _, wait = word.partition("/")
            return game.play(f"{key} -" if key.isdigit() else f"6 {key.replace('+', ' ')};{wait or WAIT} -", 0, frame)

        def shoot(area=(0, 0, 480, 272), all_new=False):
            nonlocal last
            with Image.open(game.shot("now.png")) as image:
                image = image.convert("RGB")
            if differs(last, image) or all_new and last.tobytes() != image.tobytes():
                last = image
                image.save(where / f"s{len(kept):04d}.png")
                game.draws.append(("SHOT", len(kept)))
                x, y, w, h = area
                kept.append(image.crop((x, y, x + w, y + h)))

        def go():
            """From the title menu to the end of the route, or to its "=" word. -> the frame."""
            frame = warp.warp(game, route) if swaps else game.play(route)
            shoot()
            for word in keys[:at]:
                frame = press(frame, word.lstrip("~"))
                if not word.startswith("~"):
                    shoot()
            return frame

        opening = at is not None and at == len(keys) - 1
        frame = 0 if opening else go()
        if opening:
            fill, seen = filler.Fill(keys[at]), 0
            while fill.rest():
                before = fill.shown
                game.start_fill(fill)
                go()
                game.stop_fill()
                if fill.shown == before:
                    raise RuntimeError(f"never shown: {fill.missing()}")
                del kept[seen:]
                last = None
                shoot()
                seen, logged = len(kept), game.draws
                game.restart(where, swaps, warp.title_state(pool.iso), 3600)
                game.draws[:0] = logged
        elif at is not None:
            groups, area = keys[at].partition("|")[0], cut(keys)
            kept.clear()  # the way there has its own route

            def step(word, frame):
                game.resting = word.startswith("~")
                frame = press(frame, word.lstrip("~"))
                if not game.resting:
                    shoot(area, True)
                return frame

            fill, steps = filler.Fill(groups), [functools.partial(step, word) for word in keys[at + 1:]]
            while fill.rest():
                before = fill.shown
                try:
                    filler.run(game, frame, fill, steps)
                except RuntimeError as e:
                    if fill.shown == before:
                        raise
                    print(f"{name}: the way there once more: {e}", file=sys.stderr, flush=True)
                    logged, seen = game.draws, len(kept)  # the screen ran dry: come here again for the others
                    game.restart(where, swaps, warp.title_state(pool.iso), 3600)
                    frame = go()
                    del kept[seen:]
                    game.draws[:0] = logged
        fault = "; ".join(game.errors[:1])
    except Exception as e:
        traceback.print_exc()
        fault = f"{type(e).__name__}: {e}"
    finally:
        if game:
            game.write_draws(where / "draws.log")
            pool.done(game)
            (where / "now.png").unlink(missing_ok=True)
    sheet(kept, name, sheets, size(name, keys))
    return name, len(kept), fault


def sheet(images, name, folder, size):
    """The shots on pages of at most `size` pixels, for the reviewers."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in [*folder.glob(f"{name}.png"), *folder.glob(f"{name}__*.png")]:
        old.unlink()
    if not images:
        return
    wide, high = images[0].width + 4, images[0].height + 4
    cols, rows = max(1, size[0] // wide), max(1, size[1] // high)
    for page, at in enumerate(range(0, len(images), cols * rows), 1):
        part = images[at:at + cols * rows]
        canvas = Image.new("RGB", (cols * wide, (len(part) + cols - 1) // cols * high), (64, 0, 64))
        for i, image in enumerate(part):
            canvas.paste(image, (i % cols * wide, i // cols * high))
        canvas.save(folder / (f"{name}.png" if len(images) <= cols * rows else f"{name}__{page:02d}.png"))


def serve(folder, pool, jobs):
    folder.mkdir(parents=True, exist_ok=True)

    def work(_):
        while not (folder / "stop").exists():
            time.sleep(0.3)
            for job in sorted(folder.glob("*.job"))[:1]:  # one at a time: a job added meanwhile can sort in front
                mine = job.with_suffix(".run")
                try:
                    job.rename(mine)
                except OSError:  # another worker was faster
                    continue
                name, spec = parsed(mine.read_text(encoding="utf-8").strip("\r\n"))
                _, count, fault = play(name, spec, pool, folder, folder)
                mine.unlink()
                (folder / f"{name}.done").write_text(f"{count} screens {fault}\n", encoding="utf-8")

    def worker(n):
        while not (folder / "stop").exists():
            try:
                work(n)
            except Exception:  # a worker that ends takes its share of the jobs with it, and nobody is told
                traceback.print_exc()

    with ThreadPoolExecutor(jobs) as ex:
        list(ex.map(worker, range(jobs)))
    (folder / "stop").unlink()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("route", nargs="*")
    ap.add_argument("--jp", action="store_true")
    ap.add_argument("--schwarz", action="store_true")
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--serve", type=Path)
    ap.add_argument("--sheets", action="store_true")
    a = ap.parse_args()
    iso = str(EDITIONS["schwarz" if a.schwarz else "weiss"]["rom" if a.jp else "out"])
    folder, sheets = ((ROOT / "work/qa/draws_jp", ROOT / "work/qa/screens_jp") if a.jp else
                      (ROOT / "work/qa/draws", ROOT / "work/qa/screens"))
    table = routes()
    if a.schwarz:
        table = {f"schwarz-{name}": spec for name, spec in table.items()}
    if a.sheets:
        for name in a.route or [name for name in table if (folder / name).exists()]:
            x, y, w, h = cut(table[name][2])
            images = [Image.open(p).convert("RGB").crop((x, y, x + w, y + h)) for p in sorted((folder / name).glob("s*.png"))]
            sheet(images, name, sheets, size(name, table[name][2]))
        return
    warp.title_state(iso)
    pool = Pool(iso, a.jobs) if a.serve else Pool(iso, a.jobs, len(a.route or table))
    if a.serve:
        serve(a.serve.resolve(), pool, a.jobs)
        return pool.close()
    bad = 0
    with ThreadPoolExecutor(a.jobs) as ex:
        for name, count, fault in ex.map(lambda n: play(n, table[n], pool, folder, sheets), a.route or list(table)):
            bad += bool(fault)
            print(f"{name}: {count} screens{'  FAILED ' + fault if fault else ''}", flush=True)
    pool.close()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

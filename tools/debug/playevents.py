"""Play every story event in the game itself: each message window and choice is logged and photographed (phase 8).

    python -X utf8 tools/debug/playevents.py [EVENT ...] [--iso ISO] [--answer 0|1|2] [--jobs 8] [--out DIR]

Events run one after another in one boot, as the game runs them, with R held (the game's own skip: every wait goes).
Each time the game draws a message (warp.DRAW hook) R is let go for a few frames, the window is shot, and R goes on. A
choice is shot and answered with option --answer (0 the first). DIR/<answer>/<event>/ gets draws.log (textlog format,
tools/textcov.py), NNN.png (the message window) and full_NNN.png (every 12th whole screen). A finished event is skipped
until its script, the font or the engine changes; exit 1 when an event did not reach its end.

--fill is for the lines no answer leads to: it plays long events with the lines and choices that tools/textcov.py counts
as never drawn in the place of their own (filler.py), into DIR/forced/."""
import argparse
import hashlib
import queue
import shutil
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

import filler
import warp
import brp  # tools/ is on sys.path via warp
import verify
from editions import EDITIONS, ROOT

OUT = ROOT / "work/qa/events"
WINDOW = (0, 176, 480, 272)  # the message window with the name plate
PER_BOOT = 12
NAMES = "Sakuma", "Hiroto"  # family, given: what the shots show for the player
MAIN = b"\xea\x64", b"\xea\x60"  # the two codes the scripts put in front of a message, by the window's colour
END = "@@EVENT"
IDLE = queue.SimpleQueue()  # emulators between two boots' worth of events


def source(events):
    """Lua that plays the events in turn, each announced by a text that is only for the log."""
    head = warp.source("lua:", "G:DATEID=20,G:FIRSTDECKID=1,G:SELECTDECKID=1,G:PARTNERID=1").decode("cp932")
    head = head[:head.rindex("while true do")]
    names = "".join(f'c("FONT","TEXTRAMSET","MAINMESS","{slot}","{name}") '
                    for slot, name in zip(("NIMAGESEIPLAYER", "NIMAGEMEIPLAYER"), NAMES))
    return (head + f'{names}\nfunction e(n) c("FONT","SET","MAINMESS","{END}"..n) y() y()\n'
            'local p="LUA/EVENT/EVENT"..n..".LUA" c("LUA2","DOFILE",p) y() y() while c("LUA2","ISBUSY",p)==true do y() end end\n'
            + "".join(f'e("{n:04d}")' for n in events) + 'e("9999")\nwhile true do y() end').encode("cp932")


class Player(filler.Game):
    def __init__(self, iso, out, events):
        super().__init__(iso, out, {warp.HOOK: source(events)}, state=warp.title_state(iso), limit=900)
        self.log_draws()
        self.clear()

    def again(self, iso, out, events):
        """Back to the title menu for more events, without giving the emulator slot away."""
        self.stop_fill()
        self.restart(out, {warp.HOOK: source(events)}, warp.title_state(iso), 900)
        self.clear()
        return self

    def clear(self):
        self.pending = self.event = None
        self.done, self.last = [], 0
        self.lines = []

    def drew(self, text):
        super().drew(text)
        self.last = self.frame()
        if text.startswith(END.encode()):
            number = int(text[len(END):])
            if self.event is not None:
                self.done.append(self.event)
            self.event = number
            self.halt = True
            self.lines = []
            return
        if text.startswith(MAIN):
            if self.pending == "message":
                self.lines.append(b"MISSED")
            self.pending, self.halt = "message", True
            self.press({})
        elif self.pending == "name" or self.pending is None:
            # a name plate comes right before its message; a choice's options come with no message after them
            self.pending = "name"
        self.lines.append(text)


def folder(out, event):
    return out / f"ev{event:04d}"


def stamps(iso):
    """{event: hash of what its windows depend on}: its own script in this image, the font and the engine changes. So a
    changed line replays its event, and a changed font or box all of them."""
    files = verify.listing(iso)
    engine = hashlib.sha1(b"".join((ROOT / "tools" / f"{name}.py").read_bytes() for name in ("gamefont", "ebootw")))
    where = {h: (at, size) for h, at, size, _ in brp.index(verify.read(iso, files, verify.INDEX))}
    start, out = files[verify.ARCHIVE][0] * 2048, {}
    with open(iso, "rb") as f:
        for n in numbers():
            at, size = where[brp.name_hash(f"LUA/EVENT/EVENT{n:04d}.LUA")]
            f.seek(start + at)
            whole = engine.copy()
            whole.update(f.read(size))
            out[n] = whole.hexdigest()
    return out


def play(events, iso, out, answer, stamp, fill=None):
    """Play a boot's worth of events, with a filler.Fill's strings in the place of their own; -> [(event, fault or None)]."""
    boot = out / f"_boot{events[0]:04d}"
    game, faults = None, {}
    try:
        try:
            game = IDLE.get_nowait().again(iso, boot, events)
        except queue.Empty:
            game = Player(iso, boot, events)
        if fill:
            game.start_fill(fill)
        frame = game.play(warp.NEW_GAME + ";2 -")
        count, current, options = 0, None, 0
        while game.event != 9999:
            game.run_to(frame + 24)  # returns early when a message or a new event comes up
            frame = game.frame()
            if game.event != current:
                if current is not None:
                    finish(game, out, current, stamp)
                current, count, game.pending = game.event, 0, None
                if current not in (None, 9999):
                    where = folder(out, current)
                    shutil.rmtree(where, ignore_errors=True)
                    where.mkdir(parents=True)
                    game.draws.clear()
                game.press({"rtrigger"})
                continue
            if game.pending == "message":
                frame += 3
                game.run_to(frame)
                shoot(game, where, count)
                count += 1
                game.pending = None
                game.press({"rtrigger"})
            elif game.pending == "name" and game.frame() - game.last > 20:  # nothing followed: a choice is up
                game.press({})
                frame = game.frame() + 6
                game.run_to(frame)
                shoot(game, where, count, whole=True)
                count += 1
                options = answer
                for _ in range(options):
                    frame = game.play("3 down;6 -", 0, frame)
                game.pending = None
                frame = game.play("3 circle;4 -", 0, frame)
                game.press({"rtrigger"})
                game.last = game.frame()
            elif current is None or game.frame() - game.last > 900:
                if game.frame() - game.last > 900:
                    game.shot("stuck.png")
                    raise RuntimeError(f"stuck in event {current} after {count} windows, {game.errors[:1]}")
                game.press({"rtrigger"})
        if current not in (None, 9999):  # the last one ended while its last window was shot
            finish(game, out, current, stamp)
    except Exception as e:
        if not isinstance(e, RuntimeError):
            traceback.print_exc()
        at = game.event if game and game.event not in (None, 9999) else events[0]
        faults[at] = f"{type(e).__name__}: {e}"
        rest = events[events.index(at) + 1:]
        if game:
            if isinstance(e, RuntimeError):  # the game stands somewhere; the emulator is well
                IDLE.put(game)
            else:
                game.close()
            game = None
        if rest:
            return [(n, faults.get(n)) for n in events[:events.index(at) + 1]] + play(rest, iso, out, answer, stamp, fill)
    if game:
        IDLE.put(game)
    return [(n, faults.get(n)) for n in events]


def finish(game, out, event, stamp):
    where = folder(out, event)
    game.write_draws(where / "draws.log")
    (where / "done").write_text(stamp[event], encoding="utf-8")


def shoot(game, where, n, whole=False):
    shot = Path(game.shot("now.png"))
    with Image.open(shot) as image:
        image = image.convert("RGB")
        image.crop(WINDOW).save(where / f"{n:03d}.png")
        if whole or n % 12 == 4:
            image.save(where / f"full_{n:03d}.png")
    game.draws.append(("SHOT", n))


def numbers():
    import scenes
    return [int(name[2:]) for name in scenes.events()]


def play_missing(iso, out, jobs, stamp):
    """Show the lines and choices that textcov.py counts as never drawn: each job takes its share of them through the
    events with the most of both. The game drops a text now and then before it draws it, so it goes round until all of
    them were drawn. -> whether some are left."""
    import textcov
    for old in out.glob("ev*"):
        shutil.rmtree(old)
    # events with choices give up their lines too, so they serve for both
    logs = {int(p.parent.name[2:]): p.stat().st_size + 5000 * len(list(p.parent.glob("full_*.png")))
            for p in (out.parent / "0").glob("ev*/draws.log")}
    hosts = sorted(logs, key=logs.get, reverse=True)
    for _ in range(4):
        entries, seen, _ = textcov.convert(textcov.LOGS)
        left = [e["id"] for e, groups in entries if e["id"] not in seen and set(groups) & {"dialogue", "choice"}]
        print(f"{len(left)} lines and choices to show", flush=True)
        if not left:
            return 0
        show(left, [n for n in hosts if not folder(out, n).exists()][:60 * jobs], iso, out, jobs, stamp)
    return 1


def show(left, hosts, iso, out, jobs, stamp):
    """Play the hosts with the strings `left` (ids) in the place of their own."""
    def share(n):
        fill, own, faults = filler.Fill("=dialogue,choice", set(left[n::jobs])), hosts[n::jobs], []
        while fill.rest() and own:
            faults += [f for f in play(own[:3], iso, out, 0, stamp, fill) if f[1]]
            own = own[3:]
        return faults

    with ThreadPoolExecutor(jobs) as ex:
        for faults in ex.map(share, range(min(jobs, len(left)))):
            for event, fault in faults:
                print(f"in ev{event:04d}: {fault}")
    while not IDLE.empty():
        IDLE.get().close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("event", nargs="*", type=int)
    ap.add_argument("--iso", default=str(EDITIONS["weiss"]["out"]))
    ap.add_argument("--answer", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--fill", action="store_true")
    a = ap.parse_args()
    out = a.out.resolve() / ("forced" if a.fill else str(a.answer))
    out.mkdir(parents=True, exist_ok=True)
    stamp = stamps(a.iso)
    if a.fill:
        warp.title_state(a.iso)
        sys.exit(play_missing(a.iso, out, a.jobs, stamp))
    wanted = a.event or numbers()
    todo = [n for n in wanted
            if not (done := folder(out, n) / "done").exists() or done.read_text(encoding="utf-8") != stamp[n]]
    warp.title_state(a.iso)
    groups = [todo[i:i + PER_BOOT] for i in range(0, len(todo), PER_BOOT)]
    bad = 0
    with ThreadPoolExecutor(a.jobs) as ex:
        for result in ex.map(lambda g: play(g, a.iso, out, a.answer, stamp), groups):
            for event, fault in result:
                if fault:
                    bad += 1
                    print(f"FAIL ev{event:04d}: {fault}", flush=True)
    while not IDLE.empty():
        IDLE.get().close()
    print(f"{len(wanted) - bad}/{len(wanted)} events played to the end ({len(wanted) - len(todo)} from before)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

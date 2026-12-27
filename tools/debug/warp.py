"""Debug tool: reach any screen or event from a cold boot, by swapping a script the game loads for our own Lua.

    python -X utf8 tools/debug/warp.py SCENE [ISO] [--out DIR] [--route-str "..."] [--shot-every N]
    python -X utf8 tools/debug/warp.py event:123 | LUA/GALLERY.LUA [--vars G:DATEID=40] ...

SCENE is a name from tools/debug/scenes.tsv, any event number, or any script path (work/names.tsv lists them).
How it works: the hook on luaL_loadbuffer sees every script the game loads. The boot picks New Game on the title menu
and, when LUA/NEWGAME.LUA loads (fresh game RAM), our source is written over it: it sets the RAM variables and starts
the target. The EBOOT carries Lua's compiler, so source works where bytecode did. scripts.log in DIR lists every load.
The ISO is never changed. regen.py runs the whole scene list."""
import argparse
import base64
import hashlib
import os
import shutil
import sys
import threading
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from editions import EDITIONS, ROOT  # noqa: E402
from skill import SCRIPTS  # noqa: E402

sys.path.append(SCRIPTS)
import psp  # noqa: E402

LOADBUFFER = 0x79768  # luaL_loadbuffer(L, buf, size, name): every script the game loads passes here
RUNERROR = 0x7FCD4  # luaG_runerror(L, fmt, ...): a script error, otherwise silent on screen
DRAW = 0xF4A8  # draws a text box, a1 = the box; its text is the cp932 string at box + 0x28
SPARE = 0x08400000  # 4 MB the PSP lends to games on request (sceKernelVolatileMem); this game never asks
TITLE_ROUTE ="2400 -;6 start;394 -"  # cold boot to the title menu, cursor on New Game
NEW_GAME = "6 circle"
HOOK = "LUA/NEWGAME.LUA"
SCENES = ROOT / "tools/debug/scenes.tsv"


def chunk_files():
    return {hashlib.md5(p.read_bytes()).hexdigest(): p.name for p in (ROOT / "work/unpacked").glob("*.luac")}


def scenes():
    """-> {name: (target, vars, route, script that must load)} from scenes.tsv."""
    rows = {}
    for line in SCENES.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, target, variables, route, *expect = line.split("\t")
            want = expect[0] if expect and expect[0] != "-" else script_path(target)
            rows[name] = (target, variables, route, want)
    return rows


def script_path(target):
    return f"LUA/EVENT/EVENT{int(target[6:]):04d}.LUA" if target.startswith("event:") else target


def source(target, variables="-"):
    """The Lua source that replaces LUA/NEWGAME.LUA (it has to fit in that chunk's 1421 bytes). A target "lua:CODE"
    runs CODE instead of a scene."""
    ram = {"G": "DBRAMNAMEGAME", "S": "DBRAMNAMESTAGE"}
    path = script_path(target)
    out = ['c=be.com', 'function y() c("LUA2","YIELD") end',
           'function w() while c("FILELIST","ISBUSY")==true do y() end end']
    items = [] if variables == "-" else [item.partition(":") for item in variables.split(",")]
    if items:  # short names: the chunk is small, and the game's Lua has no pairs()
        out += [f'{k}="{name}"' for k, name in ram.items()]
        out.append('function s(n,k,v) c("GAMECORE","RAMSET",n,k,v) end')
    for scope, _, kv in items:
        key, _, value = kv.partition("=")
        out.append(f's({scope},"{key}",{int(value)})')
    out += ['c("FILELIST","LOAD",4,"FONT/FONTSTORY2.BXI","CARD/SSIZE.BXI","DATABASE/DAYDATA.BXI") w()',
            'c("FILELIST","APPEND","STORY/SPOTCOMMON.BXI","COMPONENTS/MESSAGEWINDOW.BXI") w()',
            # LUA/SPOTBOOT.LUA loads this one; without it an event waits forever for its first sound effect
            'c("FILELIST","APPEND","SOUND/SE_BANK_STORY.BXI") w()']
    if path.startswith("lua:"):  # our own code in place of a scene: c(...) calls the engine, w() waits for its files
        out.append(path[4:])
    elif "/EVENT/" in path:  # as NEWGAME runs the prologue
        out.append(f'p="{path}" c("LUA2","DOFILE",p) while c("LUA2","ISBUSY",p)==true do y() end')
    else:
        out.append('c("FILELIST","LOADINGFILE","NOWLOADINGDATA/NOWLOADING1.BXI")')
        out.append(f'c("LUA2","DOSTAGE","{path}")')
    out.append("while true do y() end")
    return "\n".join(out).encode("cp932")


def shown(text):
    """Drawn bytes as one line of a draws log."""
    return text.decode("cp932", "backslashreplace").replace("\n", "\\n")


class Game(psp.Run):
    """psp.Run with the loader hooked: `swaps` is {script name: bytes to load instead}, each used once."""

    def __init__(self, iso, out, swaps=(), state=None, sav=None, limit=180):
        out = str(out)
        ms = os.path.abspath(os.path.join(out, "memstick"))
        shutil.rmtree(ms, ignore_errors=True)
        for old in Path(out).glob("f*.png"):  # an earlier run's shots would mix into the sheet
            old.unlink()
        if sav:
            psp.seed_saves(ms, sav)
        super().__init__(psp.find_emu(None), str(iso), out, state, memstick=ms)
        # a warp with missing state can leave the game spinning on bad reads, logging forever: kill after `limit` s
        self.watchdog = threading.Timer(limit, self.p.kill)
        self.watchdog.daemon = True
        self.watchdog.start()
        self.ws.s.settimeout(limit)  # one long run_to on a busy machine passes the default 30 s
        self.swaps = dict(swaps)
        self.loaded = []  # script names, in load order
        self.files = chunk_files()
        self.log_path = Path(out) / "scripts.log"
        self.log_path.write_text("", encoding="utf-8")
        self.module = next(m["address"] for m in self.ws.call("hle.module.list")["modules"]
                           if m["address"] >= 0x08800000)
        for address in (LOADBUFFER, RUNERROR):
            self.ws.call("cpu.breakpoint.add", address=self.module + address)
        self.errors = []
        self.draws = []
        self.halt = False
        self.seen = None

    def restart(self, out, swaps, state, limit=300):
        """Go back to `state` (title_state()) in the same emulator for another run, so it keeps its emulator slot."""
        self.watchdog.cancel()
        self.watchdog = threading.Timer(limit, self.p.kill)
        self.watchdog.daemon = True
        self.watchdog.start()
        if not self.ws.call("cpu.status")["stepping"]:
            self.ws.call("cpu.stepping")
        self.press({})
        shutil.rmtree(Path(self.ms) / "PSP/SAVEDATA", ignore_errors=True)  # what the last run saved
        self.ws.call("game.state.load", path=os.path.abspath(state), wait=True)
        self.base = self.ws.call("cpu.status")["us"]
        self.out = str(out)
        os.makedirs(self.out, exist_ok=True)
        self.log_path = Path(out) / "scripts.log"
        self.log_path.write_text("", encoding="utf-8")
        self.swaps, self.loaded, self.errors, self.draws = dict(swaps), [], [], []
        self.halt, self.seen = False, None

    watchdog = None

    def close(self):
        if self.watchdog:  # none yet when the emulator didn't start: psp.Game closes itself then
            self.watchdog.cancel()
        super().close()

    def reg(self, name):
        return self.ws.call("cpu.getReg", name=name)["uintValue"]

    def cstr(self, addr):
        return self.ws.mem(addr, 96).split(b"\0")[0].decode("cp932", "replace")

    def on_load(self):
        buf, size, name = self.reg("a1"), self.reg("a2"), self.cstr(self.reg("a3"))
        chunk = self.ws.mem(buf, size)
        self.loaded.append(name)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(f"{self.frame()} {name} {size} {self.files.get(hashlib.md5(chunk).hexdigest(), '?')}\n")
        new = self.swaps.pop(name, None)
        if new is not None:
            if len(new) > size:  # no room over the chunk: hand the loader a buffer in memory the game never uses
                buf = SPARE
                self.ws.call("cpu.setReg", name="a1", value=buf)
            self.ws.call("memory.write", address=buf, base64=base64.b64encode(new).decode())
            self.ws.call("cpu.setReg", name="a2", value=len(new))

    def on_error(self):
        message = self.cstr(self.reg("a1"))
        for name in ("a2", "a3", "t0", "t1"):  # fill the %s of "attempt to %s %s '%s' (a %s value)"
            if "%s" in message:
                message = message.replace("%s", self.cstr(self.reg(name)), 1)
        self.errors.append(message)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(f"{self.frame()} LUAERROR {message}\n")

    def other_stop(self, pc):
        """A breakpoint that isn't the loader's: heapcheck.py sets some, log_draws() one."""
        if pc == DRAW:
            text = self.string(self.word(self.reg("a1") + 0x28))
            self.draws.append((self.frame(), text))
            self.drew(text)

    def drew(self, text):
        """The game is about to draw `text` (bytes) into a text box; playevents.py reacts to it."""

    def log_draws(self):
        """Keep every text the game draws from now on in self.draws, as (frame, bytes)."""
        self.ws.call("cpu.breakpoint.add", address=self.module + DRAW)

    def write_draws(self, path):
        """One line a text: frame, TAB, the text as shown() writes it. tools/textcov.py reads these logs."""
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for frame, text in self.draws:
                f.write(f"{frame}\t{text if isinstance(text, int) else shown(text)}\n")

    def word(self, address):
        return int.from_bytes(self.ws.mem(address, 4), "little")

    def string(self, address):
        """The NUL-terminated bytes at an address."""
        out = b""
        while b"\0" not in out:
            out += self.ws.mem(address + len(out), 512)
        return out[:out.index(b"\0")]

    def run_to(self, f):
        """Like psp.Run.run_to, but serve the loader breakpoint on the way."""
        target = self.base + round(f * psp.FRAME_US)
        while True:
            st = self.ws.call("cpu.status")
            if st["stepping"] and st["ticks"] != self.seen:
                hook = {self.module + LOADBUFFER: self.on_load, self.module + RUNERROR: self.on_error}.get(st["pc"])
                if hook:
                    self.seen = st["ticks"]
                    hook()
                else:
                    self.seen = st["ticks"]
                    self.other_stop(st["pc"] - self.module)
                    if self.halt:  # a hook wants the caller to act now: stop short of the target
                        self.halt = False
                        return
            if st["us"] >= target - 100:
                return
            if st["stepping"]:
                self.ws.call("cpu.runUntilTime", us=target)
            self.wait_stop(target)

    def play(self, route, shot_every=0, start=0):
        """Play a route from frame `start`; -> the frame it ends on."""
        steps = psp.parse_route(route)
        frames = sum(n for n, _ in steps)
        shots = set(range(shot_every, frames + 1, shot_every)) if shot_every else set()
        for f, shoot, keys in psp.plan(steps, frames, shots):
            self.run_to(start + f)
            if shoot:
                self.shot(f"f{start + f:06d}.png")
            self.press(keys)
        return start + frames


def title_state(iso):
    """A save state of this very ISO on its title menu, cold-booted once per build: warps then skip 2,800 frames.
    regen.py doesn't use it: its scenes are cold boots."""
    stat = os.stat(iso)
    state = ROOT / f"work/states/title/{Path(iso).stem}_{stat.st_size:x}_{stat.st_mtime_ns:x}.ppst"
    if not state.is_file():
        game = Game(iso, ROOT / "work/qa/warp/_title")
        try:
            game.play(TITLE_ROUTE)
            part = state.with_suffix(f".{os.getpid()}")
            game.save_state(str(part))
            for old in state.parent.glob(f"{Path(iso).stem}_*.ppst"):  # states of earlier builds: useless now
                old.unlink()
            part.replace(state)
        finally:
            game.close()
    return str(state)


def warp(game, route, shot_every=0, start=0):
    """From the title menu (frame `start`): pick New Game, then play `route` in the warped-to scene."""
    frame = game.play(NEW_GAME, 0, start)
    return game.play(route, shot_every, frame)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("iso", nargs="?", default=str(EDITIONS["weiss"]["out"]))
    ap.add_argument("--out", default="work/qa/warp/one")
    ap.add_argument("--vars")
    ap.add_argument("--route-str")
    ap.add_argument("--shot-every", type=int, default=150)
    a = ap.parse_args()
    target, variables, route = scenes().get(a.scene, (a.scene, "-", "900 -"))[:3]
    swaps = {} if target == "-" else {HOOK: source(target, a.vars or variables)}
    game = Game(a.iso, a.out, swaps, state=title_state(a.iso))
    try:
        frame = warp(game, a.route_str or route, a.shot_every)
        game.shot("final.png")
    finally:
        game.close()
    print(frame, "frames;", "loaded", ", ".join(game.loaded[-6:]))


if __name__ == "__main__":
    main()

"""Find what overruns a buffer: walk the game allocator's block list along a scene's route (docs/re/text.md, Name slots).

    python -X utf8 tools/debug/heapcheck.py ISO SCENE [ROUTE] [--step 20] [--from 900]

SCENE is a scenes.tsv name; ROUTE replaces its route. From frame --from on, the list is walked every STEP frames; the
step where it breaks, or where the game dies, is replayed with the list walked at every allocation, then once more
with a write breakpoint on the broken block, to print the code that wrote it and its callers. Exit 1 on a break."""
import argparse
import struct
import sys

import warp
from editions import ROOT

ALLOC = 0x30368  # takes the heap in a0
HEAP = 0x30A30  # lui/addiu of the pointer to the heaps; the main one is at +0x60


class Broken(Exception):
    pass


STOPS = Broken, OSError, EOFError  # the emulator closes its socket when the game crashes


class Game(warp.Game):
    each, watching, blocks = False, None, ()

    def heap(self):
        hi, lo = struct.unpack("<2I", self.ws.mem(self.module + HEAP, 8))
        lo = (lo & 0xFFFF) - ((lo & 0x8000) << 1)
        return struct.unpack("<I", self.ws.mem(((hi & 0xFFFF) << 16) + lo + 0x60, 4))[0]

    def walk(self):
        """-> the first block whose link is broken, or None. self.blocks: every block up to it."""
        heap = self.heap()
        lo = heap & ~0xFFFF
        ram = self.ws.mem(lo, 0x300000)
        node, self.blocks = struct.unpack_from("<I", ram, heap - lo)[0], []
        while node:
            if not lo <= node < lo + len(ram) - 16 or node % 4:
                return self.blocks[-1]
            self.blocks.append(node)
            node = struct.unpack_from("<I", ram, node - lo + 4)[0]
        return None

    def other_stop(self, pc):
        if pc == ALLOC and self.each:
            if self.walk():
                raise Broken
        elif self.watching:
            stack = struct.unpack("<96I", self.ws.mem(self.reg("sp"), 384))
            code = [hex(w - self.module) for w in stack if self.module + 0x100 < w < self.module + 0x110000]
            print(f"  written at {pc:#x} by", *code[:10])


def split(route, at):
    """The route up to frame `at`, and from there on."""
    before, after, frame = [], [], 0
    for step in route:
        n, keys = step
        cut = min(max(at - frame, 0), n)
        before += [(cut, keys)] * (cut > 0)
        after += [(n - cut, keys)] * (n > cut)
        frame += n
    return before, after


def text(route):
    return ";".join(f"{n} {keys}" for n, keys in route)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("iso")
    ap.add_argument("scene")
    ap.add_argument("route", nargs="?")
    ap.add_argument("--step", type=int, default=20)
    ap.add_argument("--from", type=int, default=900, dest="first")
    a = ap.parse_args()
    scene, variables, route = warp.scenes()[a.scene][:3]
    route = [(n, "+".join(sorted(keys)) or "-") for n, keys in
             warp.psp.parse_route(warp.NEW_GAME + ";" + (a.route or route))]
    total = sum(n for n, _ in route)

    def start():
        return Game(a.iso, ROOT / "work/qa/heapcheck", {warp.HOOK: warp.source(scene, variables)},
                    state=warp.title_state(a.iso), limit=150)

    def replay(good, arm):
        """Play to frame `good`, arm, and one step further; -> the blocks up to the broken one, or ()."""
        game = start()
        try:
            before, after = split(route, good)
            game.play(text(before))
            arm(game)
            game.play(text(split(after, a.step)[0]), 0, good)
        except STOPS:
            pass
        finally:
            game.close()
        return game.blocks

    game, good, broken = start(), 0, None
    try:
        stops = [min(a.first, total), *range(a.first + a.step, total, a.step), total]
        for at in dict.fromkeys(stops):
            game.play(text(split(split(route, at)[0], good)[1]), 0, good)
            if game.walk():
                raise Broken
            good = at
    except STOPS as e:
        broken = "the block list broke" if isinstance(e, Broken) else "the game died"
    finally:
        game.close()
    if not broken:
        print(f"{a.scene}: all {len(game.blocks)} blocks intact at frame {total}")
        return 0
    print(f"{a.scene}: {broken} after frame {good}; loaded", ", ".join(game.loaded[-3:]))

    def every_allocation(game):
        game.each = True
        game.ws.call("cpu.breakpoint.add", address=game.module + ALLOC)

    blocks = replay(good, every_allocation)
    if len(blocks) < 2:
        return 1
    block = blocks[-1]
    print(f"  block {block:#x} overwritten; the one before it starts at {blocks[-2]:#x}")

    def watch(game):
        game.watching = block
        game.ws.call("memory.breakpoint.add", address=block + 4, size=4, write=True, read=False, change=True,
                     enabled=True)

    replay(good, watch)
    return 1


if __name__ == "__main__":
    sys.exit(main())

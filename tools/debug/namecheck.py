"""Prove in a real fight that card effects find cards by their Japanese names while English ones are drawn.

    python -X utf8 tools/debug/namecheck.py [--needle 凛 ...] [--shots]        (about a minute)

Runs the scene `freefight` on the original and on the English Weiss ISO, side by side. A script of the fight is swapped
for one that makes the searches a card effect makes, on both sides of the field. Breakpoints log each name the game looks
in (0x1c770, called from the search by name at 0x65f98), each name stored for a card (ebootw.HIDDEN_NAME) and each
name handed on to be drawn (ebootw.DRAWN_NAME). The decks are shuffled, so the two runs look in different cards: exit 1
unless both look only in Japanese names of the card table, and the names the English build draws are the English ones."""
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor

import warp
from editions import EDITIONS, ROOT

sys.path.append(str(ROOT / "tools"))
import eboot  # noqa: E402
import ebootw  # noqa: E402

FIND, SEARCHED = 0x1C770, 0x65FA0  # find(-, name, piece, from); the return address in the search by name
RECORDS, NUMBERS = 0x14C108, 0x14B4D0
TURN = "LUA/BATTLEFIELD/COMPONENTS/BATTLETURN.LUA"  # runs when a turn begins: the decks are dealt
PLACES = 1, 2, 4, 9  # the parts of the field the scripts search by name; an unknown number reads bad memory


class Game(warp.Game):
    def __init__(self, iso, out, swaps, english):
        super().__init__(iso, out, swaps, state=warp.title_state(iso))
        self.looked, self.drawn, self.stored = [], [], []
        for address in (FIND, *((ebootw.DRAWN_NAME, ebootw.HIDDEN_NAME) if english else ())):
            self.ws.call("cpu.breakpoint.add", address=self.module + address)

    def word(self, address, size=4):
        return int.from_bytes(self.ws.mem(address, size), "little")

    def other_stop(self, pc):
        if pc == FIND and self.reg("ra") == self.module + SEARCHED:
            self.looked.append((self.cstr(self.reg("a2")), self.cstr(self.reg("a1"))))
        elif pc == ebootw.DRAWN_NAME:
            number = self.word(self.word(self.reg("a0") + 12) * 2 + self.module + NUMBERS, 2)
            self.drawn.append(self.cstr(self.word(self.module + RECORDS + 60 * number + 8)))
        elif pc == ebootw.HIDDEN_NAME:
            self.stored.append(self.cstr(self.reg("a1")))


def searches(needles):
    """The swapped script: search the field by a piece of the name (kind 2), as TEXTEFFECT0245 does."""
    head = 'function s(z,n,p) be.com("WSBATTLEFIELD","EXTRACTION",0,z,2,n,true,p) end\n'  # the chunk is small
    return (head + "\n".join(f's({place},"{n}","{side}")' for n in needles for place in PLACES
                             for side in ("PLAYER", "RIVAL"))).encode("cp932")


def run(name, iso, needles, shots):
    target, variables, route = warp.scenes()["freefight"][:3]
    swaps = {warp.HOOK: warp.source(target, variables), TURN: searches(needles)}
    game = Game(str(iso), ROOT / f"work/qa/namecheck/{name}", swaps, name == "english")
    try:
        warp.warp(game, route + ";6 square;300 -;6 circle;900 -", 150 if shots else 0)  # keep the hand: turn 1 begins
        game.shot("final.png")
    finally:
        game.close()
    return game


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--needle", action="append")
    ap.add_argument("--shots", action="store_true")
    a = ap.parse_args()
    needles = a.needle or ["フェイト", "なのは", "凛"]
    weiss = EDITIONS["weiss"]
    elf = eboot.Elf(eboot.load("weiss"))
    japanese = {elf.cstr(fields[2]).decode("cp932") for _, fields in eboot.cards(elf, elf.refs())}
    with ThreadPoolExecutor(2) as ex:
        old, new = ex.map(lambda job: run(*job, needles, a.shots), [("original", weiss["rom"]), ("english", weiss["out"])])
    for label, game in (("original", old), ("english", new)):
        names = {n for _, n in game.looked}
        print(f"{label}: {len(game.looked)} names looked in, {len(names)} different, not Japanese: {sorted(names - japanese)}")
        print("  found:", sorted({pair for pair in game.looked if pair[0] in pair[1]})[:12], "errors:", game.errors)
    foreign = {n for n in new.drawn if any(ord(c) > 0x2FF for c in n)}
    print(f"english: {len(new.stored)} names stored, {len(new.drawn)} drawn, not English: {sorted(foreign)}; "
          f"drawn: {sorted(set(new.drawn))[:6]}")
    good = (all(g.looked and {n for _, n in g.looked} <= japanese and any(p in n for p, n in g.looked) and not g.errors
                for g in (old, new)) and new.stored and new.drawn and not foreign)
    print("ok" if good else "FAIL")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())

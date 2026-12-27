"""Show every string of a text group on a screen that shows one: the part of tour.py behind the words "=GROUP,GROUP".

Whenever the game puts a string of one of these groups into a text box, the emulator hands it the next string of the
group instead (a colour code in front stays). Box, font, wrapping and drawing are the game's; only which string it is,
is not. The words after "=..." are played over and over until every string has been shown."""
import base64
import functools
import re

import warp

import fit  # tools/ is on sys.path via warp
import insert
import textcodec

ASSIGN = 0x31BAC  # String::assign(this, cp932 text): text boxes, and everything else that keeps a string
BUFFER, SLOT, SLOTS = warp.SPARE + 0x100000, 0x1000, 64  # the strings handed over, the last SLOTS of them
COLOURS = "鹽".encode("cp932"), "鸛".encode("cp932")  # 2 bytes in front of a text; messages always have one
BREAK = "§".encode("cp932"), b"\n"  # a line break in the tables, and what some scripts make of it before they draw
SPACE = "　".encode("cp932")
IDLE = 6 # steps, in at least two rounds, without a new string: the screen can't show the rest


@functools.cache
def names():
    """[(name tag, what the scripts make of it before they draw)]: the player's names are glyph codes of their own."""
    return [*((textcodec.encode(tag), glyph.encode("cp932")) for tag, glyph in (
                ("{given}", "麩"), ("{family}", "麥"), ("{p2}", "麩"), ("{p1}", "麥"))),
            *((textcodec.encode(tag), textcodec.encode(options[0])) for tag, options in fit.game_names().items())]


def pages(group):
    """{text as the game draws it, one per page: id} of a group's strings."""
    table, out = fit.budgets(), {}
    for e, g in fit.strings():
        if g == group and e.get("en"):
            raw = textcodec.encode(insert.drawable(fit.wrapped(e, table)))
            for tag, name in names():
                raw = raw.replace(tag, name)
            for page in raw.split("＃".encode("cp932")):
                if page:
                    out.setdefault(page, e["id"])
    return out


class Fill:
    """What is still to be shown of the groups of a word "=GROUP,GROUP": all, or the strings with an id in `only`."""

    def __init__(self, word, only=None):
        table = {g: pages(g) for g in word.lstrip("=").split(",")}
        self.group = {page: g for g, all_pages in table.items() for page in all_pages}
        self.left = {g: [page for page, i in all_pages.items() if only is None or i in only]
                     for g, all_pages in table.items()}
        parts = [page for page, g in self.group.items() if g not in ("dialogue", "choice")]  # a message is always whole
        parts = b"|".join(map(re.escape, sorted(parts, key=len, reverse=True))) or b"(?!)"
        self.piece = re.compile(b"(%s)( {0,2})" % parts)
        self.shown = 0

    def next(self, text):
        """The bytes to draw instead of `text`, or None to leave it."""
        colour = text[:2] if text[:2] in COLOURS else b""
        rows = text[len(colour):].replace(*BREAK[::-1]).split(BREAK[0])
        # some boxes get other rows joined on, behind the string or (a deck's name) in front of it
        for first, last in ((a, b) for a in range(len(rows)) for b in range(len(rows), a, -1)):
            page = BREAK[0].join(rows[first:last])
            space = SPACE if page.startswith(SPACE) and page not in self.group else b""  # some scripts put one in front
            group = self.group.get(page[len(space):])
            if group and (last - first == len(rows) or group not in ("dialogue", "choice")):  # a message is always whole
                break
        else:
            new = self.joined(text[len(colour):])
            return new and colour + new
        if not self.left[group]:
            return None
        self.shown += 1
        new = BREAK[0].join([*rows[:first], space + self.left[group].pop(0), *rows[last:]])
        return colour + (new.replace(*BREAK) if BREAK[1] in text else new)

    def joined(self, text):
        """For a text the game joins from strings of the groups in one row (an opponent's name, the key hints): the next
        one for each of them."""
        out, at = [], 0
        while at < len(text):
            part = self.piece.match(text, at)
            if not part:
                return None
            out.append(part.groups())
            at = part.end()
        if not any(self.left[self.group[page]] for page, _ in out):
            return None
        self.shown += 1
        return b"".join((left.pop(0) if (left := self.left[self.group[page]]) else page) + gap for page, gap in out)

    def rest(self):
        return sum(map(len, self.left.values()))

    def missing(self):
        return ", ".join(f"{len(pages)} of {g}" for g, pages in self.left.items() if pages)


class Game(warp.Game):
    """warp.Game with a Fill."""
    fill, handed = None, 0
    resting = False  # leave the game's own strings for a while
    swapped = {}

    def start_fill(self, fill):
        self.fill, self.swapped, self.resting = fill, {}, False
        self.ws.call("cpu.breakpoint.add", address=self.module + ASSIGN)

    def stop_fill(self):
        if self.fill:
            self.ws.call("cpu.breakpoint.remove", address=self.module + ASSIGN)
        self.fill = None

    def other_stop(self, pc):
        if pc != ASSIGN:
            return super().other_stop(pc)
        text = self.string(self.reg("a1"))
        new = self.fill and not self.resting and self.fill.next(text)
        if new:
            at = BUFFER + self.handed % SLOTS * SLOT
            self.handed += 1
            self.ws.call("memory.write", address=at, base64=base64.b64encode(new + b"\0").decode())
            self.ws.call("cpu.setReg", name="a1", value=at)
            self.swapped.setdefault(text, []).append(new)

    def drew(self, text):
        """The box still names the game's own string: log the one that went in."""
        if self.swapped.get(text):
            self.draws[-1] = (self.draws[-1][0], self.swapped[text].pop(0))


def run(game, frame, fill, steps):
    """Fill the screen's boxes and take the steps, each step(frame) -> frame, over and over until all is shown.
    RuntimeError when nothing new comes up any more: the caller can start over with the same Fill."""
    game.start_fill(fill)
    idle = 0
    try:
        while fill.rest():
            before = fill.shown
            for step in steps:
                frame = step(frame)
                if not fill.rest():
                    break
            idle = 0 if fill.shown > before else idle + 1
            if idle >= 2 and idle * len(steps) >= IDLE:
                raise RuntimeError(f"never shown: {fill.missing()}")
    finally:
        game.stop_fill()

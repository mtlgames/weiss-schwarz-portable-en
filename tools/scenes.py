"""The order a scene plays in, with its choices and conditions, read from the event's Lua code (docs/re/text.md).

    python -X utf8 tools/scenes.py ev0339 ...    a scene as the story pass shows it, Japanese only

flow(chunk) -> a list of
    ("line", speaker bytes, text bytes)     a message window
    ("choice", [label bytes, ...])          the player picks one
    ("branch", [(condition, flow), ...])    only one of these plays; the condition "else" is the last resort
The event scripts are compiled from plain if / elseif / else blocks without loops around text, so the forward jumps give
the blocks back exactly."""
import re
import struct
import sys

import luac
import luadis

SHOW, CHOICE = "funcTalkWindowSet", "funcMessageChoice"
NO_NAME = "麩".encode("cp932")  # the hero's speaker name: a window without a name plate
TESTS = {"EQ": ("==", "~="), "LT": ("<", ">="), "LE": ("<=", ">")}


def _decode(f):
    out = []
    for (w,) in struct.iter_unpack("<I", f["code"]):
        out.append((luadis.OPS[w & 63], w >> 6 & 255, w >> 23, w >> 14 & 511, w >> 14))
    return out  # (name, a, b, c, bx)


def _const(f, i):
    t, v = f["const"][i]
    return struct.unpack("<d", v)[0] if t == 3 else bool(v[0]) if t == 1 else v


class _Reader:
    def __init__(self, f):
        self.f, self.code = f, _decode(f)
        self.reg, self.globals = {}, {}
        self.tables, self.labels = {}, []

    def rk(self, x):
        return _const(self.f, x - 256) if x >= 256 else self.reg.get(x)

    def shown(self, value):
        """A value in a condition."""
        if isinstance(value, float):
            return str(int(value)) if value == int(value) else str(value)
        if isinstance(value, bytes):
            return value.decode("cp932", "replace")
        if isinstance(value, tuple) and value[0] == "global":
            return value[1]
        return value[1] if isinstance(value, tuple) and value[0] == "result" else str(value)

    def step(self, pc, out):
        """One instruction outside the control flow."""
        op, a, b, c, bx = self.code[pc]
        reg = self.reg
        if op == "LOADK":
            reg[a] = _const(self.f, bx)
        elif op == "LOADBOOL":
            reg[a] = bool(b)
        elif op == "LOADNIL":
            reg.update(dict.fromkeys(range(a, b + 1)))
        elif op == "MOVE":
            reg[a] = reg.get(b)
        elif op == "GETGLOBAL":
            name = _const(self.f, bx).decode("latin1")
            value = self.globals.get(name)
            reg[a] = value if isinstance(value, (dict, float)) else ("global", name)
        elif op == "SETGLOBAL":
            name = _const(self.f, bx).decode("latin1")
            value = reg.get(a)
            self.globals[name] = value if isinstance(value, dict) else None
        elif op == "NEWTABLE":
            reg[a] = {}
        elif op == "SETTABLE" and isinstance(reg.get(a), dict):
            reg[a][self.rk(b)] = self.rk(c)
        elif op == "GETTABLE":
            base, key = reg.get(b), self.rk(c)
            hashable = isinstance(key, (bytes, float, bool))
            reg[a] = base.get(key) if isinstance(base, dict) and hashable else ("global", f"{self.shown(base)}.{self.shown(key)}")
        elif op == "SETLIST" and isinstance(reg.get(a), dict):
            for n in range(1, (b or 50) + 1):
                reg[a][float((c - 1) * 50 + n)] = reg.get(a + n)
        elif op in ("CALL", "TAILCALL"):
            fn, args = reg.get(a), [reg.get(r) for r in range(a + 1, a + b)]
            self.call(fn[1] if isinstance(fn, tuple) else None, args, out)
            reg[a] = ("result", " ".join(self.shown(x) for x in args) or "a call")
        elif op in ("CONCAT", "CLOSURE", "GETUPVAL", "NOT", "LEN", "UNM", "ADD", "SUB", "MUL", "DIV", "MOD", "POW", "SELF"):
            reg[a] = ("result", op.lower())

    def call(self, name, args, out):
        if name == SHOW and len(args) > 1:
            table = self.globals.get("voicedata")
            message = table.get(args[1]) if isinstance(table, dict) and isinstance(args[1], float) else None
            if isinstance(message, dict) and message.get(b"messagetext"):
                out.append(("line", message.get(b"messagename") or b"", message[b"messagetext"]))
        elif name == CHOICE:
            self.labels = [x for x in args if isinstance(x, bytes)]
            out.append(("choice", self.labels))

    def condition(self, pc):
        """What must hold for the code right after the test at `pc` and its jump."""
        op, a, b, c, _ = self.code[pc]
        if op == "TEST":
            return f"{self.shown(self.reg.get(a))} is {'false' if c else 'true'}"
        left, right = self.rk(b), self.rk(c)
        if left == ("global", "choiceanswer") and isinstance(right, float) and 1 <= right <= len(self.labels) and not a:
            return f"answer {int(right)}: {self.labels[int(right) - 1].decode('cp932')}"
        return f"{self.shown(left)} {TESTS[op][a]} {self.shown(right)}"

    def block(self, pc, end, after=None):
        """The flow of [pc, end); `after`: where a jump at the very end of the block goes to, past its else part."""
        out = []
        while pc < end:
            op, a, b, c, bx = self.code[pc]
            jump = self.code[pc + 1] if op in ("EQ", "LT", "LE", "TEST") and pc + 1 < end else None
            if jump and jump[0] == "JMP" and pc + 2 < pc + 2 + jump[4] - 131071 <= end:
                stop = pc + 2 + jump[4] - 131071
                pc = self.branch(pc, stop, end, out)
                continue
            self.step(pc, out)
            pc += 1
        return out

    def branch(self, pc, stop, end, out):
        """An if whose body is [pc + 2, stop); -> the pc after its last else part."""
        cases, condition = [], self.condition(pc)
        last = self.code[stop - 1]
        target = stop + last[4] - 131071 if last[0] == "JMP" and stop - 1 > pc + 1 else None
        labels = self.labels
        if target is None or not stop < target <= end:
            cases.append((condition, self.block(pc + 2, stop)))
            stop_all = stop
        else:
            cases.append((condition, self.block(pc + 2, stop - 1)))
            self.labels = labels
            rest = self.block(stop, target)
            nested = rest[0] if len(rest) == 1 and rest[0][0] == "branch" else None
            cases += nested[1] if nested else [("else", rest)]
            stop_all = target
        self.labels = labels
        cases = [(name, flow) for name, flow in cases if flow]
        if cases:
            out.append(("branch", cases))
        return stop_all


def flow(chunk):
    f = luac.parse(chunk)
    return _Reader(f).block(0, len(f["code"]) // 4)


def rows(items, depth=0):
    """The flow as (depth, kind, ...) rows: "line", "choice", "case" and "join" after a branch's last case."""
    for item in items:
        if item[0] == "branch":
            for name, body in item[1]:
                yield depth, "case", name
                yield from rows(body, depth + 1)
            yield depth, "join"
        else:
            yield depth, *item


def events():
    """{script file stem such as ev0339: [Lua chunk, ...]} of the game's event scripts."""
    import extract
    files, names = extract.load()
    out = {}
    for h, name in sorted(names.items(), key=lambda e: e[1]):
        if m := re.fullmatch(r"LUA/EVENT/EVENT(\d+)\.LUA", name):
            out.setdefault(f"ev{int(m[1]):04d}", []).append(files[h][0])
    return out


def main(argv):
    if not argv:
        sys.exit(__doc__)
    chunks = events()
    for name in argv:
        for depth, kind, *rest in (row for chunk in chunks[name] for row in rows(flow(chunk))):
            shown = [r if isinstance(r, str) else r.decode("cp932") if isinstance(r, bytes)
                     else " / ".join(x.decode("cp932") for x in r) for r in rest]
            print("    " * depth + kind, *shown, sep=" | ")


if __name__ == "__main__":
    main(sys.argv[1:])

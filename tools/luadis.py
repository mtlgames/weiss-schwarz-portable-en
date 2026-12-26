"""Disassemble a Lua 5.1 chunk (luac.py parses it): python -X utf8 tools/luadis.py FILE.luac [...]

One line per instruction with constants resolved; nested functions follow their parent."""
import struct
import sys

import luac

OPS = """MOVE LOADK LOADBOOL LOADNIL GETUPVAL GETGLOBAL GETTABLE SETGLOBAL SETUPVAL SETTABLE NEWTABLE SELF ADD SUB MUL
DIV MOD POW UNM NOT LEN CONCAT JMP EQ LT LE TEST TESTSET CALL TAILCALL RETURN FORLOOP FORPREP TFORLOOP SETLIST CLOSE
CLOSURE VARARG""".split()
ABX = {"LOADK", "GETGLOBAL", "SETGLOBAL", "CLOSURE"}


def const(f, i):
    t, v = f["const"][i]
    if t == 4:
        return repr(v.decode("cp932", "replace"))
    if t == 3:
        n = struct.unpack("<d", v)[0]
        return str(int(n)) if n == int(n) else str(n)
    return "nil" if t == 0 else str(bool(v[0]))


def rk(f, x):
    return const(f, x - 256) if x >= 256 else f"r{x}"


def lines(f, name="main"):
    yield f"== {name}"
    for pc, (ins,) in enumerate(struct.iter_unpack("<I", f["code"])):
        op, a = OPS[ins & 63], ins >> 6 & 255
        c, b, bx = ins >> 14 & 511, ins >> 23, ins >> 14
        if op in ABX:
            arg = f"{a} {bx if op == 'CLOSURE' else const(f, bx)}"
        elif op in ("JMP", "FORLOOP", "FORPREP"):
            arg = f"{a} -> {pc + 1 + bx - 131071}"
        elif op in ("GETTABLE", "SELF"):
            arg = f"{a} r{b} {rk(f, c)}"
        elif op in ("SETTABLE", "ADD", "SUB", "MUL", "DIV", "MOD", "POW", "EQ", "LT", "LE"):
            arg = f"{a} {rk(f, b)} {rk(f, c)}"
        else:
            arg = f"{a} {b} {c}"
        yield f"{pc:5} {op:9} {arg}"
    for i, p in enumerate(f["protos"]):
        yield from lines(p, f"{name}.{i}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for path in sys.argv[1:]:
        with open(path, "rb") as fh:
            print(f"#### {path}")
            print("\n".join(lines(luac.parse(fh.read()))))

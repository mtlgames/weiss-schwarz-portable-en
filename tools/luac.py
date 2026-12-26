"""Lua 5.1 bytecode (little-endian, 32-bit int/size_t/instruction, double numbers): parse and dump.

dump(parse(chunk)) == chunk; string constants can be replaced in between, at any length."""
import struct

HEADER = b"\x1bLuaQ\x00\x01\x04\x04\x04\x08\x00"


class _Reader:
    def __init__(self, data):
        self.d, self.p = data, 0

    def raw(self, n):
        b = self.d[self.p:self.p + n]
        if len(b) != n:
            raise ValueError("truncated chunk")
        self.p += n
        return b

    def int(self):
        return struct.unpack("<I", self.raw(4))[0]

    def string(self):
        """bytes without the trailing NUL, or None for the empty marker (size 0)."""
        n = self.int()
        return self.raw(n)[:-1] if n else None

    def function(self):
        f = {"source": self.string(), "head": self.raw(12)}  # linedefined, lastline, 4 counts
        f["code"] = self.raw(4 * self.int())
        const = []
        for _ in range(self.int()):
            t = self.raw(1)[0]
            if t == 0:
                const.append((t, None))
            elif t == 1:
                const.append((t, self.raw(1)))
            elif t == 3:
                const.append((t, self.raw(8)))
            elif t == 4:
                const.append((t, self.string()))
            else:
                raise ValueError(f"constant type {t} at {self.p - 1}")
        f["const"] = const
        f["protos"] = [self.function() for _ in range(self.int())]
        f["lines"] = self.raw(4 * self.int())
        f["locals"] = [(self.string(), self.raw(8)) for _ in range(self.int())]
        f["upvalues"] = [self.string() for _ in range(self.int())]
        return f


def parse(data):
    if not data.startswith(HEADER):
        raise ValueError("not a Lua 5.1 chunk of the expected build")
    r = _Reader(data)
    r.raw(len(HEADER))
    f = r.function()
    f["tail"] = data[r.p:]
    return f


def _string(s):
    return struct.pack("<I", 0) if s is None else struct.pack("<I", len(s) + 1) + s + b"\0"


def _function(f):
    out = [_string(f["source"]), f["head"], struct.pack("<I", len(f["code"]) // 4), f["code"],
           struct.pack("<I", len(f["const"]))]
    for t, v in f["const"]:
        out.append(bytes([t]))
        out.append(b"" if t == 0 else _string(v) if t == 4 else v)
    out.append(struct.pack("<I", len(f["protos"])))
    out += [_function(p) for p in f["protos"]]
    out += [struct.pack("<I", len(f["lines"]) // 4), f["lines"], struct.pack("<I", len(f["locals"]))]
    out += [_string(n) + rest for n, rest in f["locals"]]
    out.append(struct.pack("<I", len(f["upvalues"])))
    out += [_string(n) for n in f["upvalues"]]
    return b"".join(out)


def dump(f):
    return HEADER + _function(f) + f.get("tail", b"")


def functions(f):
    yield f
    for p in f["protos"]:
        yield from functions(p)

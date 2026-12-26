"""Which text box each string is drawn in, read from the game's own data (docs/re/text.md, Boxes).

    python -X utf8 tools/fontboxes.py            boxes with their size, screens and how many strings land in each
    python -X utf8 tools/fontboxes.py unknown    FONT SET calls whose text could not be followed

A box is a FONTINFO record of a BIN table: font, canvas width and height, alignment. Scripts fill it with
be.com("FONT","SET",box,text); the text is a constant, be.com("MESSAGE","TEXT",n) (string n of a MESSDATAINFO table),
or something read from a database. calls() follows registers and globals through each script to say which."""
import collections
import functools
import struct
import sys

import bin_format
import extract
import luac
import luadis

MARKS = (0xAAAAAAAA, 0xBBBBBBBB, 0xCCCCCCCC)


def records(tree):
    """The CC records of a tree: lists of words, the marker cut."""
    out, cur = [], None
    for (w,) in struct.iter_unpack("<I", tree):
        if w in MARKS:
            cur = [] if w == MARKS[2] else None
            if cur is not None:
                out.append(cur)
        elif cur is not None:
            cur.append(w)
    return out


def tables(files, names, kind):
    """Yield (file name, pool strings, records) for every pool of a kind (its first string)."""
    for h, (data, what) in files.items():
        if what not in ("bin", "gz.BIN"):
            continue
        found = bin_format.pools(data)
        ends = [pool for pool, _, _ in found[1:]] + [len(data)]
        for (_, tree, strings), end in zip(found, ends):
            if strings and strings[0] == kind:
                yield names.get(h, f"{h:08x}"), strings, records(data[tree:end])


def boxes(files, names):
    """{box name: {(screen, font, width, height, align)}}; string references in a tree are off by 3."""
    out = collections.defaultdict(set)
    for file, strings, recs in tables(files, names, b"FONTINFO"):
        f = {}
        for r in recs:
            if len(r) == 4 and r[0] >= 5:
                f[strings[r[0] - 3].decode()] = strings[r[3] - 3].decode() if r[2] == 1 else r[3]
        if "WIDTH" in f:
            screen = file.split("/")[1]
            out[strings[1].decode()].add((screen, f.get("GLYPHNAME", "-"), f["WIDTH"], f["HEIGHT"], f.get("ALIGN", "-")))
    return dict(out)


def messages(files, names):
    """{message number: {string bytes}} over all MESSDATAINFO tables."""
    out = collections.defaultdict(set)
    for _, strings, recs in tables(files, names, b"MESSDATAINFO"):
        for r in recs:
            if r[:1] == [5] and len(r) == 5 and r[1] == 2:
                out[r[3]].add(strings[r[4] - 3])
    return dict(out)


def _run(f, chunk_globals, calls):
    """One pass over a function: values are ('k', constant), ('g', name), ('call', args) or None."""
    reg = {}
    pending = None  # register of a call whose results go up to the top of the stack (C = 0)

    def const(i):
        t, v = f["const"][i]
        return ("k", struct.unpack("<d", v)[0] if t == 3 else v)

    def rk(x):
        return const(x - 256) if x >= 256 else reg.get(x)

    for (w,) in struct.iter_unpack("<I", f["code"]):
        op = luadis.OPS[w & 63]
        a, c, b, bx = w >> 6 & 255, w >> 14 & 511, w >> 23, w >> 14
        if op == "LOADK":
            reg[a] = const(bx)
        elif op == "MOVE":
            reg[a] = reg.get(b)
        elif op == "GETGLOBAL":
            reg[a] = ("g", const(bx)[1].decode("latin1"))
        elif op == "SETGLOBAL":
            chunk_globals[const(bx)[1].decode("latin1")].add(reg.get(a))
        elif op == "GETTABLE":
            base, key = reg.get(b), rk(c)
            name = key[1].decode("latin1") if key and key[0] == "k" and isinstance(key[1], bytes) else "[]"
            reg[a] = ("g", f"{base[1]}.{name}") if base and base[0] == "g" else ("g", f"?.{name}")
        elif op == "SETTABLE":
            key = rk(b)
            if key and key[0] == "k" and isinstance(key[1], bytes):
                chunk_globals["?." + key[1].decode("latin1")].add(rk(c))
            else:
                base = reg.get(a)
                chunk_globals[f"{base[1]}.[]" if base and base[0] == "g" else "?.[]"].add(rk(c))
        elif op in ("CALL", "TAILCALL"):
            fn = reg.get(a)
            last = a + b if b else (pending + 1 if pending is not None else a + 12)
            args = tuple(reg.get(r) for r in range(a + 1, last))
            for r in [r for r in reg if r >= a]:
                del reg[r]
            result = ("call", (fn, *args))
            if fn == ("g", "be.com"):
                calls.append(args)
            reg[a] = result
            pending = a if c == 0 else None
        elif op == "CONCAT":
            parts = tuple(reg.get(r) for r in range(b, c + 1))
            reg[a] = ("cat", parts)
        elif op in ("LOADBOOL", "LOADNIL", "NEWTABLE", "NOT", "LEN", "UNM", "ADD", "SUB", "MUL", "DIV", "MOD", "POW",
                    "GETUPVAL", "CLOSURE", "SELF", "TESTSET"):
            reg[a] = None
    for p in f["protos"]:
        _run(p, chunk_globals, calls)


def _leaves(value, chunk_globals, seen=frozenset()):
    """What a value can be: constants (bytes), ('msg', n), ('com', words), ('g', name) or None."""
    if value is None:
        return {None}
    kind, v = value
    if kind == "k":
        return {v} if isinstance(v, bytes) else {None}
    if kind == "g":
        if v in seen or v not in chunk_globals:
            return {("g", v)}
        return set().union(*(_leaves(x, chunk_globals, seen | {v}) for x in chunk_globals[v]))
    if kind == "cat":
        return set().union(*(_leaves(x, chunk_globals, seen) for x in v))
    fn, *args = v
    if fn != ("g", "be.com"):
        return {("g", f"{fn[1]}()")} if fn and fn[0] == "g" else {None}
    words = [x[1] if x and x[0] == "k" else None for x in args]
    if words[:2] in ([b"MESSAGE", b"TEXT"], [b"MESSAGE", b"PAGE"]):
        if len(words) > 2 and isinstance(words[2], float):
            return {("msg", int(words[2]))}
        return {("msg", None)}
    return {("com", tuple(x.decode("latin1") for x in words if isinstance(x, bytes)))}


def calls(files, names):
    """Yield (script, box name or None, what the text can be) for every FONT SET / SETALL of every script."""
    for h, (data, kind) in files.items():
        if kind != "luac":
            continue
        chunk_globals, found = collections.defaultdict(set), []
        _run(luac.parse(data), chunk_globals, found)
        for args in found:
            words = [x[1] if x and x[0] == "k" else None for x in args]
            if words[:1] == [b"FONT"] and len(words) > 3 and words[1] in (b"SET", b"SETALL"):
                for box in _leaves(args[2], chunk_globals):
                    name = box.decode("latin1") if isinstance(box, bytes) else None
                    for text in _leaves(args[3], chunk_globals):
                        yield names.get(h, f"{h:08x}"), name, text


@functools.cache
def load():
    files, names = extract.load()
    return files, names


def main(argv):
    files, names = load()
    where, msgs = boxes(files, names), messages(files, names)
    uses, odd = collections.defaultdict(set), collections.Counter()
    for script, box, text in calls(files, names):
        if isinstance(text, bytes) or isinstance(text, tuple) and text[0] == "msg" and text[1] is not None:
            uses[box].update([text] if isinstance(text, bytes) else msgs.get(text[1], {("nomsg", text[1])}))
        else:
            odd[(script if "CARDEFFECT" not in script else "CARDEFFECT", box, text)] += 1
    if argv == ["unknown"]:
        for (script, box, text), n in sorted(odd.items(), key=str):
            print(n, script, box, text)
        return
    for box in sorted(set(where) | set(uses), key=str):
        sizes = {b[1:] for b in where.get(box, ())}
        print(box, sizes, len(uses.get(box, ())))


if __name__ == "__main__":
    main(sys.argv[1:])

"""Which Japanese string constants a Lua chunk holds and what each is used for (docs/re/text.md).

A small forward pass over the instructions: it follows constants through registers to the table key, global, call
argument or comparison they reach. The scripts are flat data and calls, so no control-flow analysis is needed."""
import struct

import luac
import luadis

# Calls whose string argument selects cards. EXTRACTION(0, step, kind, string ...) (0x65dac) by its third argument: 1 the
# start of a trait, 2 a piece of a card's name, 3 a keyword, 34 a whole name. ADDCARDNAME gives a card one more name to be
# found by, ADDDISTINCTION one more trait, which is also drawn.
SEARCH, ADD_NAME, ADD_TRAIT = (f"call:com:WSBATTLEFIELD.{c}" for c in ("EXTRACTION", "ADDCARDNAME", "ADDDISTINCTION"))
NAME_KINDS, TRAIT_KIND = (2, 34), 1


def japanese(value):
    return value is not None and any(b >= 0x80 for b in value)


def _value(f, i):
    t, v = f["const"][i]
    if t == 4:
        return v
    if t == 3:
        return struct.unpack("<d", v)[0]
    return None


def _function(f, path, out):
    reg = {}  # register -> ('k', constant index) | ('name', dotted global path)
    used, speaker, table_speaker = {}, {}, {}
    order = []  # constant indexes in the order the code first touches them: the order the player reads them

    def jp(r):
        if r and r[0] == "k" and f["const"][r[1]][0] == 4 and japanese(f["const"][r[1]][1]):
            return r[1]
        return None

    def use(r, what):
        i = jp(r)
        if i is not None:
            if i not in used:
                order.append(i)
            used.setdefault(i, set()).add(what)
        return i

    def rk(x):
        return ("k", x - 256) if x >= 256 else reg.get(x)

    def text(r):
        if r and r[0] == "k":
            v = _value(f, r[1])
            return v.decode("cp932", "replace") if isinstance(v, bytes) else "#"
        return "[%s]" % r[1] if r else "?"

    for (w,) in struct.iter_unpack("<I", f["code"]):
        op = luadis.OPS[w & 63]
        a, c, b, bx = w >> 6 & 255, w >> 14 & 511, w >> 23, w >> 14
        if op == "LOADK":
            reg[a] = ("k", bx)
        elif op == "MOVE":
            reg[a] = reg.get(b)
        elif op == "GETGLOBAL":
            reg[a] = ("name", _value(f, bx).decode("latin1"))
        elif op == "GETTABLE":
            base = reg.get(b)
            use(rk(c), "index")
            reg[a] = ("name", (base[1] if base and base[0] == "name" else "?") + "." + text(rk(c)))
        elif op == "NEWTABLE":
            reg[a] = None
            table_speaker.pop(a, None)
        elif op == "SETTABLE":
            key = text(rk(b))
            use(rk(b), "as-key")
            i = use(rk(c), "field:" + key)
            if key == "messagename" and rk(c):
                table_speaker[a] = _value(f, rk(c)[1]) if rk(c)[0] == "k" else None
            elif key == "messagetext" and i is not None:
                speaker.setdefault(i, table_speaker.get(a))
        elif op == "SETGLOBAL":
            name = _value(f, bx).decode("latin1")
            i = use(reg.get(a), "global:" + name)
            if name == "charaname":
                table_speaker["global"] = _value(f, reg[a][1]) if reg.get(a) and reg[a][0] == "k" else None
            elif name == "messagetext" and i is not None:
                speaker.setdefault(i, table_speaker.get("global"))
        elif op in ("EQ", "LT", "LE"):
            use(rk(b), "compare")
            use(rk(c), "compare")
        elif op in ("CALL", "TAILCALL"):
            fn = reg.get(a)
            label = fn[1] if fn and fn[0] == "name" else "?"
            args = [reg.get(r) for r in range(a + 1, a + b if b else a + 12)]
            if label == "be.com":
                label = "com:" + ".".join(text(r) for r in args[:2])
                if "call:" + label == SEARCH:
                    kind = args[4] if len(args) > 4 else None
                    label += f"({_value(f, kind[1]):g})" if kind and kind[0] == "k" else "(?)"
            for n, r in enumerate(args):
                use(r, f"call:{label}#{n}")
            for r in [r for r in reg if r >= a]:
                del reg[r]
        elif op == "CONCAT":
            for r in range(b, c + 1):
                use(reg.get(r), "concat")
            reg[a] = None
        elif op == "SETLIST":
            for r in range(a + 1, a + 1 + (b or 50)):
                if use(reg.get(r), "list") is not None:
                    reg[r] = None
        elif op == "RETURN":
            for r in range(a, a + max(b - 1, 0)):
                use(reg.get(r), "return")
        elif op in ("LOADBOOL", "LOADNIL", "NOT", "LEN", "UNM", "ADD", "SUB", "MUL", "DIV", "MOD", "POW",
                    "GETUPVAL", "CLOSURE", "SELF", "TESTSET"):
            reg[a] = None
    order += [i for i, (t, v) in enumerate(f["const"]) if t == 4 and japanese(v) and i not in used]
    for i in order:
        out.append((path, i, f["const"][i][1], frozenset(used.get(i, ())), speaker.get(i)))
    for n, p in enumerate(f["protos"]):
        _function(p, path + (n,), out)


def constants(chunk):
    """-> [(function path, constant index, bytes, uses, speaker bytes or None)] for every Japanese string constant."""
    out = []
    _function(luac.parse(chunk), (), out)
    return out


def _is_name_search(use):
    return use.startswith((ADD_NAME, *(f"{SEARCH}({n})" for n in NAME_KINDS)))


def name_searches(f):
    """The indexes of a function's constants that look for cards by name: they stay Japanese in the build."""
    if not any(v in (b"EXTRACTION", b"ADDCARDNAME") for _, v in f["const"]):
        return set()
    out = []
    _function({**f, "protos": []}, (), out)
    found = set()
    for _, i, raw, uses, _ in out:
        searches = [_is_name_search(u) for u in uses]
        if any(u.startswith(SEARCH + "(?)") for u in uses) or any(searches) and not all(searches):
            raise ValueError(f"{raw.decode('cp932')}: used for more than a search by name: {sorted(uses)}")
        if any(searches):
            found.add(i)
    return found


def box(uses):
    """The kind of on-screen place a constant goes to, from its uses."""
    def has(*prefixes):
        return any(u.startswith(prefixes) for u in uses)

    if has("field:messagetext", "global:messagetext"):
        return "message"
    if has("call:funcMessageChoice"):
        return "choice"
    if has("field:messagename", "global:charaname"):
        return "name"
    if has("global:namelist"):
        return "credits"
    if has(f"{SEARCH}({TRAIT_KIND})", ADD_TRAIT):
        return "card-trait"
    if has(SEARCH, ADD_NAME):
        return "key"
    if has("global:targetcardtext", "global:cardtext"):
        return "ability"
    if has("global:cardname", "global:mvccardname", "global:finishcardname"):
        return "card-name"
    return "ui"

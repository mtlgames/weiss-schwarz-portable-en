"""The game's "BIN" tables: string pools, each followed by a tree of values that refers to it.

header: "BIN\\0", u32 n, then n pairs (u32 pool offset, u32 tree offset).
pool:   u32 count, count u32 string offsets relative to the pool start, NUL-terminated strings.
The tree after each pool is left as opaque bytes."""
import struct


def pools(data):
    """-> [(pool offset, tree offset, [string bytes])]; ValueError if this is not a BIN table."""
    if data[:4] != b"BIN\0":
        raise ValueError("not a BIN table")
    n = struct.unpack_from("<I", data, 4)[0]
    offs = struct.unpack_from(f"<{2 * n}I", data, 8)
    out = []
    for pool, tree in zip(offs[::2], offs[1::2]):
        count = struct.unpack_from("<I", data, pool)[0]
        strings = []
        for rel in struct.unpack_from(f"<{count}I", data, pool + 4):
            start = pool + rel
            strings.append(data[start:data.index(0, start)])
        out.append((pool, tree, strings))
    return out


def build(data, changes):
    """The table with {(pool number, string number): new bytes} replaced; build(data, {}) == data.

    Pools are written back to back (each padded to 4) with their trees unchanged: the trees name strings by number."""
    found = pools(data)
    unknown = [k for k in changes if not (k[0] < len(found) and k[1] < len(found[k[0]][2]))]
    if unknown:
        raise ValueError(f"no such string: {unknown}")
    ends = [pool for pool, _, _ in found[1:]] + [len(data)]
    pos = 8 + 8 * len(found)
    offsets, parts = [], []
    for p, ((_, tree, strings), end) in enumerate(zip(found, ends)):
        strings = [changes.get((p, i), s) for i, s in enumerate(strings)]
        rel, offs = 4 + 4 * len(strings), []
        for s in strings:
            offs.append(rel)
            rel += len(s) + 1
        pool = struct.pack(f"<{1 + len(offs)}I", len(offs), *offs) + b"".join(s + b"\0" for s in strings)
        pool += bytes(-len(pool) % 4)
        offsets += [pos, pos + len(pool)]
        parts += [pool, data[tree:end]]
        pos += len(pool) + end - tree
    return b"".join([b"BIN\0", struct.pack(f"<{1 + len(offsets)}I", len(found), *offsets), *parts])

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

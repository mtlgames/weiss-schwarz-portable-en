"""The game's BRH/BRP archives (docs/re/archive.md).

    python -X utf8 tools/brp.py unpack [weiss|schwarz]   # every FINAL entry, gzip unpacked, into work/unpacked/

The file names (`<name hash>.<kind>`) fix the GIM keys in docs/re/graphics.tsv: don't change the scheme."""
import gzip
import struct
import sys

import iso9660
from editions import EDITIONS, ROOT

FILES = "/PSP_GAME/USRDIR/FILES/"


def index(brh):
    """-> [(name hash, offset, size, fourth word)] in the BRH's order."""
    n, n2 = struct.unpack_from("<2I", brh)
    if n != n2 or len(brh) != 8 + 16 * n:
        raise ValueError(f"not a BRH: n={n}/{n2}, {len(brh)} bytes")
    words = struct.unpack_from(f"<{4 * n}I", brh, 8)
    return list(zip(words[:n], words[n:2 * n], words[2 * n:3 * n], words[3 * n:]))


def read_disc(edition, path):
    """The bytes of one file of the original image; `path` is relative to PSP_GAME/USRDIR/FILES unless absolute."""
    with open(EDITIONS[edition]["rom"], "rb") as f:
        full = path if path.startswith("/") else FILES + path
        lba, size = next((lba, size) for p, lba, size, _ in iso9660.listing(f) if p == full)
        f.seek(lba * 2048)
        return f.read(size)


def entries(edition="weiss", name="FINAL"):
    """Yield (name hash, stored bytes) for every entry of an archive."""
    brp = read_disc(edition, f"__{name}.BRP")
    for h, off, size, _ in index(read_disc(edition, f"_{name}.BRH")):
        yield h, brp[off:off + size]


def unpacked(data):
    """-> (plain bytes, kind) as used for the file names in work/unpacked."""
    kind = "dat"
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
        kind = "gz." + (data[:4].decode("latin1").strip("\0") or "bin")
    else:
        kind = {b"\x1bLua": "luac", b"BIN\0": "bin", b"RIFF": "riff"}.get(data[:4], kind)
    return data, "".join(c if c.isalnum() or c == "." else "_" for c in kind)


def main(argv):
    if not argv or argv[0] != "unpack":
        sys.exit(__doc__)
    out = ROOT / "work/unpacked"
    out.mkdir(parents=True, exist_ok=True)
    count = 0
    for h, data in entries(argv[1] if len(argv) > 1 else "weiss"):
        data, kind = unpacked(data)
        (out / f"{h:08x}.{kind}").write_bytes(data)
        count += 1
    print(count, "entries ->", out)


if __name__ == "__main__":
    main(sys.argv[1:])

"""The game's BRH/BRP archives (docs/re/archive.md).

    python -X utf8 tools/brp.py unpack [weiss|schwarz]   # every FINAL entry, gzip unpacked, into work/unpacked/
    python -X utf8 tools/brp.py names                    # paths recovered from the unpacked data -> work/names.tsv

The file names (`<name hash>.<kind>`) fix the GIM keys in docs/re/graphics.tsv: don't change the scheme."""
import gzip
import re
import struct
import sys
import zlib

import iso9660
from editions import EDITIONS, ROOT

FILES = "/PSP_GAME/USRDIR/FILES/"


def _crc_table():
    table = []
    for i in range(256):
        c = i << 24
        for _ in range(8):
            c = (c << 1 ^ 0x04C11DB7 if c & 0x80000000 else c << 1) & 0xFFFFFFFF
        table.append(c)
    return table


_CRC = _crc_table()


def _feed(c, text):
    for x in text.encode("cp932"):
        c = (c << 8 & 0xFFFFFFFF) ^ _CRC[c >> 24 ^ x]
    return c


def name_hash(path):
    """The BRH key of a path: CRC-32 (MSB first, init 0, inverted) of its upper-case form."""
    return _feed(0, path.upper()) ^ 0xFFFFFFFF


def names():
    """-> {hash: path} for every FINAL entry whose path can be rebuilt from strings in the unpacked data."""
    hashes = {h for h, _, _, _ in index(read_disc("weiss", "_FINAL.BRH"))}
    words = set()
    blobs = [p.read_bytes() for p in (ROOT / "work/unpacked").iterdir() if p.suffix in (".luac", ".bin", ".BIN")]
    blobs.append((ROOT / "work/eboot/Weiss.elf").read_bytes())
    for blob in blobs:
        words.update(m.decode() for m in re.findall(rb"[A-Za-z0-9_][A-Za-z0-9_./]{1,79}", blob))
    words = {w.upper() for w in words}
    words |= {"LUA/SPOTSHOP.LUA", "LUA/SPOTCOFFINROOM.LUA"}  # built at run time from the school map's spot id
    dirs = {w[:w.rfind("/") + 1] for w in words if "/" in w} | {""}
    stems = {w.rsplit("/", 1)[-1].split(".")[0] for w in words} - {""}
    exts = {"." + w.rsplit(".", 1)[1] for w in words if re.search(r"\.[A-Z0-9]{3}$", w)}
    found = {}

    def attempt(d, tails):
        state = _feed(0, d)
        for t in tails:
            h = _feed(state, t) ^ 0xFFFFFFFF
            if h in hashes:
                found[h] = d + t

    # every literal path, then every literal file name in every directory
    literal = {w.rsplit("/", 1)[-1] for w in words if "." in w}
    for d in dirs:
        attempt(d, literal)
    attempt("", words)
    # then stems with numbers, only in directories and extensions that already hit
    # (bases come from names that already hit: every string's digits would take hours)
    numbered = {}
    for n in found.values():
        d, _, tail = n.rpartition("/")
        stem, _, ext = tail.partition(".")
        base = stem.rstrip("0123456789")
        width = len(stem) - len(base)
        numbered.setdefault((d + "/" if d else "", "." + ext), set()).update([(base, max(width, 1))])
    numbered.setdefault(("LUA/EVENT/", ".LUA"), set()).add(("EVENT", 4))
    for (d, ext), bases in numbered.items():
        attempt(d, [f"{b}{i:0{w}d}{ext}" for b, w in bases for i in range(10 ** min(w + 1, 4))])
    return found


_MIRROR = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))


def checksum(sectors):
    """The BRH's fourth word of an entry: the name hash's CRC-32 over the entry's whole 2048-byte sectors, padding
    included. The game checks it for every file it reads from the data install (0xce58); zlib does the same CRC with
    every byte and the result read backwards."""
    return int(f"{zlib.crc32(sectors.translate(_MIRROR), 0xFFFFFFFF):032b}"[::-1], 2)


def index(brh):
    """-> [(name hash, offset, size, checksum of its sectors)] in the BRH's order."""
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


def stored(original, plain):
    """The bytes to store for new content of an entry: gzip (with the game's own header) where the original was."""
    if original[:2] != b"\x1f\x8b":
        return plain
    deflate = zlib.compressobj(9, zlib.DEFLATED, -15)
    return (original[:10] + deflate.compress(plain) + deflate.flush()
            + struct.pack("<2I", zlib.crc32(plain), len(plain)))


def pack(data, brh, changes):
    """-> (BRP, BRH) bytes with {name hash: new plain content} replaced.

    An entry whose content is unchanged keeps its offset, its stored bytes and its padding, so the install data and
    the patch differ only where the text does. A changed entry stays if it fits its slot and else moves to the end;
    its checksum is made again (docs/re/archive.md)."""
    rows = index(brh)
    starts = sorted(off for _, off, _, _ in rows)
    slot_end = dict(zip(starts, starts[1:] + [len(data)]))
    unknown = set(changes) - {h for h, _, _, _ in rows}
    if unknown:
        raise ValueError(f"not in the archive: {sorted(f'{h:08x}' for h in unknown)}")
    out = bytearray(data)
    for i, (h, off, size, word) in enumerate(rows):
        old = data[off:off + size]
        if h not in changes or changes[h] == unpacked(old)[0]:
            continue
        new = stored(old, changes[h])
        end = slot_end[off]
        if len(new) <= end - off:
            out[off:end] = new.ljust(end - off, b"\0")
        else:
            out[off:end] = bytes(end - off)
            out += bytes(-len(out) % 2048)
            off = len(out)
            out += new.ljust(-(-len(new) // 2048) * 2048, b"\0")
        rows[i] = (h, off, len(new), checksum(bytes(out[off:off + -(-len(new) // 2048) * 2048])))
    head = struct.pack("<2I", len(rows), len(rows))
    return bytes(out), head + b"".join(struct.pack(f"<{len(rows)}I", *column) for column in zip(*rows))


def main(argv):
    if argv == ["names"]:
        found = names()
        rows = "".join(f"{h:08x}\t{n}\n" for h, n in sorted(found.items(), key=lambda x: x[1]))
        (ROOT / "work/names.tsv").write_text(rows, encoding="utf-8")
        print(len(found), "names -> work/names.tsv")
        return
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

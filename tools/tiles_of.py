"""Which pieces of a texture the game's 3D models show: the lettering of a fight is cut into tiles, one per character.

    python -X utf8 tools/tiles_of.py KEY ...      KEY: a texture's key in work/gim/index.tsv, such as 5743_47B88

A GIM lies inside the OMG model that uses it, and copies of it in other models. Prints, for every model with the texture,
the rectangle (x, y, w, h in pixels of the texture) that each mesh shows; a model with several textures lists the meshes
of all of them. English lettering must keep a letter inside one tile, and a tile that two words share must hold the same
letters in both. A turned label reads along y."""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(Path(__file__).parent))
from skill import SCRIPTS  # noqa: E402

sys.path.append(str(SCRIPTS))
import gim  # noqa: E402

MAGIC = b"OMG.00.1PSP"
ARRAYS = 0x0007
BYTES = 0, 1, 2, 4  # of a value, by its code in the vertex type
SCALE = 0, 1 / 128, 1 / 32768, 1.0


def arrays(data, at, end):
    """The offsets of the vertex arrays among the chunks from `at` to `end`."""
    while at + 8 <= end:
        kind, head, size = struct.unpack_from("<HHI", data, at)
        if size < 8 or at + size > end:
            return
        if kind == ARRAYS:
            yield at
        elif not kind & 0x8000 and head < size:  # 0x8000: a chunk without a longer header or children
            yield from arrays(data, at + head, at + size)
        at += size


def layout(vtype):
    """(bytes a vertex, offset of its texture coordinates or None) of a PSP vertex type."""
    at, widest, uv = 0, 1, None
    weights = (vtype >> 14 & 7) + 1
    for part, unit, n in (("weights", BYTES[vtype >> 9 & 3], weights), ("uv", BYTES[vtype & 3], 2),
                          ("colour", (0, 0, 0, 0, 2, 2, 2, 4)[vtype >> 2 & 7], 1),
                          ("normal", BYTES[vtype >> 5 & 3], 3), ("place", BYTES[vtype >> 7 & 3], 3)):
        if unit:
            at = -(-at // unit) * unit
            uv = at if part == "uv" else uv
            at, widest = at + unit * n, max(widest, unit)
    return -(-at // widest) * widest, uv


def meshes(data, start, w, h):
    """The box (x, y, w, h) on a w x h texture of every mesh of the OMG at `start`."""
    size = struct.unpack_from("<I", data, start + 20)[0]
    for chunk in arrays(data, start + 16, start + 16 + size):
        head, first = struct.unpack_from("<2xH8xI", data, chunk)
        vtype, count = struct.unpack_from("<2I", data, chunk + head)
        stride, uv = layout(vtype)
        if uv is None or not count:
            continue
        code, scale = "<2" + " BHf"[vtype & 3], SCALE[vtype & 3]
        us, vs = zip(*(struct.unpack_from(code, data, chunk + first + stride * n + uv) for n in range(count)))
        x, y, right, bottom = min(us) * scale * w, min(vs) * scale * h, max(us) * scale * w, max(vs) * scale * h
        yield tuple(map(round, (x, y, right - x, bottom - y)))


def models(key):
    """[(key of the copy, [box of each mesh])] of every model that holds the texture."""
    image = gim.parse((ROOT / f"work/gim/{key}.gim").read_bytes())[0]
    out = []
    for line in (ROOT / "work/gim/index.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        copy, source, offset, _, _, original = line.split("\t")
        if original == key:
            data = (ROOT / source.replace("\\", "/")).read_bytes()
            start = data.rfind(MAGIC, 0, int(offset, 16))
            if start >= 0:
                out.append((copy, list(meshes(data, start, image.w, image.h))))
    return out


if __name__ == "__main__":
    for name in sys.argv[1:]:
        for where, boxes in models(name):
            print(f"{name} in the model of {where}: {len(boxes)} meshes")
            print("   ", *(",".join(map(str, box)) for box in boxes))

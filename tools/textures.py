"""The English pictures into the game's textures, for build.py.

  textures.py [KEY...]   draws the pictures if their sources changed, encodes them (work/gfx/gim/<key>.gim) and prints
                         how far each is from the drawn PNG, worst first

archive(files) patches every copy of each texture (work/gim/index.tsv) inside the archive entries; disc(edition) is the
pictures that are files of the image or lie in the save icon pack (keys png_*)."""
import functools
import hashlib
import io
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

import brp
import cards
import gfx
from editions import ROOT

gim = gfx.gim
EN, GIM = ROOT / "work/gfx/en", ROOT / "work/gfx/gim"
INDEX = ROOT / "work/gim/index.tsv"
# A kept palette serves when the picture is this close to it: mean and 99.9th percentile of the worst channel
CLOSE = (2.0, 24)
BITS = {0: (5, 6, 5, 0), 1: (5, 5, 5, 1), 2: (4, 4, 4, 4), 3: (8, 8, 8, 8)}


def sources():
    """A hash of everything the pictures are drawn from."""
    found = [*sorted((ROOT / "gfx").glob("*.tsv")), ROOT / "tools/gfx.py", ROOT / "tools/cards.py",
             *sorted((ROOT / "script").rglob("*.json")), *sorted((ROOT / "fonts").rglob("*.ttf"))]
    total = hashlib.sha1()
    for path in found:
        total.update(path.name.encode() + path.read_bytes())
    return total.hexdigest()


@functools.cache
def inventory():
    """Every picture key that is drawn, from the label tables and the card mappings, never from what the cache holds."""
    labels = {key for group in gfx.groups() for key, *_ in gfx.labels(group)}
    return frozenset(labels | cards.expected())


def digest(path):
    return hashlib.sha1(path.read_bytes()).hexdigest()


def stale(stamp, now):
    """Why the drawn pictures can't be used as they are, or None."""
    try:
        was = json.loads(stamp.read_text())
        if was["sources"] != now:
            return "a source changed"
        if set(was["files"]) != inventory():
            return "another set of pictures was drawn"
        bad = [key for key, sha in was["files"].items()
               if not (path := stamp.parent / f"{key}.png").is_file() or digest(path) != sha]
    except (OSError, ValueError, KeyError, TypeError):
        return "no usable stamp"
    return f"missing or changed: {sorted(bad)[:8]}" if bad else None


def render():
    """work/gfx/en/<key>.png of every label table and card, drawn again when a source changed or a picture is missing
    or not the one that was drawn."""
    stamp, now = EN / ".stamp", sources()
    if not stale(stamp, now):
        return
    EN.mkdir(parents=True, exist_ok=True)
    for old in [stamp, *EN.glob("*.png")]:
        old.unlink(missing_ok=True)
    if not (ROOT / "work/gfx/png").is_dir():
        gfx.pngs()
    for group in gfx.groups():
        images, bad = gfx.draw(group)
        if bad:
            sys.exit("\n".join(bad))
        for key, im in images.items():
            im.save(EN / f"{key}.png")
    if cards.main(["draw"]):
        sys.exit("cards.py draw failed")
    drawn = {p.stem for p in EN.glob("*.png")}
    if drawn != inventory():
        sys.exit(f"drawn pictures differ from the tables: missing {sorted(inventory() - drawn)[:8]}, "
                 f"extra {sorted(drawn - inventory())[:8]}")
    stamp.write_text(json.dumps({"sources": now, "files": {key: digest(EN / f"{key}.png") for key in sorted(drawn)}}))


@functools.cache
def copies():
    """[(texture key, entry hash, offset, size, md5)] of every copy of every drawn texture."""
    drawn = inventory()
    out = []
    for line in INDEX.read_text(encoding="utf-8").splitlines()[1:]:
        _, source, offset, size, md5, key = line.split("\t")
        if key in drawn:
            entry = int(re.split(r"[\\/]", source)[-1].split(".")[0], 16)
            out.append((key, entry, int(offset, 16), int(size), md5))
    return out


def snapped(a, fmt):
    """RGBA pixels as a 16- or 32-bit format can hold them."""
    out = np.empty_like(a)
    for c, bits in enumerate(BITS[fmt]):
        if not bits:
            out[..., c] = 255
            continue
        top = (1 << bits) - 1
        out[..., c] = (a[..., c].astype(np.uint32) * top + 127) // 255 * 255 // top
    return out


def packed(a, fmt):
    """The bytes of RGBA pixels in a 16- or 32-bit format."""
    if fmt == 3:
        return a.astype(np.uint8).tobytes()
    value, shift = np.zeros(a.shape[:-1], np.uint16), 0
    for c, bits in enumerate(BITS[fmt]):
        if bits:
            top = (1 << bits) - 1
            value |= (((a[..., c].astype(np.uint32) * top + 127) // 255) << shift).astype(np.uint16)
            shift += bits
    return value.astype("<u2").tobytes()


def seen(a):
    """Colours as the eye gets them: colour weighted by alpha, and alpha."""
    a = a.astype(np.float32)
    return np.concatenate([a[..., :3] * (a[..., 3:] / 255), a[..., 3:]], axis=-1)


def nearest(colours, palette):
    """The index of the closest palette colour for each colour."""
    x, p = seen(colours), seen(palette)
    out = np.empty(len(x), np.int64)
    pp = (p * p).sum(1)
    for i in range(0, len(x), 4096):
        out[i:i + 4096] = (pp - 2 * x[i:i + 4096] @ p.T).argmin(1)
    return out


def quantized(colours, counts, n, fmt):
    """A palette of n colours for the (colour, count) histogram: median cut, then k-means."""
    x = seen(colours)
    boxes = [np.arange(len(x))]
    score = [((x.max(0) - x.min(0)).max() * counts.sum() ** 0.5)]
    while len(boxes) < n:
        at = int(np.argmax(score))
        if score[at] <= 0:
            break
        box = boxes[at]
        part = x[box]
        channel = int((part.max(0) - part.min(0)).argmax())
        order = box[np.argsort(part[:, channel], kind="stable")]
        total = np.cumsum(counts[order])
        cut = min(max(int(np.searchsorted(total, total[-1] / 2)), 1), len(order) - 1)
        for i, half in ((at, order[:cut]), (len(boxes), order[cut:])):
            value = (x[half].max(0) - x[half].min(0)).max() * counts[half].sum() ** 0.5 if len(half) > 1 else 0
            if i == len(boxes):
                boxes.append(half)
                score.append(value)
            else:
                boxes[i], score[i] = half, value

    def mean(member):
        weight = counts[member][:, None]
        c = colours[member].astype(np.float64)
        alpha = (c[:, 3:] * weight).sum() / weight.sum()
        shown = weight * np.maximum(c[:, 3:], 1)
        return np.concatenate([(c[:, :3] * shown).sum(0) / shown.sum(), [alpha]])

    palette = snapped(np.rint([mean(b) for b in boxes]).astype(np.uint8), fmt)
    for _ in range(6):
        near = nearest(colours, palette)
        for i in np.unique(near):
            palette[i] = snapped(np.rint(mean(np.nonzero(near == i)[0])).astype(np.uint8), fmt)
    return np.concatenate([palette, np.zeros((n - len(palette), 4), np.uint8)])


def indexed(a, old_palette, fmt):
    """(palette, indices) for the pixels a: the old palette when the picture is close enough to it."""
    colours, inverse, counts = np.unique(a.reshape(-1, 4), axis=0, return_inverse=True, return_counts=True)
    inverse = inverse.reshape(a.shape[:2])
    want = snapped(colours, fmt)
    near = nearest(want, old_palette)
    off = np.abs(seen(old_palette[near]) - seen(want)).max(1)
    worst = np.sort(np.repeat(off, counts))
    if worst.mean() <= CLOSE[0] and worst[int(len(worst) * 0.999)] <= CLOSE[1]:
        return old_palette, near[inverse]
    palette = quantized(colours, counts.astype(np.float64), len(old_palette), fmt)
    return palette, nearest(want, palette)[inverse]


def encoded(data, image):
    """The GIM `data` with its picture replaced by `image` (RGBA, the same size)."""
    info = gim.parse(data)[0]
    if image.size != (info.w, info.h):
        raise ValueError(f"the picture is {image.size}, the texture {(info.w, info.h)}")
    a = np.asarray(image.convert("RGBA"))
    rowbytes = (info.w * info.bpp // 8 + 15) // 16 * 16
    height = (info.h + 7) // 8 * 8 if info.swz else info.h
    raw = data[info.pix:info.pix + rowbytes * height]
    lin = np.frombuffer(gim.unswizzle(raw, rowbytes, height) if info.swz else raw, np.uint8)
    lin = lin.reshape(height, rowbytes).copy()
    out = bytearray(data)
    if info.fmt == 5:
        fmt, count, _, at = info.pal
        old = np.array(gim.palette(data, info), np.uint8)
        # unchanged pixels keep their index when the palette stays
        was = lin[:info.h, :info.w]
        same = (a == old[was]).all(-1)
        palette, index = indexed(a, old, fmt)
        if palette is old:
            index = np.where(same, was, index)
        else:
            stored = packed(palette, fmt)
            out[at:at + len(stored)] = stored
        lin[:info.h, :info.w] = index
    elif info.fmt in BITS:
        stored = np.frombuffer(packed(a, info.fmt), np.uint8).reshape(info.h, -1)
        lin[:info.h, :stored.shape[1]] = stored
    else:
        raise ValueError(f"format {info.fmt}")
    new = lin.tobytes()
    out[info.pix:info.pix + len(new)] = gim.swizzle(new, rowbytes, height) if info.swz else new
    return bytes(out)


def encode_one(key):
    data = (ROOT / f"work/gim/{key}.gim").read_bytes()
    png = (EN / f"{key}.png").read_bytes()
    want = hashlib.sha1(png + data + (ROOT / "tools/textures.py").read_bytes()).hexdigest()
    path, stamp = GIM / f"{key}.gim", GIM / f"{key}.sha1"
    if not (path.is_file() and stamp.is_file() and stamp.read_text().split() == [want, digest(path)]):
        path.write_bytes(encoded(data, Image.open(io.BytesIO(png))))
        stamp.write_text(f"{want} {digest(path)}")
    return key


def keys():
    """The drawn textures that live in the archive."""
    return sorted(key for key in inventory() if not key.startswith("png_"))


def encode(wanted=None):
    GIM.mkdir(parents=True, exist_ok=True)
    wanted = wanted or keys()
    with ProcessPoolExecutor(6) as pool:
        list(pool.map(encode_one, wanted, chunksize=16))
    return wanted


def archive(contents):
    """{entry hash: plain content} of every entry holding a drawn texture; `contents(hash)` is what it holds now."""
    render()
    encode()
    known = {c[0] for c in copies()}
    if lost := sorted(set(keys()) - known):
        raise ValueError(f"drawn, but not in {INDEX.name}: {lost[:8]}")
    out = {}
    for key, entry, at, size, md5 in copies():
        data = out.get(entry) or bytearray(contents(entry))
        if hashlib.md5(data[at:at + size]).hexdigest() != md5:
            raise ValueError(f"{entry:08x} at {at:#x}: not the texture {key}")
        data[at:at + size] = (GIM / f"{key}.gim").read_bytes()
        out[entry] = data
    return {entry: bytes(data) for entry, data in out.items()}


def fitted(path, room):
    """A PNG file's bytes in at most `room` bytes, with fewer colours if it must."""
    data = path.read_bytes()
    if len(data) <= room:
        return data
    im = Image.open(path).convert("RGBA")
    for colours in (256, 192, 128, 96, 64, 48, 32):
        buffer = io.BytesIO()
        im.quantize(colours, method=Image.Quantize.FASTOCTREE).save(buffer, "PNG", optimize=True)
        if buffer.tell() <= room:
            return buffer.getvalue()
    raise ValueError(f"{path.name}: does not fit {room} bytes")


def save_pack(edition, data):
    """The save icon pack of an edition with its pictures in English, each in the old one's room."""
    out = bytearray(data)
    for at, key in save_icons(edition):
        room = data.index(b"IEND", at) + 8 - at
        out[at:at + room] = fitted(EN / f"{key}.png", room).ljust(room, b"\0")
    return bytes(out)


def save_icons(edition):
    """[(offset in the save icon pack, picture key)] of an edition."""
    prefix = f"png_{edition}_save_"
    return sorted((int(key.removeprefix(prefix), 16), key) for key in inventory() if key.startswith(prefix))


def disc_pictures(edition):
    """{path in the image: picture key} of the pictures that are files of their own."""
    found = {f"/PSP_GAME/{name}.PNG": f"png_{edition}_{name}" for name in ("ICON0", "PIC0", "PIC1")}
    found["/PSP_GAME/INSDIR/ICON0.PNG"] = "png_install"
    return {path: key for path, key in found.items() if key in inventory()}


def disc(edition):
    """{path in the image: new bytes} of the pictures that are files of their own."""
    out = {path: (EN / f"{key}.png").read_bytes() for path, key in disc_pictures(edition).items()}
    if (path := "/PSP_GAME/INSDIR/ICON0.PNG") in out:
        out[path] = fitted(EN / "png_install.png", len(brp.read_disc("weiss", path)))
    return out


def main(argv):
    render()
    scores = []
    for key in encode(argv or None):
        want = gfx.Image.open(EN / f"{key}.png").convert("RGBA")
        data = (GIM / f"{key}.gim").read_bytes()
        w, h, rows = gim.to_rgba(data, gim.parse(data)[0])
        got = np.frombuffer(b"".join(rows), np.uint8).reshape(h, w, 4)
        scores.append((float(np.abs(seen(got) - seen(np.asarray(want))).max(-1).mean()), key))
    scores.sort(reverse=True)
    print(*(f"{key}: {score:.2f}" for score, key in scores[:12]), sep="\n")
    print(f"{len(scores)} textures, mean {sum(s for s, _ in scores) / len(scores):.2f}")


if __name__ == "__main__":
    main(sys.argv[1:])

"""English lettering for the game's textures, drawn from tables.

gfx/<group>.tsv, one label a row:  key  rect  rot  style  text  clear
  key    texture key(s) of `gim.py scan`, comma separated when the same label sits at the same place in each
  rect   x,y,w,h in the texture: the area cleared and drawn in
  rot    how the label lies in the texture: 0, 90 (reads downwards), 180, 270 (reads upwards); add m if mirrored
  style  a row of gfx/styles.tsv
  text   | breaks a line; empty = only clear; "Stand@128-160 160-192" deals the letters out to the tiles a 3D model cuts
         the label into (tools/tiles_of.py: start-end in the texture, along the label; rot 0 or 90)
  clear  alpha (transparent), rows / cols (blend each row / column between the rect's edges), inpaint (thin letters on
         artwork), like:#rrggbb,... (letters of these colours), copy:x,y (the same-sized clean area at x,y of the
         original texture), #rrggbb[aa], none
gfx/kept.tsv:  key  reason   (textures that stay as they are)

  gfx.py draw GROUP...    work/gfx/en/<key>.png and work/gfx/cmp/<key>.png (Japanese left, English right, 2x)
  gfx.py boxes KEY        where the drawn things of a texture lie (x,y,w,h), for the rect column
  gfx.py grid KEY [ZOOM]  the texture enlarged with a coordinate grid: work/gfx/grid/<key>.png
  gfx.py pngs             unpacks the disc pictures and save icons, keys png_* (once, before drawing group `disc`)
  gfx.py check            every surveyed ui and sign texture is drawn or kept, every label fits
"""
import functools
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import gim  # noqa: E402

GFX, WORK, FONTS = ROOT / "gfx", ROOT / "work/gfx", ROOT / "fonts"
SS = 4  # letters are drawn at four times the size and reduced
MIN_XSCALE = 0.62
SAVE_ICONS = {"weiss": "9d22277c", "schwarz": "149c89eb"}  # packs in work/unpacked


def table(path, columns):
    rows = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) != columns:
            raise SystemExit(f"{path.name}:{n}: {len(cells)} columns, not {columns}")
        rows.append(cells)
    return rows


@functools.cache
def styles():
    """name: font, weight, size, xscale limit, fill, outline, width, align; see gfx/styles.tsv."""
    names = "font weight size fill outline width align".split()
    return {row[0]: dict(zip(names, row[1:])) for row in table(GFX / "styles.tsv", 8)}


@functools.cache
def texture(key):
    """The original picture; copy it before drawing on it."""
    if key.startswith("png_"):
        return Image.open(WORK / "png" / f"{key}.png").convert("RGBA")
    data = (ROOT / f"work/gim/{key}.gim").read_bytes()
    w, h, rows = gim.to_rgba(data, gim.parse(data)[0])
    return Image.frombytes("RGBA", (w, h), b"".join(rows))


@functools.cache
def font(name, weight, size):
    f = ImageFont.truetype(str(FONTS / name), size)
    if weight != "-":
        f.set_variation_by_axes([int(weight)])
    return f


def colour(text):
    text = text.lstrip("#")
    return tuple(int(text[i:i + 2], 16) for i in range(0, len(text), 2)) + (255,) * (len(text) == 6)


def upright(im, rot):
    """The label's area turned so that it reads normally."""
    if "m" in rot:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im.rotate(int(rot.strip("m")), expand=True) if rot.strip("m") != "0" else im


def laid(im, rot):
    """The reverse of upright()."""
    if rot.strip("m") != "0":
        im = im.rotate(-int(rot.strip("m")), expand=True)
    return im.transpose(Image.FLIP_LEFT_RIGHT) if "m" in rot else im


def grown(mask, steps):
    """The mask with `steps` more pixels on every side (fewer, if negative)."""
    im = Image.fromarray(mask.astype("uint8") * 255)
    return np.asarray(im.filter((ImageFilter.MaxFilter if steps > 0 else ImageFilter.MinFilter)(2 * abs(steps) + 1))) > 0


def islands(mask):
    """Bounding boxes (x0, y0, x1, y1) of the connected areas of a mask, top to bottom."""
    left, boxes = mask.copy(), []
    for y, x in zip(*np.nonzero(mask)):
        if not left[y, x]:
            continue
        left[y, x] = False
        box, todo = [x, y, x + 1, y + 1], [(y, x)]
        while todo:
            v, u = todo.pop()
            box = [min(box[0], u), min(box[1], v), max(box[2], u + 1), max(box[3], v + 1)]
            for b, a in ((v - 1, u), (v + 1, u), (v, u - 1), (v, u + 1)):
                if 0 <= b < mask.shape[0] and 0 <= a < mask.shape[1] and left[b, a]:
                    left[b, a] = False
                    todo.append((b, a))
        boxes.append(tuple(map(int, box)))
    return boxes


def filled_in(a, mask):
    """The picture with the masked pixels taken from their neighbours, from the edge of the mask inwards."""
    a, hole = a.copy(), mask.copy()
    while hole.any() and not hole.all():
        total, count = np.zeros_like(a), np.zeros(hole.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            known = np.pad(~hole, 1)[1 - dy:, 1 - dx:][:a.shape[0], :a.shape[1]]
            shifted = np.pad(a, ((1, 1), (1, 1), (0, 0)))[1 - dy:, 1 - dx:][:a.shape[0], :a.shape[1]]
            total += shifted * known[..., None]
            count += known
        rim = hole & (count > 0)
        a[rim] = total[rim] / count[rim][:, None]
        hole &= ~rim
    return a


def sampled(area):
    """(fill per row, outline) of lettering on a transparent ground: the rim is the outline, the rest the fill."""
    a = np.asarray(area).astype(float)
    solid = a[..., 3] > 200
    if not solid.any():
        raise ValueError("auto colours need opaque lettering on a transparent ground")
    rim = solid & ~grown(solid, -1)
    outline = np.median(a[rim][:, :3], axis=0)
    far = np.abs(a[..., :3] - outline).sum(axis=2) * solid
    inner = far > max(90, np.percentile(far[solid], 60) * 0.8)
    rows = np.full((a.shape[0], 3), np.nan)
    for y in range(a.shape[0]):
        if inner[y].sum() >= 2:
            rows[y] = np.median(a[y][inner[y]][:, :3], axis=0)
    if np.isnan(outline).any():
        raise ValueError("auto colours: no rim to take the outline from")
    good = ~np.isnan(rows[:, 0])
    if not good.any():
        return np.repeat(outline[None], a.shape[0], axis=0), outline
    ys = np.arange(a.shape[0])
    rows = np.stack([np.interp(ys, ys[good], rows[good][:, c]) for c in range(3)], axis=1)
    padded = np.pad(rows, ((2, 2), (0, 0)), mode="edge")
    return sum(padded[i:i + len(rows)] for i in range(5)) / 5, outline


def dealt(text, tiles, length, rim):
    """[(letter, x)]: the text dealt out to the tiles (start, end) of a 3D model so that every letter lies whole in one,
    as evenly spaced as that allows; None if it doesn't fit. `length`: width of a string, `rim`: of the outline."""
    letters = text.replace(" ", "")
    spaces = [length(before) for before in re.findall(r"( *)[^ ]", text)]  # in front of each letter
    places = np.arange(tiles[0][0], tiles[-1][1], SS)
    free = [np.logical_or.reduce([(places >= a + rim) & (places + length(c) <= b - rim) for a, b in tiles]) for c in letters]
    best = None
    for tracking in range(0, 10 * SS, SS):  # the gap wanted between two letters
        cost = np.where(free[0], 0.0, np.inf)
        came = []
        for i in range(1, len(letters)):
            gap = places[None, :] - places[:, None] - length(letters[i - 1]) - spaces[i]  # from place to place
            step = cost[:, None] + np.where(gap >= 0, (gap - tracking) ** 2, np.inf)
            came.append(step.argmin(axis=0))
            cost = np.where(free[i], step.min(axis=0), np.inf)
        for last in np.flatnonzero(np.isfinite(cost)):
            at = [last]
            for back in reversed(came):
                at.insert(0, back[at[0]])
            off = (places[at[0]] + places[last] + length(letters[-1]) - tiles[0][0] - tiles[-1][1]) / 2
            total = cost[last] + off ** 2 / 4 + tracking ** 2 * len(letters) / 4
            if best is None or total < best[0]:
                best = total, [(c, float(places[n])) for c, n in zip(letters, at)]
    return best and best[1]


def lettering(text, size, style, area, tiles=()):
    """(image of `size` with the text in it, horizontal scale used); `tiles`: (start, end) of the model's, for dealt()."""
    w, h = size
    lines = [line.replace(" ", "  " if "Grenze" in style["font"] else " ") for line in text.split("|")]
    widths = [float(n) for n in style["width"].split("/")]
    width = sum(widths)
    px = min(int(style["size"]), int((h - 2 * width) / len(lines) * 1.25))
    while True:
        f = font(style["font"], style["weight"], px * SS)
        ascent = -f.getbbox("H", anchor="ls")[1]
        # words that share tiles stand on one line, with or without a p in them
        drop = max(0, *(f.getbbox(line or "x", anchor="ls")[3] for line in (["p"] if tiles else lines)))
        step = round((ascent + drop) * 1.08)
        tall = ascent + drop + step * (len(lines) - 1) + 2 * width * SS
        wide = max(f.getlength(line) for line in lines) + 2 * width * SS
        if tiles:
            wide = w * SS
            pieces = dealt(lines[0], [(a * SS, b * SS) for a, b in tiles], f.getlength, width * SS)
            if not pieces and px <= 6:
                raise ValueError("doesn't fit its tiles")
        scale = min(1.0, w * SS / wide)
        if tiles and not pieces:
            px -= 1
            continue
        if (tall <= h * SS and scale >= 0.8) or px <= 6:
            break
        if tall <= h * SS and px <= max(7, int(style["size"]) * 0.7):
            break
        px -= 1
    full = Image.new("L", (int(wide) + 2 * SS * (not tiles), h * SS), 0)
    top = (h * SS - tall) / 2 + width * SS + ascent
    drawn = max(1, round(full.width / SS * scale))
    if tiles:
        placed = [(piece, x, top) for piece, x in pieces]
    else:
        placed = [(line, {"l": width * SS, "c": (wide - f.getlength(line)) / 2,
                          "r": wide - width * SS - f.getlength(line)}[style["align"]], top + i * step)
                  for i, line in enumerate(lines)]
    masks = []  # the letters, then the letters with each outline
    for grow in [sum(widths[:i]) for i in range(len(widths) + bool(width))]:
        mask = full.copy()
        for line, x, y in placed:
            ImageDraw.Draw(mask).text((x, y), line, fill=255, font=f, anchor="ls", stroke_width=round(grow * SS))
        masks.append(np.asarray(mask.resize((drawn, h), Image.LANCZOS)).astype(float)[..., None] / 255)
    outlines = style["outline"].split("/") if width else []
    seen = sampled(area) if "auto" in [style["fill"], *outlines] else None
    if style["fill"] == "auto":
        rows = seen[0]
    else:
        first, _, last = style["fill"].partition(">")
        a, b = (np.array(colour(c)[:3], float) for c in (first, last or first))
        rows = a + (b - a) * np.linspace(0, 1, h)[:, None]
    inks = [rows[:, None, :]] + [seen[1] if c == "auto" else np.array(colour(c)[:3], float) for c in outlines]
    rgb = np.broadcast_to(inks[-1], (h, drawn, 3)).copy()
    for ink, mask in list(zip(inks, masks))[-2::-1]:
        rgb = ink * mask + rgb * (1 - mask)
    alpha = np.maximum.reduce(masks)[..., 0]
    label = Image.fromarray(np.dstack([rgb, alpha * 255]).round().clip(0, 255).astype("uint8"), "RGBA")
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    left = {"l": 0, "c": (w - drawn) // 2, "r": w - drawn}[style["align"]]
    out.paste(label, (max(0, left), 0))
    return out, scale


def cleared(area, how):
    if how == "none":
        return area
    if how == "alpha":
        return Image.new("RGBA", area.size, (0, 0, 0, 0))
    if how.startswith("#"):
        return Image.new("RGBA", area.size, colour(how))
    a = np.asarray(area).astype(float)
    if how == "inpaint":
        # letters: whatever differs from a wide median of its surroundings
        ground = np.asarray(area.filter(ImageFilter.MedianFilter(15))).astype(float)
        a = filled_in(a, grown(np.abs(a - ground).sum(axis=2) > 60, 2))
    elif how.startswith("like:"):
        letters = [np.abs(a - np.array(colour(c), float)).sum(axis=2) < 130 for c in how[5:].split(",")]
        a = filled_in(a, grown(np.logical_or.reduce(letters), 2))
    else:
        if how == "cols":
            a = a.transpose(1, 0, 2)
        t = np.linspace(0, 1, a.shape[1])[None, :, None]
        a = a[:, :1] * (1 - t) + a[:, -1:] * t
        if how == "cols":
            a = a.transpose(1, 0, 2)
    return Image.fromarray(a.round().clip(0, 255).astype("uint8"), "RGBA")


def labels(group):
    for keys, rect, rot, style, text, clear in table(GFX / f"{group}.tsv", 6):
        for key in keys.split(","):
            yield key, tuple(map(int, rect.split(","))), rot, style, text, clear


def cut_through(solid, x, y, w, h):
    """The first edge of the rect with drawn pixels on both sides, or None: part of the old label would stay."""
    s = np.pad(solid, 1)
    x, y = x + 1, y + 1
    pairs = {"left": (s[y:y + h, x - 1], s[y:y + h, x]), "right": (s[y:y + h, x + w - 1], s[y:y + h, x + w]),
             "top": (s[y - 1, x:x + w], s[y, x:x + w]), "bottom": (s[y + h - 1, x:x + w], s[y + h, x:x + w])}
    return next((edge for edge, (a, b) in pairs.items() if (a & b).any()), None)


def draw(group):
    """{key: English texture}, [problems]"""
    images, bad = {}, []
    for key, (x, y, w, h), rot, style, text, clear in labels(group):
        im = images.setdefault(key, None) or texture(key).copy()
        images[key] = im
        if x < 0 or y < 0 or x + w > im.width or y + h > im.height:
            bad.append(f"{key} {x},{y},{w},{h}: outside the {im.width}x{im.height} texture")
            continue
        original = upright(texture(key).crop((x, y, x + w, y + h)), rot)
        area = upright(im.crop((x, y, x + w, y + h)), rot)
        if clear == "alpha" and (cut := cut_through(np.asarray(texture(key))[..., 3] > 60, x, y, w, h)):
            bad.append(f"{key} {x},{y},{w},{h}: its {cut} edge cuts through something drawn")
        if clear.startswith("copy:"):
            u, v = map(int, clear[5:].split(","))
            area = upright(texture(key).crop((u, v, u + w, v + h)), rot)
        else:
            area = cleared(area, clear)
        if text:
            try:
                words, tiles = re.fullmatch(r"(.*?)(?:@([\d -]+))?", text).groups(default="")
                first = x if rot == "0" else y
                tiles = [tuple(int(n) - first for n in tile.split("-")) for tile in tiles.split()]
                label, scale = lettering(words, area.size, styles()[style], original, tiles)
            except (KeyError, ValueError) as error:
                bad.append(f"{key} {text!r}: {error}")
                continue
            if scale < MIN_XSCALE:
                bad.append(f"{key} {text!r}: needs {scale:.2f} of its width, the limit is {MIN_XSCALE}")
            area = Image.alpha_composite(area, label)
        im.paste(laid(area, rot), (x, y))
    return images, bad


def pngs():
    """Unpacks the disc pictures and the save icons to work/gfx/png/png_<name>.png."""
    import brp
    found = {}
    for edition in ("weiss", "schwarz"):
        for name in ("ICON0", "PIC0", "PIC1"):
            found[f"{edition}_{name}"] = brp.read_disc(edition, f"/PSP_GAME/{name}.PNG")
        pack = (ROOT / f"work/unpacked/{SAVE_ICONS[edition]}.dat").read_bytes()
        for m in re.finditer(rb"\x89PNG\r\n\x1a\n", pack):
            found[f"{edition}_save_{m.start():X}"] = pack[m.start():pack.index(b"IEND", m.start()) + 8]
    found["install"] = brp.read_disc("weiss", "/PSP_GAME/INSDIR/ICON0.PNG")
    (WORK / "png").mkdir(parents=True, exist_ok=True)
    for name, data in found.items():
        (WORK / "png" / f"png_{name}.png").write_bytes(data)
    print(f"{len(found)} pictures")


def survey():
    """Keys of the survey that need English or a reason."""
    keys = []
    for line in (ROOT / "docs/re/graphics.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        _, category, cell, _ = line.split("\t")
        if category in ("ui", "sign", "png"):
            keys += re.split("[ ,]+", cell)
    return list(dict.fromkeys(keys))


def groups():
    return sorted(p.stem for p in GFX.glob("*.tsv") if p.stem not in ("styles", "kept", "not_cards", "rects_ok"))


def check():
    kept = {key: why for key, why in table(GFX / "kept.tsv", 2)}
    drawn = {}
    bad = []
    for group in groups():
        for key, *_ in labels(group):
            if drawn.setdefault(key, group) != group:
                bad.append(f"{key}: in both {drawn[key]} and {group}")
        bad += [f"{group}: {p}" for p in draw(group)[1]]
    todo = [k for k in survey() if k not in kept and k not in drawn]
    bad += [f"{k}: drawn and kept" for k in kept if k in drawn]
    print(*bad, sep="\n", end="\n" * bool(bad))
    print(f"{len(drawn)} textures drawn, {len(kept)} kept, {len(todo)} to do, {len(bad)} problems")
    if todo:
        print("to do:", *todo[:20])
    return 1 if bad or todo else 0


def on_grey(im, zoom):
    im = im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)
    ground = Image.new("RGBA", im.size, (90, 110, 130, 255))
    return Image.alpha_composite(ground, im)


def main(argv):
    what, args = argv[0], argv[1:]
    if what == "draw":
        failed = False
        for group in args:
            images, bad = draw(group)
            for key, im in images.items():
                old, new = on_grey(texture(key), 2), on_grey(im, 2)
                sheet = Image.new("RGB", (old.width + new.width + 8, old.height), "red")
                sheet.paste(old.convert("RGB"), (0, 0))
                sheet.paste(new.convert("RGB"), (old.width + 8, 0))
                for folder, picture in (("en", im), ("cmp", sheet)):
                    (WORK / folder).mkdir(parents=True, exist_ok=True)
                    picture.save(WORK / folder / f"{key}.png")
            print(*bad, sep="\n", end="\n" * bool(bad))
            print(f"{group}: {len(images)} textures, {len(bad)} problems")
            failed |= bool(bad)
        return int(failed)
    if what == "boxes":
        im = texture(args[0])
        for x0, y0, x1, y1 in islands(grown(np.asarray(im)[..., 3] > 40, 3)):
            x, y = max(0, x0 + 2), max(0, y0 + 2)
            print(f"{x},{y},{min(im.width, x1 - 2) - x},{min(im.height, y1 - 2) - y}")
        return 0
    if what == "grid":
        zoom = int(args[1]) if len(args) > 1 else 3
        im = on_grey(texture(args[0]), zoom)
        pen = ImageDraw.Draw(im)
        for x in range(0, im.width // zoom, 16):
            pen.line([(x * zoom, 0), (x * zoom, im.height)], fill=(255, 255, 0, 255) if x % 64 == 0 else (0, 0, 0, 255))
            pen.text((x * zoom + 1, 0), str(x), fill=(255, 255, 0, 255))
        for y in range(0, im.height // zoom, 16):
            pen.line([(0, y * zoom), (im.width, y * zoom)], fill=(255, 255, 0, 255) if y % 64 == 0 else (0, 0, 0, 255))
            pen.text((1, y * zoom), str(y), fill=(255, 255, 0, 255))
        (WORK / "grid").mkdir(parents=True, exist_ok=True)
        im.convert("RGB").save(WORK / "grid" / f"{args[0]}.png")
        return 0
    if what == "pngs":
        return pngs()
    return check() if what == "check" else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["check"]))

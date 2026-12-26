"""Does old lettering stick out of a label's rect (gfx/*.tsv)? The skill's rectcover.spill on every redrawn texture.

  rects.py                 the rects whose drawn pixels run on outside every rect of their texture, not yet looked at
  rects.py sheet OUT.png   those, original left and English right, 4x, the rects outlined

gfx/rects_ok.tsv (key, rect, what is outside) lists the ones looked at: art, a frame, a glow, another picture."""
import collections
import sys

import numpy as np
from PIL import Image, ImageDraw

import gfx

sys.path.append(str(gfx.Path(gfx.SKILL) / "scripts"))
import rectcover  # noqa: E402

PAD, DIFF = 4, 40


def rects():
    """{key: [(x, y, w, h)]} of every label table."""
    out = collections.defaultdict(list)
    for group in gfx.groups():
        for key, rect, *_ in gfx.labels(group):
            out[key].append(rect)
    return out


def shown(key):
    """The pixels as they are seen: colour weighted by alpha, and alpha."""
    a = np.asarray(gfx.texture(key)).astype(np.int32)
    a = np.dstack((a[..., :3] * a[..., 3:] // 255, a[..., 3]))
    return [[tuple(p) for p in row] for row in a.tolist()]


def ring(key, rect, grown):
    """The pixels of the covering rect in no label's rect that differ from a margin's commonest colour: the run-out."""
    found = rects()[key]
    px = shown(key)
    around = [px[j][i] for i in range(grown[0], grown[0] + grown[2]) for j in range(grown[1], grown[1] + grown[3])
              if not any(a <= i < a + c and b <= j < b + d for a, b, c, d in found)]
    if not around:
        return []
    ground = collections.Counter(px[j][i] for j in range(max(rect[1] - PAD, 0), min(rect[1] + rect[3] + PAD, len(px)))
                                 for i in range(max(rect[0] - PAD, 0), min(rect[0] + rect[2] + PAD, len(px[0])))
                                 ).most_common(1)[0][0]
    return [(i, j) for i in range(grown[0], grown[0] + grown[2]) for j in range(grown[1], grown[1] + grown[3])
            if not any(a <= i < a + c and b <= j < b + d for a, b, c, d in found)
            and max(abs(p - q) for p, q in zip(px[j][i], ground)) > DIFF]


def sticking():
    """[(key, rect, covering rect)] where ink joined to the rect's runs out of it and into no other rect."""
    seen = {(key, rect) for key, rect, _ in gfx.table(gfx.GFX / "rects_ok.tsv", 3)}
    out = []
    for key, found in rects().items():
        px = shown(key)
        for x, y, w, h in found:
            left, right, top, bottom, art = rectcover.spill(px, (x, y, w, h), PAD, DIFF)
            if art or not (left or right or top or bottom):
                continue
            grown = (x - left, y - top, w + left + right, h + top + bottom)
            ring = [(i, j) for i in range(grown[0], grown[0] + grown[2]) for j in range(grown[1], grown[1] + grown[3])
                    if not any(a <= i < a + c and b <= j < b + d for a, b, c, d in found)]
            if ring and (key, f"{x},{y},{w},{h}") not in seen:
                out.append((key, (x, y, w, h), grown))
    return out


def sheet(path, found, wide=1600):
    cells = []
    for key, (x, y, w, h), (gx, gy, gw, gh) in found:
        box = (max(gx - 6, 0), max(gy - 6, 0), gx + gw + 6, gy + gh + 6)
        zoom = min(4, max(1, (wide // 2 - 4) // (box[2] - box[0])))
        pair = []
        for im in (gfx.texture(key), Image.open(gfx.WORK / "en" / f"{key}.png").convert("RGBA")):
            part = gfx.on_grey(im.crop(box), zoom).convert("RGB")
            ImageDraw.Draw(part).rectangle([(x - box[0]) * zoom, (y - box[1]) * zoom,
                                            (x + w - box[0]) * zoom - 1, (y + h - box[1]) * zoom - 1], outline=(255, 255, 0))
            pair.append(part)
        marked = pair[1].copy()  # the third picture: the pixels in question in magenta
        for i, j in ring(key, (x, y, w, h), (gx, gy, gw, gh)):
            ImageDraw.Draw(marked).rectangle([(i - box[0]) * zoom, (j - box[1]) * zoom,
                                              (i - box[0] + 1) * zoom - 1, (j - box[1] + 1) * zoom - 1], fill=(255, 0, 255))
        pair.append(marked)
        cell = Image.new("RGB", (pair[0].width * 3 + 8, pair[0].height + 12), "black")
        for n, part in enumerate(pair):
            cell.paste(part, (n * (part.width + 4), 12))
        ImageDraw.Draw(cell).text((1, 0), f"{len(cells)} {key} {x},{y},{w},{h}", fill="white")
        cells.append(cell)
    x = y = row = 0
    places = []
    for cell in cells:
        if x + cell.width > wide and x:
            x, y, row = 0, y + row + 6, 0
        places.append((x, y))
        x, row = x + cell.width + 10, max(row, cell.height)
    page = Image.new("RGB", (max(wide, max(c.width for c in cells)), y + row), (120, 0, 0))
    for cell, at in zip(cells, places):
        page.paste(cell, at)
    page.save(path)


def main(argv):
    found = sticking()
    if argv[:1] == ["sheet"]:
        sheet(argv[1], found)
    else:
        for key, rect, grown in found:
            print(f"{key} {rect}: its pixels run on to {grown}")
    print(f"{len(found)} rects to look at in {len({f[0] for f in found})} textures")
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

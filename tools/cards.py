"""English card faces, drawn from the translated card strings (D10 in docs/decisions.md).

The large picture (182x256 of a 256x256 texture) is redrawn: name plate, trait plates, and the flavor and ability panel,
which is laid over a blurred copy of what was there. The medium picture (91x128 of 128x128) is that one at half size.
Climax cards lie on their side: their panel, name plate and flavor run down the left edge.

  cards.py draw [CODE...]   work/gfx/cards/<code>.png (default: every card), prints the texts that got too small
  cards.py sheet OUT CODE.. Japanese and English side by side, 2x
"""
import functools
import json
import re
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
import brp  # noqa: E402
import eboot  # noqa: E402
import textcodec  # noqa: E402
from gfx import FONTS, SS, gim  # noqa: E402

W, H = 182, 256
ICONS = {"{i:ea40}": "AUTO", "{i:ea41}": "CONT", "{i:ea42}": "ACT", "{i:ea43}": "COUNTER", "{i:ea45}": "STAND",
         "{i:ea46}": "REST", "{i:ea47}": "REVERSE"}


@functools.cache
def deck():
    """{code: {name, flavor, type, color, traits, abilities, jp: the Japanese flavor and abilities}} in English."""
    elf = eboot.Elf(eboot.load())
    refs = elf.refs()
    english = {}  # by the Japanese: a text that occurs twice has one entry, under the first place's id
    for path in (ROOT / "script").rglob("*.json"):
        english.update((e["jp"], e["en"]) for e in json.loads(path.read_text(encoding="utf-8")))
    rules = [textcodec.decode(raw) for raw, _ in eboot.abilities(elf, refs)]
    out = {}
    for at, fields in eboot.cards(elf, refs):
        _, code, name, _, kind, _, *traits, flavor = (textcodec.decode(elf.cstr(f)).strip("　") for f in fields)
        own = [rules[n - 1] for n in struct.unpack_from("<4h", elf.data, elf.offset(at) + 0x2C) if n > 0]

        def text(jp):
            return english.get(jp, jp)  # not in script/: already Latin

        out[code] = {"name": text(name), "flavor": text(flavor), "traits": [text(t) for t in traits if t],
                     "type": kind, "abilities": [text(r) for r in own], "jp": (flavor, own)}
    return out


def picture(code, size="L"):
    """The card's texture file (work/unpacked), or None."""
    base = code.replace("/", "_").replace("-", "_")
    name = brp.name_hash(f"CARD/{base[:2]}/{base}_{size}/{base}_{size}.GIM")
    return next((ROOT / "work/unpacked").glob(f"{name:08x}.*"), None)


def opened(path):
    data = path.read_bytes()
    w, h, rows = gim.to_rgba(data, gim.parse(data)[0])
    return Image.frombytes("RGBA", (w, h), b"".join(rows))


@functools.cache
def font(name, size):
    f = ImageFont.truetype(str(FONTS / name), size)
    if "wght" in name:
        f.set_variation_by_axes([700])
    return f


def runs(text, f):
    """(piece of text, its font): the signs the Latin fonts lack come from M PLUS."""
    for part in re.split(r"([☆★♪→◇≦≧]+)", text):
        if part:
            yield part, font("MPLUS1p-Bold.ttf", f.size) if part[0] in "☆★♪→◇≦≧" else f


def length(text, f):
    return sum(g.getlength(part) for part, g in runs(text, f))


def write(draw, x, y, text, f, **look):
    for part, g in runs(text, f):
        draw.text((x, y), part, font=g, anchor="ls", **look)
        x += g.getlength(part)


def wrapped(text, f, width):
    lines = []
    for part in text.split("{br}"):
        line = ""
        for word in part.split():
            if line and length(f"{line} {word}", f) > width:
                lines.append(line)
                line = word
            else:
                line = f"{line} {word}".strip()
        lines.append(line)
    return lines


def plain(text):
    for code, word in ICONS.items():
        text = text.replace(code, f"[{word}]" if word in ("AUTO", "CONT", "ACT", "COUNTER") else word)
    return re.sub(r"\{[^}]*\}", "", text.replace("{br}", " ")).replace("<<", "«").replace(">>", "»")


def one_line(im, box, text, fontname, size, fill, stroke=None):
    """Text centred in box (x, y, w, h), narrowed to fit."""
    x, y, w, h = box
    f = font(fontname, size * SS)
    pad = 2 * SS if stroke else 0
    layer = Image.new("RGBA", (int(length(text, f)) + 2 * pad + SS, h * SS), (*(stroke or fill), 0))
    middle = h * SS / 2 - (f.getbbox("H", anchor="ls")[1]) / 2
    write(ImageDraw.Draw(layer), pad, middle, text, f, fill=(*fill, 255),
          stroke_width=SS // 2 if stroke else 0, stroke_fill=(*(stroke or fill), 255))
    wide = min(w, max(1, layer.width // SS))
    layer = layer.resize((wide, h), Image.LANCZOS)
    im.alpha_composite(layer, (x + (w - wide) // 2, y))


def plate(im, box):
    """Clears a plate: every row becomes its darkest-to-middle ground, the letters being the outliers."""
    x, y, w, h = box
    a = np.asarray(im).copy()
    area = a[y:y + h, x:x + w, :3].astype(int)
    a[y:y + h, x:x + w, :3] = np.median(np.sort(area, axis=1)[:, :], axis=1)[:, None, :]
    im.paste(Image.fromarray(a, "RGBA"))


def heights(jp, width):
    """(flavor, ability) height in pixels of the Japanese text, estimated from its letters."""
    flavor, abilities = jp

    def cells(text):
        text = re.sub(r"\{i:[^}]*\}", "■", text.replace("{br}", ""))
        return sum(0.55 if ord(c) < 128 else 1 for c in text)

    rows = sum(int(-(-cells(a) // (width / 5.25))) for a in abilities)
    return (8 * (flavor.count("{br}") + 1) + 2 if flavor else 0), (round(6.1 * rows) + 5 if rows else 0)


def panel(im, box, share):
    """A light panel over the blurred ground."""
    x, y, w, h = box
    area = im.crop((x, y, x + w, y + h)).convert("RGB")
    ground = area.resize((max(1, w // 24), max(1, h // 8)), Image.BOX).resize((w, h), Image.BICUBIC)
    im.paste(Image.blend(ground, Image.new("RGB", (w, h), (255, 255, 255)), share), (x, y))


def paragraph(im, box, blocks, fontname, limit, centred=False):
    """Blocks of text, one under the other, at the largest size that fits; -> the size."""
    x, y, w, h = box
    for size in [n / 4 for n in range(int(limit * 4), 11, -1)]:
        f = font(fontname, round(size * SS))
        lines = [line for b in blocks for line in wrapped(b, f, (w - 4) * SS)]
        step = size * 0.98
        if len(lines) * step <= h - 1:
            break
    layer = Image.new("RGBA", (w * SS, h * SS), (16, 16, 24, 0))
    top = (h - len(lines) * step) / 2 * SS
    for i, line in enumerate(lines):
        left = (w * SS - length(line, f)) / 2 if centred else 2 * SS
        write(ImageDraw.Draw(layer), left, top + (i + 0.8) * step * SS, line, f, fill=(16, 16, 24, 255))
    im.alpha_composite(layer.resize((w, h), Image.LANCZOS), (x, y))
    return size


def face(code):
    """(the large English picture, [notes])"""
    card = deck()[code]
    whole = opened(picture(code))
    im = whole.crop((0, 0, W, H))
    climax = card["type"] == "CX"
    if climax:
        im = im.rotate(90, expand=True)
    w, h = im.size
    if climax:  # name plate right of the panel, both at the bottom
        name, inside, bottom, left = (150, h - 23, 82, 10), 87, h - 8, 6
    else:
        event = card["type"] == "EV"
        name, inside, bottom, left = (70, 232, 78, 12) if event else (60, 226, 88, 10), W - 18, 224, 9
        if event:
            bottom = 226
    notes = []
    flavor, ability = heights(card["jp"], inside)
    plate(im, name)
    one_line(im, name, card["name"], "Grenze-wght.ttf", 11, (255, 255, 255), (40, 24, 40))
    if not climax:
        for box, trait in zip([(86, 239, 37, 7), (128, 239, 37, 7)][2 - len(card["traits"]):], card["traits"]):
            plate(im, box)
            one_line(im, box, trait, "FiraSansCondensed-Bold.ttf", 7, (24, 16, 0))
    if ability:
        box = (left, bottom - ability, inside, ability)
        panel(im, box, 0.86)
        size = paragraph(im, box, [plain(a) for a in card["abilities"]], "FiraSansExtraCondensed-Medium.ttf", 7)
        if size < 4.5:
            notes.append(f"{code}: ability at {size} px")
    if flavor and card["flavor"]:
        text, look = card["flavor"].replace("{br}", " "), "FiraSansCondensed-Medium.ttf"
        x, wide, low = (100, 148, h - 25) if climax else (left, inside, bottom - ability - (1 if ability else 0))
        flavor = max(flavor, round(6.5 * len(wrapped(text, font(look, round(6.5 * SS)), (wide - 4) * SS))) + 2)
        box = (x, low - flavor, wide, flavor)
        panel(im, box, 0.6)
        size = paragraph(im, box, [text], look, 8, True)
        if size < 5:
            notes.append(f"{code}: flavor at {size} px")
    if climax:
        im = im.rotate(-90, expand=True)
    whole.paste(im, (0, 0))
    return whole, notes


def main(argv):
    if argv[0] == "draw":
        out = ROOT / "work/gfx/cards"
        out.mkdir(parents=True, exist_ok=True)
        done = 0
        for code in argv[1:] or deck():
            if picture(code):
                im, notes = face(code)
                im.save(out / f"{code.replace('/', '_')}.png")
                done += 1
                print(*notes, sep="\n", end="\n" * bool(notes))
        print(f"{done} cards")
        return 0
    if argv[0] == "sheet":
        pairs = [(opened(picture(c)), face(c)[0]) for c in argv[2:]]
        cols = 3
        sheet = Image.new("RGB", (cols * (4 * W + 12), -(-len(pairs) // cols) * (2 * H + 6)))
        for i, pair in enumerate(pairs):
            for j, im in enumerate(pair):
                big = im.crop((0, 0, W, H)).resize((2 * W, 2 * H), Image.LANCZOS).convert("RGB")
                sheet.paste(big, (i % cols * (4 * W + 12) + j * 2 * W, i // cols * (2 * H + 6)))
        sheet.save(argv[1])
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["draw"]))

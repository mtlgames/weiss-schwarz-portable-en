"""English card faces, drawn from the translated card strings (D10 in docs/decisions.md).

Redrawn: name plate, trait plates, and the flavor and ability panel, laid over a blurred copy of what was there, in
- the large picture: 182x256 of a 256x256 texture; climax cards lie on their side in it;
- the medium picture (91x128 of 128x128): the large one at half size;
- the climax animations (CLIMAX/../DEMOCLIMAX.GMO): the upright card at double size in a 512x512 texture, or only its
  lower part as an overlay on its side (128x512).
KW/W11-048's animation cuts the texts apart: its pieces are rows in gfx/cards.tsv. The 32x32 pictures stay as they are.

  cards.py draw [CODE...]   work/gfx/en/<texture key>.png (default: every card), prints the texts that got too small
  cards.py sheet OUT CODE.. Japanese and English side by side, 2x; CODE:cx for the card's climax animation
  cards.py check            every card text is English, every card picture belongs to a card
"""
import functools
import json
import re
import struct
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
import brp  # noqa: E402
import eboot  # noqa: E402
import textcodec  # noqa: E402
from gfx import FONTS, SS, texture  # noqa: E402

W, H = 182, 256
OUT = ROOT / "work/gfx/en"
ICONS = {"{i:ea40}": "AUTO", "{i:ea41}": "CONT", "{i:ea42}": "ACT", "{i:ea43}": "COUNTER", "{i:ea45}": "STAND",
         "{i:ea46}": "REST", "{i:ea47}": "REVERSE", "{i:ea49}": "RETURN", "{i:ea4a}": "POOL", "{i:ea4b}": "COMEBACK",
         "{i:ea4c}": "DRAW", "{i:ea4d}": "SHOT", "{i:ea4e}": "TREASURE"}
SUFFIXES = ("V1", "SP", "SR", "R", "S")  # picture files of the same card under a longer name
SIGNS = "☆★♪→◇≦≧"  # not in the Latin fonts
# climax animations: scale, left edge and bottom edge of the card in the texture
WHOLE, STRIP = (2, 0, 368), (2, 14, 116)
OTHER = dict.fromkeys(("IM_S07_074", "IM_S07_074SP", "ID_W10_099"), (1.925, 1.5, 517))  # no flavor line in these
BY_HAND = {"KW_W11_048"}


@functools.cache
def deck():
    """{code: {name, flavor, type, traits, abilities, jp: the Japanese flavor and abilities}} in English."""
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


@functools.cache
def keys():
    """{hash of a file's path: [keys of the textures in it]} (a copy goes by its first occurrence's key)."""
    out = defaultdict(list)
    for line in (ROOT / "work/gim/index.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        _, source, _, _, _, key = line.split("\t")
        out[int(re.split(r"[\\/]", source)[-1].split(".")[0], 16)].append(key)
    return out


def files(base):
    """{"L", "M", "climax": texture keys} of a picture name such as NA_W12_105."""
    paths = {size: f"CARD/{base[:2]}/{base}_{size}/{base}_{size}.GIM" for size in "LM"}
    paths["climax"] = f"CLIMAX/{base[:2]}/{base}/DEMOCLIMAX.GMO"
    return {kind: keys().get(brp.name_hash(path), []) for kind, path in paths.items()}


@functools.cache
def pictures():
    """{picture name: card code} for every card."""
    exact = {code.replace("/", "_").replace("-", "_").upper(): code for code in deck()}
    out = {base: code for base, code in exact.items() if files(base)["L"]}
    for base, code in sorted(exact.items(), key=lambda e: len(e[0])):  # FS_S03_004SR: of 004S, not of 004
        out.update((base + s, code) for s in SUFFIXES if base + s not in exact and any(files(base + s).values()))
    return out


@functools.cache
def font(name, size):
    f = ImageFont.truetype(str(FONTS / name), size)
    if "wght" in name:
        f.set_variation_by_axes([700])
    return f


def runs(text, f):
    """(piece of text, its font): the signs the Latin fonts lack come from M PLUS."""
    for part in re.split(f"([{SIGNS}]+)", text):
        if part:
            yield part, font("MPLUS1p-Bold.ttf", f.size) if part[0] in SIGNS else f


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
    f = font(fontname, round(size * SS))
    pad = 2 * SS if stroke else 0
    layer = Image.new("RGBA", (int(length(text, f)) + 2 * pad + SS, h * SS), (*(stroke or fill), 0))
    middle = h * SS / 2 - (f.getbbox("H", anchor="ls")[1]) / 2
    write(ImageDraw.Draw(layer), pad, middle, text, f, fill=(*fill, 255),
          stroke_width=round(size * SS / 22) if stroke else 0, stroke_fill=(*(stroke or fill), 255))
    wide = min(w, max(1, layer.width // SS))
    layer = layer.resize((wide, h), Image.LANCZOS)
    im.alpha_composite(layer, (x + (w - wide) // 2, y))


def plate(im, box):
    """Clears a plate: every row becomes its middle colour, the letters being the outliers."""
    x, y, w, h = box
    a = np.asarray(im).copy()
    a[y:y + h, x:x + w, :3] = np.median(a[y:y + h, x:x + w, :3], axis=1)[:, None, :]
    im.paste(Image.fromarray(a, "RGBA"))


def heights(jp, width):
    """(flavor, ability) height in pixels of the Japanese text on the large card, estimated from its letters."""
    flavor, abilities = jp

    def cells(text):
        text = re.sub(r"\{i:[^}]*\}", "■", text.replace("{br}", ""))
        return sum(0.55 if ord(c) < 128 else 1 for c in text)

    rows = sum(int(-(-cells(a) // (width / 5.25))) for a in abilities)
    return (8 * (flavor.count("{br}") + 1) + 2 if flavor else 0), (round(6.1 * rows) + 5 if rows else 0)


def panel(im, box, share):
    """A light panel over the blurred ground; see-through where the ground is."""
    x, y, w, h = box
    area = im.crop((x, y, x + w, y + h))
    ground = area.resize((max(1, w // 24), max(1, h // 8)), Image.BOX).resize((w, h), Image.BICUBIC)
    light = Image.blend(ground.convert("RGB"), Image.new("RGB", (w, h), (255, 255, 255)), share)
    light.putalpha(ground.getchannel("A").point(lambda a: max(a, round(share * 255))))
    im.paste(light, (x, y))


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


def letter(im, code, k=1, left=0, bottom=None, quote=True):
    """Draws the English texts on an upright picture of the card: k its scale to the large one; -> [notes]"""
    card = deck()[code]
    bottom = bottom or im.height

    def box(x, up, w, h):
        """Place on the large card, `up` from the card's bottom edge to the box's top."""
        return round(left + k * x), round(bottom - k * up), round(k * w), round(k * h)

    kind = card["type"]
    name, inside, x, foot = {"CX": ((150, 23, 82, 10), 87, 6, 8), "EV": ((70, 24, 78, 12), W - 18, 9, 30),
                             "CH": ((60, 30, 88, 10), W - 18, 9, 32)}[kind]
    notes = []
    flavor, ability = heights(card["jp"], inside)
    if not quote:  # other parts of the animation lie right above
        ability = min(ability, 29)
    plate(im, box(*name))
    one_line(im, box(*name), card["name"], "Grenze-wght.ttf", 11 * k, (255, 255, 255), (40, 24, 40))
    for place, trait in zip([(86, 17, 37, 7), (128, 17, 37, 7)][2 - len(card["traits"]):], card["traits"]):
        plate(im, box(*place))
        one_line(im, box(*place), trait, "FiraSansCondensed-Bold.ttf", 7 * k, (24, 16, 0))
    if ability:
        place = box(x, foot + ability, inside, ability)
        panel(im, place, 0.86)
        size = paragraph(im, place, [plain(a) for a in card["abilities"]], "FiraSansExtraCondensed-Medium.ttf", 7 * k)
        if size < 4.5 * k:
            notes.append(f"{code}: ability at {size / k:.2f} px")
    if quote and flavor and card["flavor"]:
        text, look = card["flavor"].replace("{br}", " "), "FiraSansCondensed-Medium.ttf"
        x, inside, foot = (100, 148, 25) if kind == "CX" else (x, inside, foot + ability + (1 if ability else 0))
        flavor = max(flavor, round(6.5 * len(wrapped(text, font(look, round(6.5 * SS)), (inside - 4) * SS))) + 2)
        place = box(x, foot + flavor, inside, flavor)
        panel(im, place, 0.6)
        size = paragraph(im, place, [text], look, 8 * k, True)
        if size < 5 * k:
            notes.append(f"{code}: flavor at {size / k:.2f} px")
    return notes


def face(base):
    """(the large English picture, [notes])"""
    code = pictures()[base]
    whole = texture(files(base)["L"][0]).copy()
    im = whole.crop((0, 0, W, H))
    turned = deck()[code]["type"] == "CX"
    if turned:
        im = im.rotate(90, expand=True)
    notes = letter(im, code)
    whole.paste(im.rotate(-90, expand=True) if turned else im, (0, 0))
    return whole, notes


def animation(base):
    """{key: English texture} of the climax animation: its one texture with the card's texts."""
    if base in BY_HAND:
        return {}
    textures = {key: texture(key) for key in files(base)["climax"]}
    strip = next((key for key, im in textures.items() if im.size == (128, 512)), None)
    key = strip or next((key for key, im in textures.items() if im.size == (512, 512)), None)
    if not key:
        return {}
    im = textures[key].rotate(90, expand=True) if strip else textures[key].copy()
    scale, left, bottom = STRIP if strip else OTHER.get(base, WHOLE)
    letter(im, pictures()[base], scale, left, bottom - 2 * base.startswith("BN"), base not in OTHER)
    return {key: im.rotate(-90, expand=True) if strip else im}


def draw(base):
    """Writes every texture of a card; -> (number of textures, [notes])"""
    done, notes = {}, []
    found = files(base)
    if found["L"]:
        large, notes = face(base)
        done[found["L"][0]] = large
        if found["M"]:
            medium = texture(found["M"][0]).copy()
            medium.paste(large.crop((0, 0, W, H)).resize((W // 2, H // 2), Image.LANCZOS), (0, 0))
            done[found["M"][0]] = medium
    done.update(animation(base))
    for key, im in done.items():
        im.save(OUT / f"{key}.png")
    return len(done), notes


def check():
    bad = []
    for code, card in deck().items():
        texts = [card["name"], *card["traits"], *card["abilities"], *([card["flavor"]] if card["jp"][0] else [])]
        bad += [f"{code}: a text is empty or Japanese" for t in texts if not t or re.search("[ぁ-ヿ一-鿿]", t)][:1]
    drawn = set(pictures().values())
    bad += [f"{code}: no picture" for code in deck() if code not in drawn]
    names = (line.split("\t")[1] for line in (ROOT / "work/names.tsv").read_text(encoding="utf-8").splitlines())
    known = {m[1] for n in names if (m := re.fullmatch(r"CARD/../(\w+)_L/\1_L\.GIM", n))}
    bad += [f"{base}: a picture of no card" for base in sorted(known - set(pictures()) - {"SY_W08_071"})]  # unused
    print(*bad, sep="\n", end="\n" * bool(bad))
    print(f"{len(deck())} cards, {len(pictures())} pictures, {len(bad)} problems")
    return 1 if bad else 0


def sheet(out, args, cols=4):
    pairs = []
    for arg in args:
        code, _, climax = arg.partition(":")
        for base in [b for b, c in pictures().items() if c == code]:
            new = animation(base) if climax else {files(base)["L"][0]: face(base)[0]} if files(base)["L"] else {}
            pairs += [(texture(key), im) for key, im in new.items()]
    cells = []
    for im in (im for pair in pairs for im in pair):
        im = im.rotate(90, expand=True) if im.size == (128, 512) else im.crop((0, 0, W, H)) if im.width == 256 else im
        im = im if im.width == 512 else im.resize((2 * W, 2 * H), Image.LANCZOS)
        cells.append(Image.alpha_composite(Image.new("RGBA", im.size, (90, 110, 130, 255)), im).convert("RGB"))
    rows = [cells[i:i + cols] for i in range(0, len(cells), cols)]
    page = Image.new("RGB", (max(sum(c.width + 4 for c in r) for r in rows),
                             sum(max(c.height for c in r) + 4 for r in rows)))
    y = 0
    for row in rows:
        x = 0
        for cell in row:
            page.paste(cell, (x, y))
            x += cell.width + 4
        y += max(c.height for c in row) + 4
    page.save(out)


def main(argv):
    if argv[0] == "check":
        return check()
    if argv[0] == "draw":
        OUT.mkdir(parents=True, exist_ok=True)
        bases = [b for b, code in pictures().items() if not argv[1:] or code in argv[1:]]
        with ProcessPoolExecutor(min(6, len(bases))) as pool:
            results = list(pool.map(draw, bases, chunksize=8))
        for _, notes in results:
            print(*notes, sep="\n", end="\n" * bool(notes))
        print(f"{len(bases)} pictures, {sum(n for n, _ in results)} textures")
        return 0
    if argv[0] == "sheet":
        sheet(argv[1], argv[2:])
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["check"]))

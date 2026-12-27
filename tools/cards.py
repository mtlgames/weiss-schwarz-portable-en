"""English card faces, drawn from the translated card strings (D10 in docs/decisions.md).

Redrawn: name plate, trait plates, and the flavor and ability panel, laid over a blurred copy of what was there, in
- the large picture: 182x256 of a 256x256 texture; climax cards lie on their side in it;
- the medium picture (91x128 of 128x128): the large one at half size;
- the climax animations (CLIMAX/../DEMOCLIMAX.GMO): the upright card at double size in a 512x512 texture, or only its
  lower part as an overlay on its side (128x512).
KW/W11-048's animation cuts the texts apart: its pieces are rows in gfx/cards.tsv. The 32x32 pictures stay as they are.

  cards.py draw [CODE...]   work/gfx/en/<texture key>.png (default: every card), prints the texts that got too small
  cards.py sheet OUT CODE.. Japanese and English side by side, 2x; CODE:cx for the card's climax animation
  cards.py check            every card text is English with no unknown code, every card picture belongs to a card, and
                            every other texture of a card's size has tilted cards (ASKEW) or a reason in
                            gfx/not_cards.tsv (key or archive_* and the reason)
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
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
import brp  # noqa: E402
import eboot  # noqa: E402
import textcodec  # noqa: E402
from gfx import FONTS, GFX, SS, gim, groups, labels, table, texture  # noqa: E402

W, H = 182, 256
OUT = ROOT / "work/gfx/en"
ICONS = {"{i:ea40}": "AUTO", "{i:ea41}": "CONT", "{i:ea42}": "ACT", "{i:ea43}": "COUNTER", "{i:ea45}": "STAND",
         "{i:ea46}": "REST", "{i:ea47}": "REVERSE", "{i:ea49}": "RETURN", "{i:ea4a}": "POOL", "{i:ea4b}": "COMEBACK",
         "{i:ea4c}": "DRAW", "{i:ea4d}": "SHOT", "{i:ea4e}": "TREASURE"}
SYMBOLS = {"{i:ea4f}": "♡", "{i:ea5e}": "♥", "{i:ea68}": "♥"}  # as the Japanese cards print them
SUFFIXES = ("V1", "SP", "SR", "R", "S")  # picture files of the same card under a longer name
SIGNS = "☆★♪→◇≦≧♡♥"  # not in the Latin fonts
# climax animations: scale, left edge and bottom edge of the card in the texture, left edge and width of the name field
# (between the ornaments, which the longest Japanese names touch; the plate of a strip is shorter)
WHOLE, STRIP = (2, 0, 368, 155, 82.5), (2, 14, 116, 146, 78)
# These have no flavor line. The last number: the highest ability panel, with other parts of the animation right above
OTHER = {"IM_S07_074": (1.925, 1.5, 517, 151, 80.5, 34), "IM_S07_074SP": (1.925, 1.5, 517, 151, 80.5, 34),
         "ID_W10_099": (1.925, 1.5, 517, 151, 80.5, 29), "SY_W08_075": (2.035, -4, 134, 146, 78, 34)}
BY_HAND = {"KW_W11_048"}
# Pictures with cards lying askew in them (tutorial 1 and 610), the top card first: picture name and where the corners
# (0, 0), (182, 0) and (0, 256) of its large picture lie. Found by matching features, then by least difference.
ASKEW = {
    "5093_11DEC": [("IM_S07_023", (138.67, 90.6), (138.69, 9.01), (253.28, 90.53)),
                   ("IM_S07_047", (68.31, 51.96), (145.21, 51.93), (68.32, 159.98)),
                   ("IM_S07_064", (2.35, 22.02), (79.12, 22.0), (2.39, 130.01))],
    "5093_18A8": [("IM_S07_002", (4.25, 18.18), (84.44, 4.05), (24.13, 130.79)),
                  ("IM_S07_064", (91.04, 18.72), (172.52, 18.78), (90.99, 133.11)),
                  ("IM_S07_102", (174.67, 38.63), (254.82, 52.79), (154.76, 151.37))],
    "7607_153D08": [("SI_WPR_001", (59.74, 10.41), (194.37, 8.06), (63.01, 198.88))],
    "7607_164250": [("SI_WPR_002", (59.76, 10.54), (194.38, 8.23), (63.04, 199.05))],
    "7607_422A0": [("ID_W10_014", (39.49, 11.7), (209.03, 5.77), (47.8, 249.05))],
    "7607_174798": [("BN_WSP_011", (156.25, 22.92), (210.93, 117.54), (23.76, 99.45)),
                    ("BN_WSP_025", (171.87, 96.39), (226.51, 191.0), (39.34, 172.86)),
                    ("BN_WSP_039", (188.58, 169.7), (243.24, 264.36), (56.09, 246.2)),
                    ("BN_WSP_040", (171.43, 244.03), (226.1, 338.65), (38.97, 320.52)),
                    ("BN_WSP_054", (156.15, 316.79), (210.88, 411.43), (23.66, 393.31))]}
# Sizes of card pictures; 32x32 stays (D21), and every texture of another size has its own row in graphics.tsv.
CARD_SIZES = {(128, 128), (128, 512), (256, 256), (256, 512), (512, 512)}


@functools.cache
def deck():
    """{code: {name, flavor, type, traits, abilities, jp: the Japanese flavor and abilities, jp_name, jp_traits}} in
    English."""
    elf = eboot.Elf(eboot.load())
    refs = elf.refs()
    # by the Japanese: a text that occurs twice has one entry, under the first place's id. What it is drawn as comes
    # first: 愛 is the trait "Love" and the searched name "Ai", which no card face prints.
    english, roles = {}, {}
    for path in (ROOT / "script").rglob("*.json"):
        for e in json.loads(path.read_text(encoding="utf-8")):
            if e.get("box") != "key":
                english[e["jp"]] = roles[e.get("box"), e["jp"]] = e["en"]
    rules = [textcodec.decode(raw) for raw, _ in eboot.abilities(elf, refs)]
    out = {}
    for at, fields in eboot.cards(elf, refs):
        _, code, name, _, kind, _, *traits, flavor = (textcodec.decode(elf.cstr(f)).strip("　") for f in fields)
        own = [rules[n - 1] for n in struct.unpack_from("<4h", elf.data, elf.offset(at) + 0x2C) if n > 0]

        def text(jp, box):
            return roles.get((box, jp)) or english.get(jp, jp)  # not in script/: already Latin

        traits = [t for t in traits if t]
        out[code] = {"name": text(name, "card-name"), "flavor": text(flavor, "card-flavor"),
                     "traits": [text(t, "card-trait") for t in traits], "type": kind,
                     "abilities": [text(r, "ability") for r in own], "jp": (flavor, own), "jp_name": name,
                     "jp_traits": traits}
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


def spelled(text):
    """A card text as it is lettered: the codes of the game's symbols become signs, any other code is an error."""
    for code, sign in SYMBOLS.items():
        text = text.replace(code, sign)
    text = text.replace("{br}", " ")
    if "{" in text or "}" in text:
        raise ValueError(f"a code no card can show: {text}")
    return text


def plain(text):
    """An ability as it is lettered: rule icons become words."""
    for code, word in ICONS.items():
        text = text.replace(code, f"[{word}]" if word in ("AUTO", "CONT", "ACT", "COUNTER") else word)
    return spelled(text).replace("<<", "«").replace(">>", "»")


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


def plate(im, box, percent=50):
    """Clears a plate: every row becomes its middle colour, the letters being the outliers; dark kanji can fill more
    than half a row of a small light plate, so those take a lighter one."""
    x, y, w, h = box
    a = np.asarray(im).copy()
    a[y:y + h, x:x + w, :3] = np.percentile(a[y:y + h, x:x + w, :3], percent, axis=1)[:, None, :]
    im.paste(Image.fromarray(a, "RGBA"))


def cells(text):
    """Width of a Japanese text in full-width letters."""
    text = re.sub(r"\{i:[^}]*\}", "■", text.replace("{br}", ""))
    return sum(0.55 if ord(c) < 128 else 1 for c in text)


def heights(jp, width):
    """(flavor, ability) height in pixels of the Japanese text on the large card, estimated from its letters."""
    flavor, abilities = jp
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


def small_print(im, box, k):
    """Whether the name has a reading in small letters above it: ink in the top row of its field, else one colour."""
    x, y, w, _ = box
    rows = np.asarray(im.crop((x, y, x + w, y + round(k))).convert("RGB"), np.int16).min(axis=2)
    return (np.abs(rows - np.median(rows, axis=1)[:, None]) > 40).sum(axis=1).max() > 4 * k


def letter(im, code, k=1, left=0, bottom=None, start=155, wide=82, room=None, strip=False):
    """Draws the English texts on an upright picture of the card, k its scale to the large one, start and wide a climax
    card's name field, room the height for its abilities where it has no quote; -> [notes]"""
    card = deck()[code]
    bottom = bottom or im.height

    def box(x, up, w, h):
        """Place on the large card, `up` from the card's bottom edge to the box's top."""
        return round(left + k * x), round(bottom - k * up), round(k * w), round(k * h)

    kind = card["type"]
    name, inside, x, foot = {"CX": ((start, 23, wide, 10), 87, 6, 8), "EV": ((63, 24, 82, 12), W - 18, 9, 30),
                             "CH": ((63, 30, 82, 10), W - 18, 9, 32)}[kind]
    notes = []
    flavor, ability = heights(card["jp"], inside)
    if room:
        ability = min(ability, room)
    elif ability:  # a long English text gets a taller panel, not smaller letters than 4.5 px
        f = font("FiraSansExtraCondensed-Medium.ttf", round(4.5 * SS))
        rows = sum(len(wrapped(plain(a), f, (inside - 4) * SS)) for a in card["abilities"])
        ability = max(ability, int(rows * 4.5 * 0.98) + 3)
    rules, field = box(x, foot + ability, inside, ability), box(*name)
    above = max(1, round(3 * k) - 2) if small_print(im, field, k) else 0
    below = 1 if kind == "CH" else 2 * (k > 1.2)  # the last rows of the letters and of their shadow
    plate(im, (field[0], field[1] - above, field[2], field[3] + above + below), 38)
    one_line(im, field, spelled(card["name"]), "Grenze-wght.ttf", 11 * k, (255, 255, 255), (40, 24, 40))
    for place, trait in zip([(86, 17, 37, 7), (128, 17, 37, 7)][2 - len(card["traits"]):], card["traits"]):
        plate(im, box(*place), 80)
        one_line(im, box(*place), spelled(trait),"FiraSansCondensed-Bold.ttf", 7 * k, (24, 16, 0))
    if not room and flavor and card["flavor"]:
        text, look = spelled(card["flavor"]),"FiraSansCondensed-Medium.ttf"
        long = max(cells(row) for row in card["jp"][0].split("{br}")) >= 22  # stands out of the usual panel on both sides
        if kind != "CX":
            foot += ability + (1 if ability else 0)
            ground = x, inside
        elif strip:  # the screen ends where the name plate does, so the text does too
            x, inside, foot = 94, 138, 25
            ground = (88, 160) if long else (94, 154)
        else:
            x, inside, foot = (97, 157, 25) if long else (100, 148, 25)
            ground = x, inside
        flavor = max(flavor, round(6.5 * len(wrapped(text, font(look, round(6.5 * SS)), (inside - 4) * SS))) + 2)
        place = box(x, foot + flavor, inside, flavor)
        panel(im, box(ground[0], foot + flavor, ground[1], flavor), 0.6)
        size = paragraph(im, place, [text], look, 8 * k, True)
        if size < 5 * k:
            notes.append(f"{code}: flavor at {size / k:.2f} px")
    if ability:  # after the quote, whose panel can reach under this one
        panel(im, rules, 0.86)
        size = paragraph(im, rules, [plain(a) for a in card["abilities"]], "FiraSansExtraCondensed-Medium.ttf", 7 * k)
        if size < 4.5 * k:
            notes.append(f"{code}: ability at {size / k:.2f} px")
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


def climax(base):
    """(key, whether it is a strip) of the climax animation's texture with the card's texts; (None, False) if none."""
    if base in BY_HAND:
        return None, False
    sizes = {key: texture(key).size for key in files(base)["climax"]}
    strip = next((key for key, size in sizes.items() if size == (128, 512)), None)
    return strip or next((key for key, size in sizes.items() if size == (512, 512)), None), bool(strip)


def animation(base):
    """{key: English texture} of the climax animation."""
    key, strip = climax(base)
    if not key:
        return {}
    im = texture(key).rotate(90, expand=True) if strip else texture(key).copy()
    scale, left, bottom, *rest = OTHER.get(base, STRIP if strip else WHOLE)
    letter(im, pictures()[base], scale, left, bottom - 2 * base.startswith("BN"), *rest, strip=strip)
    return {key: im.rotate(-90, expand=True) if strip else im}


def askew(key):
    """The picture with its tilted cards in English: only what the English face changed is laid over the original."""
    im, sharp = texture(key).copy(), 4
    size = im.width * sharp, im.height * sharp
    above = Image.new("L", size, 0)
    for base, (x0, y0), (x1, y1), (x2, y2) in ASKEW[key]:
        old = texture(files(base)["L"][0]).crop((0, 0, W, H))
        new = face(base)[0].crop((0, 0, W, H))
        changed = np.abs(np.asarray(old, np.int16) - np.asarray(new, np.int16))[..., :3].max(axis=2) > 6
        mask = Image.fromarray((changed * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
        to_page = np.array([[(x1 - x0) / W, (x2 - x0) / H, x0], [(y1 - y0) / W, (y2 - y0) / H, y0], [0, 0, 1]])
        from_page = np.linalg.inv(np.diag([sharp, sharp, 1]) @ to_page)[:2].ravel()
        big = new.convert("RGB").transform(size, Image.AFFINE, tuple(from_page), Image.BICUBIC)
        seen = mask.transform(size, Image.AFFINE, tuple(from_page), Image.BILINEAR)
        big.putalpha(ImageChops.subtract(seen, above))
        layer = big.resize(im.size, Image.BOX)
        layer.putalpha(ImageChops.darker(layer.getchannel("A"), im.getchannel("A")))
        im.alpha_composite(layer)
        corners = [(x0, y0), (x1, y1), (x1 + x2 - x0, y1 + y2 - y0), (x2, y2)]
        corners = [(x * sharp, y * sharp) for x, y in corners]
        pen = ImageDraw.Draw(above)
        pen.polygon(corners, fill=255)
        pen.line([*corners, corners[0]], fill=255, width=4 * sharp)  # the light edge around the card
    return im


def loose():
    """Textures as large as a card's that belong to no card: each must be drawn, in ASKEW or explained."""
    own = {key for base in pictures() for found in files(base).values() for key in found}
    named = {key for group in groups() for key, *_ in labels(group)} | {key for key, _ in table(GFX / "kept.tsv", 2)}
    seen = {line.split("\t")[5] for line in (ROOT / "work/gim/index.tsv").read_text(encoding="utf-8").splitlines()[1:]}
    out = []
    for key in sorted(seen - own - named):
        data = (ROOT / f"work/gim/{key}.gim").read_bytes()
        im = gim.parse(data)[0]
        if (im.w, im.h) in CARD_SIZES:
            out.append(key)
    return out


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


def expected():
    """The texture keys `draw` writes for all cards, from the card mappings alone: nothing is drawn."""
    out = set(ASKEW)
    for base in pictures():
        found = files(base)
        if found["L"]:
            out.add(found["L"][0])
            out.update(found["M"][:1])
        out.add(climax(base)[0])
    return out - {None}


def check():
    bad = []
    for code, card in deck().items():
        texts = [card["name"], *card["traits"], *card["abilities"], *([card["flavor"]] if card["jp"][0] else [])]
        bad += [f"{code}: a text is empty or Japanese" for t in texts if not t or re.search("[ぁ-ヿ一-鿿]", t)][:1]
        for look, some in ((plain, card["abilities"]), (spelled, [card["name"], card["flavor"], *card["traits"]])):
            for t in some:
                try:
                    look(t)
                except ValueError as error:
                    bad.append(f"{code}: {error}")
    drawn = set(pictures().values())
    bad += [f"{code}: no picture" for code in deck() if code not in drawn]
    names = (line.split("\t")[1] for line in (ROOT / "work/names.tsv").read_text(encoding="utf-8").splitlines())
    known = {m[1] for n in names if (m := re.fullmatch(r"CARD/../(\w+)_L/\1_L\.GIM", n))}
    bad += [f"{base}: a picture of no card" for base in sorted(known - set(pictures()) - {"SY_W08_071"})]  # unused
    reasons = {pattern: why for pattern, why in table(GFX / "not_cards.tsv", 2)}
    other = loose()
    bad += [f"{key}: as large as a card's picture, neither drawn nor in gfx/not_cards.tsv" for key in other
            if key not in ASKEW and key not in reasons and key.split("_")[0] + "_*" not in reasons]
    bad += [f"{key}: drawn askew, not among the textures" for key in ASKEW if key not in other]
    print(*bad, sep="\n", end="\n" * bool(bad))
    print(f"{len(deck())} cards, {len(pictures())} pictures, {len(ASKEW)} pictures with tilted cards, "
          f"{len(other) - len(ASKEW)} without cards, {len(bad)} problems")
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
        tilted = [key for key, lying in ASKEW.items() if {base for base, *_ in lying} & set(bases)]
        for key in tilted:
            askew(key).save(OUT / f"{key}.png")
        print(f"{len(bases)} pictures, {sum(n for n, _ in results) + len(tilted)} textures")
        return 0
    if argv[0] == "sheet":
        sheet(argv[1], argv[2:])
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["check"]))

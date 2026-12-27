"""The game's glyph fonts (FONT/*.PGF, not Sony's format; docs/re/text.md): read, write, narrow the Latin letters.

    python -X utf8 tools/gamefont.py OUT.png "text"     every font: original, English and narrow letters, for a look

Layout: u16 0x1001, u16 0, u16 height, u16 glyph count, u16 15, u16 16, u32 first pixel byte, then one 16-byte entry
per glyph in code order (u16 UTF-16 code, u16 width, u32 width*height, u32 first pixel, u32 0), then a byte per
pixel (0-15). The game advances by the entry's width.

The original Latin letters are about 8.4 px wide on average. The English build draws ASCII from Fira Sans Condensed
(OFL, docs/fonts.md) at 13 px instead: about 5.4 px. A second alphabet of about 3.8 px, for labels whose full name is
too long for a box (fit.py decides), takes the codes of the half-width katakana, one byte each: the fonts have no such
glyphs and the game no such text."""
import functools
import re
import struct
import sys

from PIL import Image, ImageDraw, ImageFont

from editions import ROOT

FONTS = ("FONT/FONTBATTLE1/FONTBATTLE1.PGF", "FONT/FONTBATTLE2/FONTBATTLE2.PGF", "FONT/FONTSTORY1/FONTSTORY1.PGF",
         "FONT/FONTSTORY2/FONTSTORY2.PGF", "SYSTEM/FONTDEFAULT/FONTDEFAULT.PGF")
TTF = ROOT / "fonts/FiraSansCondensed-Medium.ttf"
SIZE, BASELINE = 13, 13  # pixels; rows above the baseline
ASCII = [chr(c) for c in range(0x20, 0x7F)]
# The game reads these two bytes the JIS way (yen, overline) and draws a star: the build sends the full-width character
# (insert.py), whose glyph gets the ASCII shape. FONTDEFAULT and FONTSTORY1 have no backslash: the lint forbids it.
WIDE = {"~": "～", "\\": "＼"}
ALIASES = {0x301C: "~", 0xFF5E: "~", 0xFF3C: "\\"}  # which code the game looks up differs by font
NARROW_TTF, NARROW_SCALE = ROOT / "fonts/FiraSansExtraCondensed-Medium.ttf", 0.78
NARROW = {c: chr(0xFF61 + n) for n, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789&")}

# The kanji of the game's own signs, cp932 EA40-EA6F, the tags {i:ea40} to {i:ea6f}: the fonts have a heart, a black heart,
# the copyright sign and a bear in the places of EA4F, EA5E, EA5F and EA68. A code without a glyph shows a star.
SIGNS = {ord(bytes((0xEA, low)).decode("cp932")) for low in range(0x40, 0x70)}


def narrow(text):
    """The text in the narrow alphabet; tags, line breaks, spaces and other signs stay."""
    table = str.maketrans(NARROW)
    return "".join(part if part.startswith(("{", "\\")) else part.translate(table)
                   for part in re.split(r"(\{[^{}]*\}|\\n)", text))


def load(data):
    """-> (height, {code: (width, pixels)})."""
    magic, _, height, count, levels, _, base = struct.unpack_from("<6HI", data)
    if magic != 0x1001 or levels != 15 or base != 16 + 16 * count:
        raise ValueError("not a glyph font")
    glyphs = {}
    for i in range(count):
        code, width, size, start, _ = struct.unpack_from("<2H3I", data, 16 + 16 * i)
        glyphs[code] = width, data[base + start:base + start + size]
    return height, glyphs


def dump(original, glyphs):
    """The font with these glyphs, as many and as long as the original: the archive lists its length."""
    height, old = load(original)
    if len(glyphs) != len(old):
        raise ValueError("the number of glyphs changed")
    if list(old) != sorted(old):
        raise ValueError("the glyphs are not in code order")
    entries, pixels = [], bytearray()
    for code in sorted(glyphs):
        width, data = glyphs[code]
        if len(data) != width * height:
            raise ValueError(f"glyph {code:#x}: {len(data)} pixels for {width}x{height}")
        entries.append(struct.pack("<2H3I", code, width, len(data), len(pixels), 0))
        pixels += data
    out = original[:16] + b"".join(entries) + pixels
    if len(out) > len(original):
        raise ValueError("the font grew")
    return out.ljust(len(original), b"\0")


@functools.cache
def latin():
    """{code: (width, pixels)} for ASCII, 16 rows."""
    font = ImageFont.truetype(str(TTF), SIZE, layout_engine=ImageFont.Layout.BASIC)
    out = {}
    for char in ASCII:
        wide = Image.new("L", (32, 16))
        ImageDraw.Draw(wide).text((4, BASELINE), char, font=font, fill=255, anchor="ls")
        box = wide.getbbox()
        left = min(4, box[0]) if box else 4
        width = max(round(font.getlength(char)), box[2] - left if box else 0)
        glyph = wide.crop((left, 0, left + width, 16))
        out[ord(char)] = width, bytes((v * 15 + 127) // 255 for v in glyph.tobytes())
    return out


@functools.cache
def narrow_latin():
    """{code: (width, pixels)} for the narrow alphabet: drawn eight times as large and reduced."""
    font = ImageFont.truetype(str(NARROW_TTF), SIZE * 8, layout_engine=ImageFont.Layout.BASIC)
    out = {}
    for char, code in NARROW.items():
        advance = font.getlength(char)
        width = max(2, round(advance / 8 * NARROW_SCALE))
        big = Image.new("L", (round(advance), 128))
        ImageDraw.Draw(big).text((0, BASELINE * 8), char, font=font, fill=255, anchor="ls")
        glyph = big.resize((width, 16), Image.BOX)
        out[ord(code)] = width, bytes((v * 15 + 127) // 255 for v in glyph.tobytes())
    return out


def spare(glyphs):
    """The kanji of a font that give way to the narrow alphabet: first those no Japanese text of the game uses (the
    small FONTBATTLE1 has few), then the last ones. The English build draws no kanji but those of SIGNS."""
    kanji = [code for code in sorted(glyphs) if 0x4E00 <= code <= 0x9FFF and code not in SIGNS]
    return sorted(kanji, key=lambda code: (code in used_kanji(), -code))[:len(NARROW)]


@functools.cache
def used_kanji():
    import extract
    return {ord(c) for es in extract.existing().values() for e in es for c in e["jp"]}


def english(data):
    height, glyphs = load(data)
    if height != 16:
        raise ValueError(f"font height {height}")
    aliases = {code: latin()[ord(c)] for code, c in ALIASES.items() if code in glyphs}
    if set(narrow_latin()) & set(glyphs):
        raise ValueError("the font has half-width katakana")
    gone = set(spare(glyphs))
    return dump(data, {**{c: g for c, g in glyphs.items() if c not in gone}, **latin(), **aliases, **narrow_latin()})


def width(text, name="FONT/FONTSTORY2/FONTSTORY2.PGF"):
    """Pixels the game advances over one line of text, English build."""
    glyphs = widths(name)
    return sum(glyphs[ord(c)] for c in text)


@functools.cache
def widths(name):
    """{code: width} of a font in the English build."""
    import brp
    data = next(d for h, d in brp.entries() if h == brp.name_hash(name))
    return {c: w for c, (w, _) in load(english(brp.unpacked(data)[0]))[1].items()}


def main(argv):
    import brp
    if len(argv) != 2:
        sys.exit(__doc__)
    hashes = {brp.name_hash(n): n for n in FONTS}
    sheet = Image.new("L", (960, 60 * len(FONTS)))
    for row, data in enumerate(d for h, d in brp.entries() if h in hashes):
        data = brp.unpacked(data)[0]
        for k, (font, text) in enumerate(((data, argv[1]), (english(data), argv[1]), (english(data), narrow(argv[1])))):
            _, glyphs = load(font)
            x = 0
            for c in text:
                w, pixels = glyphs[ord(c)]
                sheet.paste(Image.frombytes("L", (w, 16), bytes(17 * p for p in pixels)), (x, 60 * row + 18 * k))
                x += w
    sheet.save(argv[0])


if __name__ == "__main__":
    main(sys.argv[1:])

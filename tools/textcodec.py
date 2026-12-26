"""The script's text form of the game's cp932 strings (docs/re/text.md). encode(decode(b)) == b.

Control codes become tags so a batch line stays one line and the lint can count them:
    0x0A -> \\n (the two characters)      § -> {br}      ＃ -> {page}
    麁 鹽 -> {hl} {/hl}                   鸞 鸛 -> {hl2} {/hl2}
    other glyph codes (cp932 ea40-ea7e) -> {i:ea46}
    name placeholders <主人公名前> ... -> {given} {family} {p1} {p2} {eg} {kishi}
    a two-byte code Python would encode differently -> {x:fbfc}"""
import re

NEWLINE = "\\n"
PLACEHOLDERS = {"<主人公苗字>": "{family}", "<主人公名前>": "{given}", "<主人公○○>": "{p1}", "<主人公△△>": "{p2}",
                "<江賀○>": "{eg}", "<岸>": "{kishi}"}
CODES = {"§": "{br}", "＃": "{page}", "麁": "{hl}", "鹽": "{/hl}", "鸞": "{hl2}", "鸛": "{/hl2}"}
_BACK = {tag: text for table in (PLACEHOLDERS, CODES) for text, tag in table.items()}
TOKEN = re.compile(r"\{[^{}\n]*\}")
_PART = re.compile(r"\{[^{}\n]*\}|\\n")


def decode(data):
    out = []
    i = 0
    while i < len(data):
        b = data[i]
        n = 2 if 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC else 1
        raw = data[i:i + n]
        char = raw.decode("cp932")
        i += n
        if char in "{}\\":
            raise ValueError(f"{char!r} is a tag character but occurs in the game's text: {data!r}")
        if char == "\n":
            out.append(NEWLINE)
        elif char in CODES:
            out.append(CODES[char])
        elif n == 2 and raw[0] == 0xEA and raw[1] <= 0x7E:
            out.append("{i:%s}" % raw.hex())
        elif char.encode("cp932") != raw:
            out.append("{x:%s}" % raw.hex())
        else:
            out.append(char)
    text = "".join(out)
    for placeholder, tag in PLACEHOLDERS.items():
        text = text.replace(placeholder, tag)
    return text


def _tag(tag):
    if tag == NEWLINE:
        return b"\n"
    if tag.startswith(("{i:", "{x:")):
        return bytes.fromhex(tag[3:-1])
    if tag not in _BACK:
        raise ValueError(f"unknown tag {tag}")
    return _BACK[tag].encode("cp932")


def encode(text):
    out = bytearray()
    pos = 0
    for m in _PART.finditer(text):
        out += text[pos:m.start()].encode("cp932")
        out += _tag(m[0])
        pos = m.end()
    out += text[pos:].encode("cp932")
    return bytes(out)


def plain(text):
    """The text without tags and line breaks: what is left to translate."""
    return TOKEN.sub("", text.replace(NEWLINE, ""))

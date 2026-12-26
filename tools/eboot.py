"""The EBOOT's text: decrypt it, resolve its relocations, list the Japanese strings and what points at them.

Addresses are module vaddrs (docs/re/text.md). The two editions' strings are identical."""
import struct
import tempfile
from pathlib import Path

import pyeboot

import brp

TEXT = (0x10C440, 0x141400)  # rodata strings; past it are binary tables whose bytes only look like text
CARDS, CARD_SIZE = 0x14C108, 60  # card records: 9 string pointers, then 6 words of numbers
CARD_FIELDS = ("id", "code", "name", "rarity", "type", "color", "trait", "trait", "flavor")
ABILITIES = (0x163768, 0x164BD4)  # array of pointers: ability keywords, icons and texts
CHOICES = (0x14AE2C, 0x14B1FC)  # battle prompts' option labels
NOT_TEXT = {0x10C7B0: "binary data", 0x13FE50: "binary data (the code points into it)",0x10C910: "kinsoku table", 0x10C928: "kinsoku table",
            0x13FEF4: "placeholder the code searches for", 0x13FF04: "name marker", 0x13FF08: "no-name marker",
            0x13FF0C: "placeholder the code searches for", 0x13FF1C: "placeholder the code searches for",
            0x13FF30: "placeholder the code searches for", 0x13FF5C: "placeholder the code searches for",
            0x13FF6C: "placeholder the code searches for", 0x140598: "0xff fill before an ASCII name"}
PLACEHOLDER_VALUES = (0x13FF24, 0x13FF60)  # what the placeholders are replaced with: names


def load(edition="weiss"):
    """The plain ELF of an edition's EBOOT.BIN (pyeboot only works on files)."""
    with tempfile.TemporaryDirectory() as tmp:
        encrypted, plain = Path(tmp) / "EBOOT.BIN", Path(tmp) / "EBOOT.ELF"
        encrypted.write_bytes(brp.read_disc(edition, "/PSP_GAME/SYSDIR/EBOOT.BIN"))
        pyeboot.decrypt(str(encrypted), str(plain))
        return plain.read_bytes()


class Elf:
    def __init__(self, data):
        self.data = data
        phoff = struct.unpack_from("<I", data, 0x1C)[0]
        count = struct.unpack_from("<H", data, 0x2C)[0]
        self.segments = [struct.unpack_from("<8I", data, phoff + 32 * i) for i in range(count)]
        code, bss, self.reloc = self.segments[:3]
        self.size = bss[2]  # end of the loaded file image (the second segment is .bss only)
        self.image = data[code[1]:code[1] + code[4]]

    def offset(self, vaddr):
        """File offset of a vaddr inside a loaded segment."""
        for _, off, base, _, filesz, _, _, _ in self.segments[:2]:
            if base <= vaddr < base + filesz:
                return off + vaddr - base
        raise ValueError(f"vaddr {vaddr:#x} is not in the file")

    def word(self, vaddr):
        return struct.unpack_from("<I", self.data, self.offset(vaddr))[0]

    def cstr(self, vaddr):
        return self.image[vaddr:self.image.index(0, vaddr)]

    def refs(self):
        """-> {target vaddr: [('32', word vaddr) or ('hi', lui vaddr, low-half vaddr)]} from the PSP relocations."""
        _, start, _, _, size, _, _, _ = self.reloc
        base = [s[2] for s in self.segments]
        entries = []
        for i in range(0, size, 8):
            off, info = struct.unpack_from("<II", self.data, start + i)
            entries.append((info & 255, off + base[info >> 8 & 255], info >> 16 & 255))
        hi = {v: (self.word(v), ab) for t, v, ab in entries if t == 5}
        out = {}
        for t, v, ab in entries:
            if t == 2:
                out.setdefault((self.word(v) + base[ab]) & 0xFFFFFFFF, []).append(("32", v))
            elif t == 6:
                w = self.word(v)
                low = (w & 0xFFFF) - (0x10000 if w & 0x8000 else 0)
                register = w >> 21 & 31
                for a in range(v - 4, max(v - 0x4000, -1), -4):  # the lui that set the base register
                    if a in hi and hi[a][0] >> 16 & 31 == register:
                        upper, hab = hi[a]
                        out.setdefault(((upper & 0xFFFF) << 16) + low + base[hab], []).append(("hi", a, v))
                        break
                else:
                    raise ValueError(f"LO16 at {v:#x} has no HI16")
        return out


def japanese(data):
    """The decoded string if it is plausible Japanese text, else None."""
    try:
        text = data.decode("cp932")
    except UnicodeDecodeError:
        return None
    if any(c < " " and c != "\n" for c in text) or any("" <= c <= "" or c == "\x80" for c in text):
        return None
    return text if any(ord(c) > 0x7F and not "｡" <= c <= "ﾟ" for c in text) else None


def pieces(elf):
    """Every NUL-delimited piece after the code: (vaddr, bytes)."""
    pos = 0x10B3B8
    while pos < len(elf.image):
        end = elf.image.find(b"\0", pos)
        end = len(elf.image) if end < 0 else end
        if end > pos:
            yield pos, elf.image[pos:end]
        pos = end + 1


def cards(elf, refs):
    """-> [(record vaddr, [string vaddr per CARD_FIELDS])]."""
    pointer = {r[1]: target for target, found in refs.items() for r in found if r[0] == "32"}
    out = []
    at = CARDS
    while all(at + 4 * i in pointer for i in range(len(CARD_FIELDS))):
        fields = [pointer[at + 4 * i] for i in range(len(CARD_FIELDS))]
        if b"/" not in elf.cstr(fields[1]):
            break
        out.append((at, fields))
        at += CARD_SIZE
    return out


def strings(elf, refs):
    """-> {vaddr: bytes} of the referenced Japanese strings in the text region, NOT_TEXT left out."""
    return {a: s for a, s in pieces(elf)
            if TEXT[0] <= a < TEXT[1] and a in refs and a not in NOT_TEXT and japanese(s)}

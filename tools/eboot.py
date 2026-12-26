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
KEYWORDS = (0x163778, 0x163834)  # the part of it that card searches compare with a script's keyword (0x660c8): 応援 ...
# Ability records; a card names up to four of them (1 up) at 0x2c. Field (offset, format): its part of ABILITIES, in
# the order 0x1bde8 joins them, each followed by a space. Fields 8 and 9 are the cost, in brackets.
RECORDS, RECORD_COUNT, RECORD_SIZE = 0x15E1C8, 1096, 20
RECORD_FIELDS = ((5, "b", 0x163768), (6, "b", 0x163774), (7, "b", 0x163778), (8, "b", 0x163834), (9, "b", 0x16384C),
                 (10, "b", 0x163944), (11, "b", 0x163950), (12, "b", 0x163AF8), (13, "b", 0x163BDC),
                 (14, "<h", 0x163BE0), (16, "<h", 0x163ED8))
UNUSED_PIECES = 4  # pieces of ABILITIES no record names (tests/test_extract.py)
CHOICES = (0x14AE2C, 0x14B1FC)  # battle prompts' option labels
# Names 0x64040-0x640dc looks for in a card's name in battle: they stay Japanese, as the names it looks in do (ebootw.py)
NAME_SEARCHES = (0x140C70, 0x140C88, 0x140CDC, 0x140CF4, 0x140D00)
# A card's trigger mark, only compared with the value a card search sends (the search window is a picture). "None" comes
# first: scripts draw that word elsewhere, so it is translated in both places.
TRIGGER_NONE, TRIGGER_MARKS = 0x141330, range(0x141338, 0x141361)
DEBUG = (0x140390, 0x1403B8, 0x140430)  # "no such message", "page not found": never shown in a working game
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
        self.words = struct.unpack_from(f"<{len(self.image) // 4}I", self.image)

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
        lows = {v for t, v, _ in entries if t == 6}
        reach = {}  # low-half vaddr -> the luis whose value can arrive there
        for a in hi:
            for v in self.uses_of(a, lows):
                reach.setdefault(v, set()).add(a)
        out = {}
        for t, v, ab in entries:
            if t == 2:
                out.setdefault((self.word(v) + base[ab]) & 0xFFFFFFFF, []).append(("32", v))
            elif t == 6:
                w = self.word(v)
                low = (w & 0xFFFF) - (0x10000 if w & 0x8000 else 0)
                register = w >> 21 & 31
                if v not in reach:  # reached over a jump table or a call: the lui before it that set the register
                    reach[v] = {next(a for a in range(v - 4, -1, -4) if a in hi and hi[a][0] >> 16 & 31 == register)}
                for a in sorted(reach[v]):
                    upper, hab = hi[a]
                    out.setdefault(((upper & 0xFFFF) << 16) + low + base[hab], []).append(("hi", a, v))
        return out

    def uses_of(self, lui, lows):
        """The low halves (`lows`: their vaddrs) that read the register this lui sets, along every branch. Several
        luis can lead to one low half: a branch often carries its own copy in the delay slot."""
        words = self.words
        register, found, seen, todo = words[lui // 4] >> 16 & 31, set(), set(), []

        def run(at):
            """One instruction; -> False when it ends the register's value."""
            w = words[at // 4]
            if at in lows and w >> 21 & 31 == register:
                found.add(at)
            return written(w) != register

        def follow(at):
            """Queue what runs after the branch or jump at `at`, its delay slot at + 4 done."""
            w = words[at // 4]
            op, near = w >> 26, at + 4 + (((w & 0xFFFF) ^ 0x8000) - 0x8000) * 4
            if op == 2:
                todo.append((w & 0x3FFFFFF) << 2)
            elif op == 3 or op == 0 and w & 63 == 9:  # a call keeps only s0-s7, gp, sp, fp
                if 16 <= register <= 23 or register in (28, 29, 30):
                    todo.append(at + 8)
            elif op != 0:  # jr ends the walk
                todo.append(near)
                if not (op in (4, 20) and w >> 21 & 31 == w >> 16 & 31):  # beq x, x is an unconditional b
                    todo.append(at + 8)

        if lui and branches(words[lui // 4 - 1]):
            follow(lui - 4)
            likely = words[lui // 4 - 1] >> 26 in (20, 21, 22, 23)
            if likely:  # its delay slot runs only when the branch is taken
                todo = [at for at in todo if at != lui + 4]
        else:
            todo.append(lui + 4)
        while todo:
            at = todo.pop()
            while at not in seen and 0 <= at < 4 * len(words) - 4:
                seen.add(at)
                if not branches(words[at // 4]):
                    if not run(at):
                        break
                    at += 4
                    continue
                run(at)
                if run(at + 4):
                    follow(at)
                elif words[at // 4] >> 26 in (20, 21, 22, 23):  # not taken: the delay slot was skipped
                    todo.append(at + 8)
                break
        return found


def branches(w):
    """Does this MIPS word branch or jump (so that the next one is its delay slot)?"""
    op = w >> 26
    return op in (1, 2, 3, 4, 5, 6, 7, 20, 21, 22, 23) or op == 0 and w & 63 in (8, 9) or op == 17 and w >> 21 & 31 == 8


def written(w):
    """The register a MIPS word surely writes, or None (movz and movn may keep the old value)."""
    op, rs, rt, rd = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31
    if op == 0:  # not: jr, movz, movn, syscall, break, sync, mthi, mtlo, mult, div, madd, msub
        return None if w & 63 in (8, 10, 11, 12, 13, 15, 17, 19, 24, 25, 26, 27, 28, 29, 46, 47) else rd
    if 8 <= op <= 15 or 32 <= op <= 38 or op in (48, 56):
        return rt
    if op == 31:  # ext, ins | seb, seh, wsbh, bitrev
        return rt if w & 63 in (0, 4) else rd
    if op in (16, 17, 18):  # mfc, cfc, mfv
        return rt if rs in (0, 2, 3) else None
    return None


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


def abilities(elf, refs):
    """-> [the text the game joins for each ability record, trailing blanks cut, and the pieces' vaddrs]."""
    pointer = {r[1]: target for target, found in refs.items() for r in found if r[0] == "32"}
    out = []
    for k in range(RECORD_COUNT):
        parts, cost, used = [], [], set()
        for off, form, table in RECORD_FIELDS:
            index = struct.unpack_from(form, elf.data, elf.offset(RECORDS + RECORD_SIZE * k) + off)[0]
            if index:
                piece = pointer[table + 4 * (index - 1)]
                used.add(piece)
                (cost if off in (8, 9) else parts).append(elf.cstr(piece))
            if off == 9 and cost:
                parts.append(b"[" + b" ".join(cost) + b"]")
        out.append((b" ".join(parts), used))
    return out


def ability_cards(elf, refs):
    """-> {ability number (from 0): code of the first card that has it}."""
    out = {}
    for at, fields in cards(elf, refs):
        for n in struct.unpack_from("<4h", elf.data, elf.offset(at) + 0x2C):
            if n > 0:
                out.setdefault(n - 1, elf.cstr(fields[1]).decode("cp932"))
    return out


def pieces_of_abilities(refs):
    """The strings the ability table points at."""
    return {t for t, found in refs.items() for r in found if r[0] == "32" and ABILITIES[0] <= r[1] < ABILITIES[1]}


def keywords(elf):
    """The keyword strings card searches compare."""
    return {elf.cstr(elf.word(at)) for at in range(*KEYWORDS, 4)}


def strings(elf, refs):
    """-> {vaddr: bytes} of the referenced Japanese strings in the text region, NOT_TEXT left out.

    Taken from the references, not from pieces(): 0x10c9b8 follows a floating-point constant with no NUL between.
    A place only loads read from (lwc1 ...) holds a number."""
    def addressed(ref):
        return ref[0] == "32" or elf.word(ref[2]) >> 26 == 9

    return {a: s for a in sorted(refs) if TEXT[0] <= a < TEXT[1] and a not in NOT_TEXT
            and any(map(addressed, refs[a])) and japanese(s := elf.cstr(a))}

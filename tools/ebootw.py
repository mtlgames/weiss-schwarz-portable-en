"""Write English into the plain EBOOT ELF, patch its code, re-sign it (docs/re/text.md, EBOOT).

Strings: every text string is reached only through its start, from pointer words or lui/addiu pairs. A replaced string
gives its slot to a pool; new strings take the pool first, then a blob behind .bss (the data segment gets file bytes
for .bss and the blob; sections and relocations move back in the file).

Abilities: the game joins up to 11 numbered pieces per ability (function 0x1bde8). The patched function returns one
whole string per ability record from TABLE, so an ability is written as one text. The keyword pieces stay: card
searches compare them, and nothing draws them any more.

Line breaks: the renderer keeps a run of digits on one line (0x134d4-0x134f4). The run is widened to every character
from "!" to "~", so English breaks at spaces.

The same code was worked out for the sequel (weiss-schwarz-portable-second-turn-en, tools/ebootw.py)."""
import os
import struct
import sys
import tempfile
from pathlib import Path

import eboot

BLOB_MAX = 0x80000
TABLE = eboot.KEYWORDS[1]  # the piece pointers behind the keywords: one relocated word per record fits
WRAP = [  # address, old instruction, new instruction
    (0x134C4, 0x52A00017, 0),  # beql s5, zero, 0x13524 -> nop: not only after a character of the no-line-start list
    (0x134D4, 0x28A60030, 0x28A60021),  # slti a2, char, '0' -> '!'
    (0x134DC, 0x28A5003A, 0x28A5007F),  # slti a1, char, '9' + 1 -> '~' + 1
    (0x134EC, 0x28A60030, 0x28A60021),  # the same two for the character before
    (0x134F4, 0x28A5003A, 0x28A5007F),
    (0x1351C, 0x28A60030, 0x28A60021),  # and the first one again, in the loop's delay slot
    # a space that doesn't fit stays at the end of its row instead of opening the next one; the code sits in the tail
    # of 0x1BDE8, which _ability_code() replaces
    (0x10E24, 0x16400012, 0x16402CC1),  # glyph does not fit: bnez s2, 0x10E70 -> 0x1C12C
    (0x1C12C, 0x02201025, 0x96840000),  # lhu a0, 0(s4)
    (0x1C130, 0x8FB00004, 0x34050020),  # ori a1, zero, ' '
    (0x1C134, 0x8FB10008, 0x1485D34E),  # bne a0, a1, 0x10E70: end the row
    (0x1C138, 0x8FB2000C, 0x34050008),  # ori a1, zero, 8
    (0x1C13C, 0x8FBF0010, 0x1000D33B),  # b 0x10E2C: go on as if it fitted
    (0x1C140, 0x03E00008, 0),
    # the letters of a word that moves to the next row are wiped from x - width - 1, but only `width` columns of them: the
    # last one of the letter that didn't fit stayed at the row's end, as a sliver
    (0x135B8, 0x02603025, 0x26660001),  # memset's length: move a2, s3 -> addiu a2, s3, 1
]
# FONT TEXTRAMSET keeps a drawn name for the fight: {count, width, 16 characters, 4,096 pixels}, sizes unchecked.
# A longer deck name ran on into its picture, so copy 16 characters whatever the length (only the player's own name
# is ever read back as text). The picture's 256 by 16 pixels stay a limit: fit.py's name boxes are all narrower.
NAME_SLOT = (0x109C8, 0x02313021, 0x24060020)  # addu a2, s1, s1 -> li a2, 32
# A deck's owner: WSDECK GETDECKINFOMATION joined the family name and the given name in the shared text buffer. Now it is
# the given name, a space, the family name. 0x1cc30(buffer) empties it, 0x1cc3c(buffer, n) fills n bytes with zeros,
# 0x1cc64(buffer, text) appends and leaves a2 at the end of the text; none of them reads its first argument.
OWNER_NAME = [  # address, old instruction, new instruction
    (0x6D604, 0x27B0000C, 0x34100020),  # ori s0, zero, ' '
    (0x6D608, 0x0C00730C, 0x0C00730F),  # jal 0x1cc3c
    (0x6D60C, 0x02002025, 0x34050020),  # ori a1, zero, 32: two names of six kanji and the space fit
    (0x6D610, 0x8E450010, 0),
    (0x6D618, 0x02002025, 0x8E450014),  # jal 0x1cc64; lw a1, 20(s2): the given name
    (0x6D61C, 0x8E450014, 0xA0D00000),  # sb s0, 0(a2)
    (0x6D624, 0x02002025, 0x8E450010),  # jal 0x1cc64; lw a1, 16(s2): the family name
]
# The console keyboard's input types (0x4374c turns a script's HIRAGANA, KATAKANA, ALPHABET, NUMBER, KANJI into flags;
# 0x4502c is the default): Latin letters for every Japanese type, Latin digits for NUMBER. A name is then six of
# fit.NAME_CHARS, at most 72 px (six "@", D31); six kanji would be 96, and dialogue was never wrapped for that.
KEYBOARD_CODE = [  # address, old instruction, new instruction: ori a3, a3, flags
    (0x43794, 0x34E71000, 0x34E7000C),  # hiragana -> Latin lower and upper case
    (0x437A4, 0x34E74000, 0x34E7000C),  # katakana
    (0x437B4, 0x34E70800, 0x34E7000C),  # full-width alphabet
    (0x437C4, 0x34E70100, 0x34E70001),  # number -> Latin digits
    (0x437D0, 0x34E78000, 0x34E7000C),  # kanji
    (0x4502C, 0x34045000, 0x3404000D),  # ori a0, zero, ...: hiragana and katakana -> Latin letters and digits
]

# Card effects look for pieces of card names, which English cannot copy (椎菜 and 椎名 are both Shiina). So a card's name is
# stored as English, NUL, Japanese; the name list of a card in battle (object + 0x1c) gets the Japanese, and the scripts
# search with their Japanese strings. The five places that hand a name on to be drawn take the English from the card table.
# The code sits in accessors nothing calls (0xeb9d4-0xeba1f); the words left out are the four the loader relocates.
DRAWN_NAME, HIDDEN_NAME, SAME = 0xEB9D4, 0xEBA0C, 0xD7460  # SAME: jr ra; move v0, a0
NAME_CODE = [  # address, old instruction, new instruction
    # DRAWN_NAME(card object): the name field of its record, 0x14c108 + 60 * (short at 0x14b4d0 + 2 * object[0xc])
    (0xEB9D8, 0x00A52821, 0x8C85000C),  # lw a1, 12(a0)
    (0xEB9E0, 0x00A62821, 0x00052840),  # sll a1, a1, 1
    (0xEB9E4, 0x84A50000, 0x00A62821),  # addu a1, a1, a2
    (0xEB9EC, 0x00053980, 0x84A50000),  # lh a1, 0(a1)
    (0xEB9F0, 0x00052880, 0x00053980),  # sll a3, a1, 6
    (0xEB9F4, 0x00E52823, 0x00052880),  # sll a1, a1, 2
    (0xEB9FC, 0x00A62821, 0x00E52823),  # subu a1, a3, a1
    (0xEBA00, 0x03E00008, 0x00A62821),  # addu a1, a1, a2
    (0xEBA04, 0xAC850000, 0x03E00008),  # jr ra
    (0xEBA08, 0x8C840000, 0x8CA20008),  # lw v0, 8(a1)
    # HIDDEN_NAME(place, name): 0xd73e8, which stores a string there, with what follows the name's NUL
    (0xEBA0C, 0x03E00008, 0x90A60000),  # lbu a2, 0(a1)
    (0xEBA10, 0x8C820000, 0x14C0FFFE),  # bnez a2, 0xeba0c
    (0xEBA14, 0x8C840000, 0x24A50001),  # addiu a1, a1, 1
    (0xEBA18, 0x03E00008, 0x1000AE73),  # b 0xd73e8
    (0xEBA1C, 0x8C820004, 0),
]
NAME_CALLS = [  # address of a jal, old target, new target
    (0x57A74, 0xD73E8, HIDDEN_NAME),
    *((at, old, new) for site in ((0x5ADDC, 0x5ADE8, 0x5ADF0), (0x5DE80, 0x5DE88, 0x5DE90), (0x5EE94, 0x5EEA0, 0x5EEA8),
                                  (0x5F604, 0x5F610, 0x5F618), (0x60134, 0x60140, 0x60148))
      # list(object), item(list, 0) or first(list), text(item) -> the English, which the last two pass on
      for at, old, new in zip(site, (0xFE0C4, 0xFE9DC if site[0] == 0x5DE80 else 0xFE9C8, 0xFE9C0), (DRAWN_NAME, SAME, SAME))),
]


# Data install. 0xc7ec sets up a request as for the disc (state 0x14), then turns it into one for the install data
# (state 0x30, sw at 0xc840). The install data is the Japanese archive, left as the disc has it, so a request for an
# entry behind its end (a changed one, brp.pack) must stay a disc request. The test sits in a function nothing
# calls (0x6ed4); request->0x30->0x10 is the offset in the archive, -1 for a whole file.
INSTALL_HOOK, INSTALL_BACK, INSTALL_CODE = 0xC838, 0xC840, 0x6ED4


def install_code(limit):
    """[(address, old instruction or None, new instruction)] for an archive whose original size is `limit`."""
    def branch(at, to):
        return 0x10000000 | (to - at - 4) >> 2 & 0xFFFF

    stub = [
        0x8E680030,  # lw t0, 0x30(s3)
        0x8D080010,  # lw t0, 0x10(t0): the offset
        0x3C090000 | limit >> 16,  # lui t1, limit
        0x35290000 | limit & 0xFFFF,  # ori t1, t1, limit
        0x0109402A,  # slt t0, t0, t1: 1 when the install data holds it (-1 too, as before)
        0x34040014,  # ori a0, zero, 0x14: the disc
        0x34090030,  # ori t1, zero, 0x30: the install data
        0x0128200B,  # movn a0, t1, t0
        branch(INSTALL_CODE + 32, INSTALL_BACK),
        0,
    ]
    hook = (INSTALL_HOOK, 0x34040030, branch(INSTALL_HOOK, INSTALL_CODE))  # was ori a0, zero, 0x30
    return [hook, *((INSTALL_CODE + 4 * i, None, w) for i, w in enumerate(stub))]


class Writer:
    def __init__(self, data):
        self.elf = eboot.Elf(data)
        self.orig = data
        self.data = bytearray(data)
        self.refs = self.elf.refs()
        self.log = []  # (file offset, expected old bytes, new bytes, what)
        self.free = []  # [start, end) vaddrs of the pool
        self.known = {}  # bytes -> vaddr
        self.blob = bytearray()
        bss = self.elf.segments[1]
        self.blob_at = (bss[2] + bss[5] + 15) // 16 * 16
        self.uses = {}  # lui vaddr -> how many different targets it serves
        for target, found in self.refs.items():
            for ref in found:
                if ref[0] == "hi":
                    self.uses.setdefault(ref[1], set()).add(target)

    def put(self, vaddr, new, what, old=None):
        off = self.elf.offset(vaddr)
        before = self.orig[off:off + len(new)]
        if old is not None and before != old:
            raise ValueError(f"{what}: {vaddr:#x} holds {before.hex()}, expected {old.hex()}")
        self.log.append((off, before, bytes(new), what))
        self.data[off:off + len(new)] = new

    def word(self, vaddr, value, what, old=None):
        self.put(vaddr, struct.pack("<I", value & 0xFFFFFFFF), what, None if old is None else struct.pack("<I", old))

    # strings
    def slot(self, vaddr):
        """Bytes at a string's place, its terminator and the zeros up to the next word boundary included."""
        end = self.elf.image.index(0, vaddr) + 1
        while end % 4 and not self.elf.image[end]:
            end += 1
        return end - vaddr

    def release(self, vaddrs):
        """Give the strings' slots to the pool, cleared: no Japanese stays behind."""
        spans = []
        for start in sorted(vaddrs):
            end = start + self.slot(start)
            if spans and start <= spans[-1][1]:
                spans[-1][1] = max(end, spans[-1][1])
            else:
                spans.append([start, end])
        for start, end in spans:
            self.put(start, bytes(end - start), "pool")
        self.free = spans

    def place(self, raw, window=None):
        """The vaddr of the string `raw`, stored once; with a window, in the pool inside those [start, end) vaddrs."""
        if raw not in self.known or window and not window[0] <= self.known[raw] < window[1]:
            need = len(raw) + 1
            start, end = window or (0, 1 << 32)
            best = min((r for r in self.free if r[1] - r[0] >= need and start <= r[0] < end),
                       key=lambda r: r[1] - r[0], default=None)
            if best:
                self.known[raw] = best[0]
                self.put(best[0], raw + b"\0", "string")
                best[0] += need
            elif window:
                raise ValueError(f"no room for {raw!r} in {start:#x}-{end:#x}")
            else:
                self.known[raw] = self.blob_at + len(self.blob)
                self.blob += raw + b"\0"
        return self.known[raw]

    def point(self, old, new):
        """Every reference to the string at `old` now reads the string at `new`."""
        for ref in self.refs[old]:
            if ref[0] == "32":
                self.word(ref[1], new, "pointer", old)
                continue
            _, lui, low = ref
            half = (new + 0x8000) >> 16
            if self.elf.word(low) >> 26 != 9 or len(self.uses[lui]) != 1 and half != self.elf.word(lui) & 0xFFFF:
                raise ValueError(f"string {old:#x}: the code at {lui:#x}/{low:#x} cannot be repointed")
            for at, value in ((lui, half), (low, new & 0xFFFF)):
                self.word(at, self.elf.word(at) & 0xFFFF0000 | value, "code reference")

    def window(self, vaddr):
        """None, or the vaddrs a string can move to: its lui serves other addresses too, so only the low half of the
        reference can change."""
        shared = {self.elf.word(ref[1]) & 0xFFFF for ref in self.refs[vaddr]
                  if ref[0] == "hi" and len(self.uses[ref[1]]) != 1}
        if len(shared) > 1:
            raise ValueError(f"string {vaddr:#x} is reached through different shared luis")
        return next(((h << 16) - 0x8000, (h << 16) + 0x8000) for h in shared) if shared else None

    def replace(self, strings, drop=()):
        """{vaddr: bytes}: replace the strings, moving each; `drop`: strings nothing reads after our patches."""
        self.release(set(strings) | set(drop))
        windows = {at: self.window(at) for at in strings}
        for at in sorted(strings, key=lambda a: (windows[a] is None, -len(strings[a]), a)):
            self.point(at, self.place(strings[at], windows[at]))

    # abilities
    def abilities(self, texts):
        """texts[k]: the whole text of ability record k. Call after replace(), with the pieces dropped there."""
        if len(texts) != eboot.RECORD_COUNT:
            raise ValueError(f"{len(texts)} ability texts, expected {eboot.RECORD_COUNT}")
        end = TABLE + 4 * eboot.RECORD_COUNT
        for k, raw in enumerate(texts):
            self.word(TABLE + 4 * k, self.place(raw), "ability pointer")
        for at in range(end, eboot.ABILITIES[1], 4):  # pointers past the table go to cleared slots
            self.word(at, self.place(b""), "unused pointer")
        self._ability_code()

    def _ability_code(self):
        """0x1bde8(object): object[4] = record -> TABLE[(record - RECORDS) / 20]. The new code sits between the words
        the loader relocates: two lui/addiu pairs are reused, no jal word is touched or run."""
        zero, v0, a0, a1, a2, ra = 0, 2, 4, 5, 6, 31

        def imm(op, rs, rt, value):
            return op << 26 | rs << 21 | rt << 16 | value & 0xFFFF

        def branch(at, to):
            return imm(4, zero, zero, (to - at - 4) >> 2)

        def pair(at, value):
            return [(at, imm(0x0F, 0, a1, (value + 0x8000) >> 16)), (at + 4, imm(0x09, a1, a1, value))]

        code = [
            (0x1BDE8, branch(0x1BDE8, 0x1BE24)),
            (0x1BDEC, imm(0x23, a0, a2, 4)),  # lw a2, 4(a0)
            *pair(0x1BE24, eboot.RECORDS),
            (0x1BE2C, branch(0x1BE2C, 0x1BE50)),
            (0x1BE30, a2 << 21 | a1 << 16 | a2 << 11 | 0x23),  # subu a2, a2, a1
            (0x1BE50, imm(0x0D, zero, a1, eboot.RECORD_SIZE)),  # ori a1, zero, 20
            (0x1BE54, a2 << 21 | a1 << 16 | 0x1B),  # divu a2, a1
            (0x1BE58, a2 << 11 | 0x12),  # mflo a2
            (0x1BE5C, a2 << 16 | a2 << 11 | 2 << 6),  # sll a2, a2, 2
            (0x1BE60, 0),
            *pair(0x1BE64, TABLE),
            (0x1BE6C, branch(0x1BE6C, 0x1BE90)),
            (0x1BE70, a1 << 21 | a2 << 16 | a2 << 11 | 0x21),  # addu a2, a1, a2
            (0x1BE90, ra << 21 | 0x08),  # jr ra
            (0x1BE94, imm(0x23, a2, v0, 0)),  # lw v0, 0(a2)
        ]
        relocated = {v for found in self.refs.values() for ref in found for v in ref[1:]} | self.jumps()
        for at, w in code:
            if at in relocated and at not in (0x1BE24, 0x1BE28, 0x1BE64, 0x1BE68):
                raise ValueError(f"{at:#x} is relocated")
            self.word(at, w, "ability code")

    def jumps(self):
        """vaddrs of the relocated jal/j words."""
        _, start, _, _, size, _, _, _ = self.elf.reloc
        words = (struct.unpack_from("<II", self.orig, start + i) for i in range(0, size, 8))
        return {off for off, info in words if info & 255 == 4 and info >> 8 & 255 == 0}

    def word_wrap(self):
        for at, old, new in WRAP:
            self.word(at, new, "word wrap", old)

    def name_slot(self):
        at, old, new = NAME_SLOT
        self.word(at, new, "name slot", old)

    def owner_name(self):
        for at, old, new in OWNER_NAME:
            self.word(at, new, "owner name", old)

    def keyboard(self):
        for at, old, new in KEYBOARD_CODE:
            self.word(at, new, "keyboard", old)

    def install_data(self, limit):
        code = install_code(limit)
        relocated = {v for found in self.refs.values() for ref in found for v in ref[1:]} | self.jumps()
        for at, old, new in code:
            if at in relocated:
                raise ValueError(f"{at:#x} is relocated")
            self.word(at, new, "data install", old)

    def hidden_names(self):
        """Call with every card's name replaced by English, NUL, Japanese."""
        for at, old, new in NAME_CODE:
            self.word(at, new, "hidden names", old)
        for at, old, new in NAME_CALLS:
            self.word(at, 0x0C000000 | new >> 2, "hidden names", 0x0C000000 | old >> 2)

    def finish(self):
        if len(self.blob) > BLOB_MAX:
            raise ValueError(f"{len(self.blob)} bytes of new strings, limit {BLOB_MAX}")
        return grow(bytes(self.data), self.blob_at, bytes(self.blob)) if self.blob else bytes(self.data)


def grow(data, blob_at, blob):
    """The ELF with the data segment filled out in the file up to blob_at, and the blob behind it."""
    out = bytearray(data)
    phoff, shoff = struct.unpack_from("<II", data, 28)
    phsize, phnum, shsize, shnum = struct.unpack_from("<4H", data, 42)
    heads = [struct.unpack_from("<8I", data, phoff + i * phsize) for i in range(phnum)]
    at = [i for i, h in enumerate(heads) if h[0] == 1][-1]
    _, offset, address, _, filesz, _, _, _ = heads[at]
    cut = offset + filesz
    size = blob_at - address + len(blob)
    move = (size - filesz + 63) // 64 * 64
    for i, h in enumerate(heads):
        if h[1] >= cut and i != at:
            struct.pack_into("<I", out, phoff + i * phsize + 4, h[1] + move)
    struct.pack_into("<2I", out, phoff + at * phsize + 16, size, size)
    for i in range(shnum):
        pos = shoff + i * shsize
        kind, off = struct.unpack_from("<I", out, pos + 4)[0], struct.unpack_from("<I", out, pos + 16)[0]
        if kind != 8 and off >= cut:  # .bss keeps its header: nothing reads its file offset
            struct.pack_into("<I", out, pos + 16, off + move)
    if shoff >= cut:
        struct.pack_into("<I", out, 32, shoff + move)
    middle = bytes(blob_at - address - filesz) + blob
    return bytes(out[:cut]) + middle.ljust(move, b"\0") + bytes(out[cut:])


def sign(elf):
    """The ~PSP EBOOT.BIN of a plain ELF; checked to decrypt back to the same bytes."""
    import pyeboot
    with tempfile.TemporaryDirectory() as tmp:
        src, dst, back = (Path(tmp) / n for n in ("eboot.elf", "EBOOT.BIN", "back.elf"))
        src.write_bytes(elf)
        pyeboot.sign(str(src), str(dst), "1")
        pyeboot.decrypt(str(dst), str(back))
        if back.read_bytes()[:len(elf)] != elf:
            raise ValueError("the signed EBOOT does not decrypt to the patched ELF")
        return dst.read_bytes()

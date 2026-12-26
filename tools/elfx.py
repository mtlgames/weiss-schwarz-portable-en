"""Cross-references in the plain EBOOT (work/eboot/Weiss.elf). Addresses are module vaddrs (file offset - 0xc0;
RAM = load base 0x08804000 + vaddr).

    python -X utf8 tools/elfx.py str TEXT          strings containing TEXT and the code/data that points at them
    python -X utf8 tools/elfx.py xref ADDR         references to vaddr ADDR (hex)
    python -X utf8 tools/elfx.py dis ADDR [COUNT]  disassembly, strings annotated
    python -X utf8 tools/elfx.py func ADDR         start of the function holding ADDR, and its callers"""
import struct
import sys

import capstone

from editions import ROOT

ELF = (ROOT / "work/eboot/Weiss.elf").read_bytes()
CODE_END = 0x10B3B8  # .text
IMAGE = ELF[0xC0:0xC0 + 0x16B428]
WORDS = struct.unpack(f"<{len(IMAGE) // 4}I", IMAGE)


def cstr(a):
    return IMAGE[a:IMAGE.find(b"\0", a)].decode("cp932", "replace")


def refs(target):
    """vaddrs that hold `target` as a word, call it, or build it with lui + a 16-bit immediate."""
    out = [i * 4 for i, w in enumerate(WORDS) if w == target]
    jal = 0x0C000000 | target >> 2
    hi = {}
    for i, w in enumerate(WORDS[:CODE_END // 4]):
        op, rs, rt, imm = w >> 26, w >> 21 & 31, w >> 16 & 31, w & 0xFFFF
        if w == jal or w == 0x08000000 | target >> 2:
            out.append(i * 4)
        if op == 15:
            hi[rt] = (imm << 16, i)
        elif op in (9, 13, 32, 33, 35, 36, 37, 40, 41, 43) and rs in hi and i - hi[rs][1] < 16:
            v = hi[rs][0] + imm - (0x10000 if imm & 0x8000 and op != 13 else 0)
            if v == target:
                out.append(i * 4)
    return out


def func_start(a):
    for i in range(a // 4, 0, -1):
        w = WORDS[i]
        if w >> 16 == 0x27BD and w & 0x8000:  # addiu sp, sp, -n
            return i * 4
    return 0


def dis(a, n):
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)
    hi = {}
    for pc in range(a, a + 4 * n, 4):
        ins = next(md.disasm(IMAGE[pc:pc + 4], pc), None)
        text = f"{ins.mnemonic} {ins.op_str}" if ins else f".word {WORDS[pc // 4]:08x}"
        w = WORDS[pc // 4]
        op, rs, rt, imm = w >> 26, w >> 21 & 31, w >> 16 & 31, w & 0xFFFF
        if op == 15:
            hi[rt] = imm << 16
        elif op in (9, 35) and rs in hi:
            v = hi[rs] + imm - (0x10000 if imm & 0x8000 else 0)
            if 0 <= v < len(IMAGE):
                text += f"   ; {v:#x} {cstr(v)[:40]!r}"
        print(f"{pc:06x}  {text}")


def main(argv):
    cmd, arg = argv[0], argv[1]
    if cmd == "str":
        key = arg.encode("cp932")
        p = IMAGE.find(key)
        while p >= 0:
            s = IMAGE.rfind(b"\0", 0, p) + 1
            print(f"{s:#x} {cstr(s)!r} <- {[hex(r) for r in refs(s)][:12]}")
            p = IMAGE.find(key, p + 1)
    elif cmd == "xref":
        print([hex(r) for r in refs(int(arg, 16))])
    elif cmd == "dis":
        dis(int(arg, 16), int(argv[2]) if len(argv) > 2 else 60)
    elif cmd == "func":
        f = func_start(int(arg, 16))
        print(hex(f), "callers", [(hex(r), hex(func_start(r)) if r < CODE_END else "data") for r in refs(f)])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1:])

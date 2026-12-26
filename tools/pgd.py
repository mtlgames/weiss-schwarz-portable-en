"""PGD (`\\0PGD`) reader for INSDIR/INSTALL.BIN, drm_type 1: no game key needed, it comes from the header MAC.

Port of PPSSPP ext/libkirk/amctrl.c (pgd_open with flag 2, pgd_decrypt_block).

    python -X utf8 tools/pgd.py info INSTALL.BIN
    python -X utf8 tools/pgd.py x INSTALL.BIN OUT"""
import struct
import sys

from Cryptodome.Cipher import AES
from Cryptodome.Hash import CMAC
from Cryptodome.Util.strxor import strxor

KEY38 = bytes.fromhex("12468d7e1c42209bba5426835eb03303")
KEY39 = bytes.fromhex("c43bb6d653ee67493ea95fbc0ced6f8a")
KEY63 = bytes.fromhex("9c9b1372f8c640cf1c62f5d592ddb582")
XOR_MAC = bytes.fromhex("e350ed1d910a1fd029bb1c3ef34077fb")  # loc_1CD4
XOR_OUT = bytes.fromhex("135fa47cab395ba476b8cca98f3a0445")  # loc_1CE4
XOR_IN = bytes.fromhex("678d7fa32a9ca0d1508ad8385e4b017e")   # loc_1CF4
FIXED_KEY = bytes.fromhex("ede25d2dbbf812e53c5c5932fae3e243")  # dnas_key1A90 (flag 2)


def _cbc(key, iv=bytes(16)):
    return AES.new(key, AES.MODE_CBC, iv)


def _mac(data):
    return strxor(CMAC.new(KEY38, data, ciphermod=AES).digest(), XOR_MAC)


def _bbmac(data, stored, mac_type):
    """-> the version key that makes `stored` the MAC of `data`."""
    if mac_type == 3:
        stored = _cbc(KEY63).decrypt(stored)
    return strxor(_mac(data), _cbc(KEY38).decrypt(stored))


class Stream:
    """The keystream of one (header key, version key) pair; xor() is its own inverse."""

    def __init__(self, header_key, vkey):
        k = strxor(strxor(header_key, vkey), XOR_IN)
        self.base = strxor(_cbc(KEY39).decrypt(k), XOR_OUT)[:12]

    def xor(self, data, pos=0):
        """data found at byte `pos` (a multiple of 16) of the stream."""
        first = pos // 16
        n = len(data) // 16
        if len(data) % 16:
            raise ValueError("length must be a multiple of 16")
        counters = bytearray(n * 16)
        for i in range(12):
            counters[i::16] = self.base[i:i + 1] * n
        nums = struct.pack(f"<{n}I", *range(first + 1, first + n + 1))
        for i in range(4):
            counters[12 + i::16] = nums[i::4]
        prev = self.base + struct.pack("<I", first) if first else bytes(16)
        ks = _cbc(KEY63, prev).decrypt(bytes(counters))
        return strxor(data, ks) if n else b""


def open_header(head):
    """head: the first 0x90 bytes. -> dict with vkey, dkey, data_size, block_size, data_offset."""
    if head[:4] != b"\0PGD":
        raise ValueError("not a PGD file")
    key_index, drm_type = struct.unpack_from("<2I", head, 4)
    if drm_type != 1:
        raise ValueError(f"drm_type {drm_type} is not supported")
    mac_type = 3 if key_index > 1 else 1
    if _bbmac(head[:0x80], head[0x80:0x90], mac_type) != FIXED_KEY:
        raise ValueError("header MAC check failed")
    vkey = _bbmac(head[:0x70], head[0x70:0x80], mac_type)
    desc = Stream(head[0x10:0x20], vkey).xor(head[0x30:0x60])
    size, block, offset = struct.unpack_from("<3I", desc, 0x14)
    return {"vkey": vkey, "dkey": desc[:16], "data_size": size, "block_size": block, "data_offset": offset,
            "key_index": key_index, "mac_type": mac_type}


def macs(data, block, vkey):
    """-> the 16-byte MAC of each `block`-sized piece of `data` (both multiples of 16), concatenated: the PGD's
    block table. All pieces are chained side by side, one cipher call per 16-byte column."""
    n = len(data) // block
    if len(data) != n * block or block % 16:
        raise ValueError("length must be whole blocks of a multiple of 16")
    ecb = AES.new(KEY38, AES.MODE_ECB)
    zero = int.from_bytes(ecb.encrypt(bytes(16)), "big")
    subkey = ((zero << 1 ^ (0x87 if zero >> 127 else 0)) & (1 << 128) - 1).to_bytes(16, "big")  # CMAC K1
    state = bytes(16 * n)
    column = bytearray(16 * n)
    for j in range(0, block, 16):
        for k in range(16):
            column[k::16] = data[j + k::block]
        if j == block - 16:
            column = strxor(bytes(column), subkey * n)
        state = ecb.encrypt(strxor(state, column))
    return ecb.encrypt(strxor(state, strxor(XOR_MAC, vkey) * n))


def mac(data, vkey):
    """The PGD MAC of one piece (sceDrmBBMacFinal, mac type 1)."""
    return AES.new(KEY38, AES.MODE_ECB).encrypt(strxor(_mac(data), vkey))


def seal(head, table, vkey):
    """Sign the block table in the 0x90-byte header, then the header over it."""
    head[0x60:0x70] = mac(table, vkey)
    head[0x70:0x80] = mac(bytes(head[:0x70]), vkey)
    head[0x80:0x90] = mac(bytes(head[:0x80]), FIXED_KEY)


def rewrite(pgd_file, old, new):
    """-> the PGD with its plain data changed from `old` to `new`, both followed by zeros to data_size.

    Only the blocks that differ are encrypted and signed again."""
    info = open_header(pgd_file[:0x90])
    size, block, offset = info["data_size"], info["block_size"], info["data_offset"]
    if info["mac_type"] != 1 or size % block or len(pgd_file) != offset + size + size // block * 16:
        raise ValueError(f"unexpected PGD layout: {info}")
    if max(len(old), len(new)) > size:
        raise ValueError(f"data of {len(new)} bytes does not fit the PGD's {size}")
    out = bytearray(pgd_file)
    stream = Stream(info["dkey"], info["vkey"])
    step = 1 << 20
    changed = False
    for start in range(0, max(len(old), len(new)), step):
        was, now = old[start:start + step], new[start:start + step]
        if was == now:
            continue
        was, now = was.ljust(step, b"\0"), now.ljust(step, b"\0")
        for i in range(0, min(step, size - start), block):
            if was[i:i + block] != now[i:i + block]:
                pos = start + i
                cipher = stream.xor(now[i:i + block], pos)
                out[offset + pos:offset + pos + block] = cipher
                entry = offset + size + pos // block * 16
                out[entry:entry + 16] = mac(cipher, info["vkey"])
                changed = True
    if changed:
        head = out[:0x90]
        seal(head, bytes(out[offset + size:]), info["vkey"])
        out[:0x90] = head
    return out


def decrypt(path, out=None, limit=None):
    """Plain data of the file (first `limit` bytes if given), written to `out` or returned."""
    with open(path, "rb") as f:
        info = open_header(f.read(0x90))
        stream = Stream(info["dkey"], info["vkey"])
        size = info["data_size"] if limit is None else min(limit, info["data_size"])
        f.seek(info["data_offset"])
        chunks, pos = [], 0
        sink = open(out, "wb") if out else None
        while pos < size:
            raw = f.read(min(1 << 24, (size - pos + 15) & ~15))
            plain = stream.xor(raw, pos)[:size - pos]
            sink.write(plain) if sink else chunks.append(plain)
            pos += len(raw)
        if sink:
            sink.close()
    return info if out else b"".join(chunks)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "info":
        with open(sys.argv[2], "rb") as fh:
            print({k: v.hex() if isinstance(v, bytes) else v for k, v in open_header(fh.read(0x90)).items()})
    elif len(sys.argv) == 4 and sys.argv[1] == "x":
        decrypt(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)

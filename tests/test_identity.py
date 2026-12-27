"""Phase 3: unpack then repack with no edits gives the original bytes, and the writers that edits need are right."""
import hashlib
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import brp
import build
import pgd
from editions import EDITIONS

pytestmark = pytest.mark.skipif(not all(e["rom"].is_file() for e in EDITIONS.values()), reason="needs both dumps")


def sha1(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha1").hexdigest()


@pytest.fixture(scope="module")
def archive():
    return brp.read_disc("weiss", build.BRP), brp.read_disc("weiss", build.BRH)


@pytest.mark.slow
def test_rebuilt_discs_are_identical(archive, tmp_path, monkeypatch):
    """Every entry unpacked and handed back to the build: both ISOs equal the dumps."""
    data, header = archive
    files = build.replacements({h: brp.unpacked(data[off:off + size])[0] for h, off, size, _ in brp.index(header)})
    for name, e in EDITIONS.items():
        monkeypatch.setitem(e, "out", tmp_path / f"{name}.iso")
        assert sha1(build.build(name, files)) == sha1(e["rom"]), name


def test_block_macs_match_the_disc(archive):
    """The install data's whole MAC chain recomputed from the disc's bytes, and its plain data is the archive."""
    install = brp.read_disc("weiss", build.INSTALL)
    info = pgd.open_header(install[:0x90])
    offset, size = info["data_offset"], info["data_size"]
    step = 1 << 24
    table = b"".join(pgd.macs(install[offset + i:offset + min(i + step, size)], info["block_size"], info["vkey"])
                     for i in range(0, size, step))
    assert table == install[offset + size:]
    head = bytearray(install[:0x90])
    head[0x60:] = bytes(0x30)
    pgd.seal(head, table, info["vkey"])
    assert head == install[:0x90]
    stream = pgd.Stream(info["dkey"], info["vkey"])
    plain = stream.xor(install[offset:offset + size])
    assert plain == archive[0].ljust(size, b"\0")


def test_changed_entries_are_repacked(archive):
    """One entry shrinks in place, one outgrows its slot and moves; every other one is untouched."""
    data, header = archive
    rows = brp.index(header)
    where = {h: slice(off, off + size) for h, off, size, _ in rows}
    lua = next(h for h, off, _, _ in rows if data[off:off + 4] == b"\x1bLua")
    zipped, _, zipped_size, _ = next(r for r in rows if data[r[1]:r[1] + 2] == b"\x1f\x8b")
    changed = {lua: brp.unpacked(data[where[lua]])[0][:100],
               zipped: brp.unpacked(data[where[zipped]])[0] + bytes(range(256)) * 4096}
    new_data, new_header = brp.pack(data, header, changed)
    after = {h: (off, size, word) for h, off, size, word in brp.index(new_header)}
    for h, off, size, word in rows:
        new_off, new_size, new_word = after[h]
        assert new_word == brp.checksum(new_data[new_off:new_off + -(-new_size // 2048) * 2048])
        if h not in changed:
            assert (new_off, new_size, new_word) == (off, size, word)
            assert new_data[off:off + size] == data[off:off + size]
        else:
            assert brp.unpacked(new_data[new_off:new_off + new_size])[0] == changed[h]
    assert after[zipped][0] >= len(data) and after[zipped][0] % 2048 == 0 and len(new_data) % 2048 == 0


def test_checksum_is_the_originals(archive):
    """The game checks every file read from the data install against the BRH's fourth word."""
    data, header = archive
    for h, off, size, word in brp.index(header)[::97]:
        assert brp.checksum(data[off:off + -(-size // 2048) * 2048]) == word, f"{h:08x}"


def test_rewritten_install_data_is_signed(archive):
    data = archive[0]
    install = brp.read_disc("weiss", build.INSTALL)
    info = pgd.open_header(install[:0x90])
    offset, size, block = info["data_offset"], info["data_size"], info["block_size"]
    new = bytearray(data) + b"past the old end" * 200
    new[5000:5004] = struct.pack("<I", 0x12345678)
    out = pgd.rewrite(install, data, bytes(new))
    assert pgd.open_header(out[:0x90]) == info  # header MACs hold
    table = out[offset + size:]
    assert out[0x60:0x70] == pgd.mac(table, info["vkey"])
    for pos in (4096, len(data) - len(data) % block, len(new) - len(new) % block):
        assert table[pos // block * 16:pos // block * 16 + 16] == pgd.mac(out[offset + pos:offset + pos + block],
                                                                       info["vkey"])
    stream = pgd.Stream(info["dkey"], info["vkey"])
    plain = stream.xor(out[offset:offset + size])
    assert plain == bytes(new).ljust(size, b"\0")

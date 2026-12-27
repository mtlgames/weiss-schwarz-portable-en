"""Phase 3: unpack then repack with no edits gives the original bytes, and the writers that edits need are right."""
import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import brp
import build
import ebootw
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
    """A changed entry, shrunk or grown, goes behind the original end; every original byte stays."""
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
            assert new_off >= len(data) and new_off % 2048 == 0
            assert brp.unpacked(new_data[new_off:new_off + new_size])[0] == changed[h]
    assert new_data[:len(data)] == data and len(data) == brp.FINAL_SIZE and len(new_data) % 2048 == 0


def test_checksum_is_the_originals(archive):
    """The game checks every file read from the data install against the BRH's fourth word."""
    data, header = archive
    for h, off, size, word in brp.index(header)[::97]:
        assert brp.checksum(data[off:off + -(-size // 2048) * 2048]) == word, f"{h:08x}"


def test_the_game_reads_changed_entries_from_the_disc():
    """The program's test: an offset behind the original archive's end never goes to the install data."""
    hook, *stub = ebootw.install_code(brp.FINAL_SIZE)
    assert hook[0] == ebootw.INSTALL_HOOK and hook[2] >> 16 == 0x1000  # b
    words = {at: new for at, _, new in stub}
    jump = lambda at, w: at + 4 + ((w & 0xFFFF) - ((w & 0x8000) << 1)) * 4
    assert jump(hook[0], hook[2]) == ebootw.INSTALL_CODE
    assert jump(ebootw.INSTALL_CODE + 32, words[ebootw.INSTALL_CODE + 32]) == ebootw.INSTALL_BACK
    assert (words[ebootw.INSTALL_CODE + 8] & 0xFFFF) << 16 | words[ebootw.INSTALL_CODE + 12] & 0xFFFF == brp.FINAL_SIZE

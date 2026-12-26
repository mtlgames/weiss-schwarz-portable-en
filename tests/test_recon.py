"""Phase 1: the formats recorded in docs/re/ hold on the dump."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bin_format
import brp
import iso9660
import luac
import pgd
from editions import EDITIONS

pytestmark = pytest.mark.skipif(not EDITIONS["weiss"]["rom"].is_file(), reason="needs the Weiss dump")


@pytest.fixture(scope="module")
def final():
    return [brp.unpacked(data) for _, data in brp.entries()]


def test_archive_index(final):
    assert len(final) == 11396


def test_lua_chunks_roundtrip(final):
    chunks = [d for d, kind in final if kind == "luac"]
    assert len(chunks) == 2040
    assert all(luac.dump(luac.parse(d)) == d for d in chunks)


def test_bin_tables_parse(final):
    tables = [d for d, kind in final if kind in ("bin", "gz.BIN")]
    assert len(tables) == 6253
    for d in tables:
        bin_format.pools(d)


def test_install_data_is_the_final_archive():
    with open(EDITIONS["weiss"]["rom"], "rb") as f:
        files = {p: (lba, size) for p, lba, size, _ in iso9660.listing(f)}
        f.seek(files["/PSP_GAME/INSDIR/INSTALL.BIN"][0] * 2048)
        head = f.read(0x90 + 0x10000)
        f.seek(files["/PSP_GAME/USRDIR/FILES/__FINAL.BRP"][0] * 2048)
        plain = f.read(0x10000)
    info = pgd.open_header(head[:0x90])
    assert info["data_size"] == 600 << 20
    assert pgd.Stream(info["dkey"], info["vkey"]).xor(head[struct.calcsize("<36I"):]) == plain

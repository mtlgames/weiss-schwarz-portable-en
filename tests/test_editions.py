"""The two editions share their data files, so one script serves both."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import iso9660
from editions import EDITIONS

pytestmark = pytest.mark.skipif(not all(e["rom"].is_file() for e in EDITIONS.values()), reason="needs both dumps")


def test_same_layout_and_disc_ids():
    layouts = []
    for e in EDITIONS.values():
        with open(e["rom"], "rb") as f:
            files = iso9660.listing(f)
            layouts.append([(p, lba, size) for p, lba, size, _ in files])
            lba, size = next((l, s) for p, l, s, _ in files if p.endswith("/PSP_GAME/PARAM.SFO"))
            f.seek(lba * 2048)
            assert e["id"].encode() in f.read(size)
    assert layouts[0] == layouts[1]

"""tools/verify.py must notice a write the build may not make."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import verify  # noqa: E402


def test_only_replaced_files_and_their_records_may_change(tmp_path):
    old = bytearray(40 * 2048)
    new = bytearray(old)
    files = {"/PSP_GAME/SYSDIR/EBOOT.BIN": (20, 4096, 18 * 2048), "/PSP_GAME/USRDIR/other": (30, 100, 19 * 2048)}
    for sector in (16, 18, 19, 20, 21):  # the volume descriptor, both records, the replaced file
        new[sector * 2048] = 1
    (tmp_path / "old").write_bytes(old)
    (tmp_path / "new").write_bytes(new)
    assert verify.stray_writes(tmp_path / "old", tmp_path / "new", files) == []
    new[30 * 2048 + 5] = 1
    new[22 * 2048] = 1
    (tmp_path / "new").write_bytes(new)
    assert verify.stray_writes(tmp_path / "old", tmp_path / "new", files) == [22, 30]

"""tools/verify.py must notice a write the build may not make, and an image that loads something else."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import iso9660  # noqa: E402
import verify  # noqa: E402

EBOOT, OTHER, VOICE = "/EBOOT.BIN", "/OTHER.BIN", verify.VOICE.rsplit("/", 1)[1]


def record(name, lba, size, folder=False):
    out = bytearray(33 + len(name) + (len(name) + 1) % 2)
    out[0] = len(out)
    out[2:10], out[10:18] = verify.both(lba), verify.both(size)
    out[25], out[32] = 2 * folder, len(name)
    out[33:33 + len(name)] = name
    return bytes(out)


def image(path, files):
    """A small ISO9660 image: {name: bytes} in its root directory, at sector 18."""
    data = bytearray(19 * 2048)
    data[16 * 2048 + 1:16 * 2048 + 6] = b"CD001"
    data[16 * 2048 + 156:16 * 2048 + 190] = record(b"\0", 18, 2048, folder=True)
    records = b""
    for name, content in files.items():
        records += record(name.encode(), len(data) // 2048, len(content))
        data += content.ljust(verify.sectors(len(content)) * 2048, b"\0")
    data[18 * 2048:18 * 2048 + len(records)] = records
    path.write_bytes(data)


def built(tmp_path, monkeypatch):
    """(old, new, replaced files, movie patches): a program that grows, a file that shrinks, a movie in place."""
    monkeypatch.setattr(verify, "VOICE", "/" + VOICE)
    old, new = tmp_path / "old.iso", tmp_path / "new.iso"
    image(old, {"EBOOT.BIN": b"J" * 3000, "OTHER.BIN": b"o" * 5000, VOICE: b"v" * 9000})
    replaced = {EBOOT: b"E" * 9000, OTHER: b"n" * 100}
    iso9660.patch(str(old), str(new), replaced)
    films = [(4000, b"m" * 200)]
    with open(new, "r+b") as f:
        f.seek(verify.listing(new)["/" + VOICE][0] * 2048 + 4000)
        f.write(films[0][1])
    return old, new, replaced, films


def poke(path, offset, raw):
    with open(path, "r+b") as f:
        f.seek(offset)
        f.write(raw)


def test_the_built_image_is_the_original_and_the_writes(tmp_path, monkeypatch):
    assert verify.image_faults(*built(tmp_path, monkeypatch)) == []


def test_a_directory_rolled_back_to_the_japanese_program_is_a_fault(tmp_path, monkeypatch):
    """The patched program is in the image, appended, but the directory loads the original one."""
    old, new, replaced, films = built(tmp_path, monkeypatch)
    lba, size, at = verify.listing(old)[EBOOT]
    poke(new, at + 2, verify.both(lba) + verify.both(size))
    faults = verify.image_faults(old, new, replaced, films)
    assert any(f.startswith(f"{EBOOT}: the directory has it at sector {lba}") for f in faults), faults
    assert any(f.startswith(f"{EBOOT}: the directory selects other bytes") for f in faults), faults


def test_any_other_write_is_a_fault(tmp_path, monkeypatch):
    old, new, replaced, films = built(tmp_path, monkeypatch)
    good = new.read_bytes()
    files = verify.listing(new)
    for offset in (100, files[OTHER][0] * 2048 + 100, files["/" + VOICE][0] * 2048, files[EBOOT][0] * 2048 + 8999,
                   files[EBOOT][0] * 2048 + 9001, len(good)):
        new.write_bytes(good)
        poke(new, offset, struct.pack("B", 7))
        assert verify.image_faults(old, new, replaced, films), offset
    new.write_bytes(good)
    assert verify.image_faults(old, new, replaced, [(4000, b"m" * 200), (4100, b"m" * 200)])

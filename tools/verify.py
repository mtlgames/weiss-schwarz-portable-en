"""The built images against the originals, byte for byte: `check.py inserted` runs it after a fresh build.

  verify.py [weiss|schwarz ...]     the images in build/, as tools/build.py left them

- What the build writes is worked out again (build.contents), laid over the original the way tools/iso9660.py places it,
  and the built image must be exactly that: the files at their extents, their directory fields, the volume size and the
  movies. Nothing else differs, no two files share a sector, and the program the directory selects is the patched one.
- In the archive only the text tables and their listings, scripts, fonts, save icon packs and the entries with drawn
  textures differ; every copy of every texture the label tables and card mappings name holds the English picture.
- The install data is the original's, and holds every archive entry the game would read from it.
- The 15 climax movies keep their layout and decode."""
import hashlib
import struct
import sys

import brp
import build
import gfx
import iso9660
import movies
import textures
from editions import EDITIONS, ROOT

FILES = brp.FILES
ARCHIVE, INDEX = build.BRP, build.BRH
VOICE = movies.VOICE
EBOOT = build.EBOOT
TEXT_KINDS = ("bin", "gz.BIN", "luac")
SECTOR = 2048
CHUNK = 1 << 20


def listing(path):
    with open(path, "rb") as f:
        return {p: (lba, size, record) for p, lba, size, record in iso9660.listing(f)}


def read(path, files, name):
    lba, size, _ = files[name]
    with open(path, "rb") as f:
        f.seek(lba * SECTOR)
        data = bytearray(size)
        view, at = memoryview(data), 0
        while at < size:  # in pieces: one read of the whole archive fails with EINVAL when memory is short
            got = f.readinto(view[at:at + CHUNK])
            if not got:
                raise EOFError(f"{name}: the image ends {size - at} bytes early")
            at += got
        return bytes(data)


def sectors(size):
    return (size + SECTOR - 1) // SECTOR


def both(value):
    return struct.pack("<I", value) + struct.pack(">I", value)


def planned(old, files, replaced, films):
    """-> (writes [(offset, bytes, what)], extents {path: (lba, size)}, length) of the image built from `old`.

    A replacement that needs no more sectors than the original stays; a larger one goes to the end of the image."""
    with open(old, "rb") as f:
        end = f.seek(0, 2)
    writes, extents = [], {name: (lba, size) for name, (lba, size, _) in files.items()}
    for name, data in replaced.items():
        lba, size, record = files[name]
        if sectors(len(data)) <= sectors(size):
            raw = data if len(data) >= sectors(size) * SECTOR else data.ljust(sectors(size) * SECTOR, b"\0")
        else:
            lba, raw = end // SECTOR, data.ljust(sectors(len(data)) * SECTOR, b"\0")
            end += len(raw)
        extents[name] = lba, len(data)
        writes += [(lba * SECTOR, raw, name), (record + 2, both(lba), f"{name}: its record's place"),
                   (record + 10, both(len(data)), f"{name}: its record's size")]
    writes.append((16 * SECTOR + 80, both(end // SECTOR), "the volume size"))
    writes += [(extents[VOICE][0] * SECTOR + off, data, f"the movie at {off:#x}") for off, data in films]
    return sorted(writes, key=lambda w: w[0]), extents, end


def overlaps(writes, extents):
    """Writes that touch one another, and files that share a sector."""
    bad = [f"the writes of {a[2]} and {b[2]} overlap" for a, b in zip(writes, writes[1:]) if a[0] + len(a[1]) > b[0]]
    spans = sorted((lba, lba + sectors(size), name) for name, (lba, size) in extents.items() if size)
    return bad + [f"{a[2]} and {b[2]} share a sector" for a, b in zip(spans, spans[1:]) if a[1] > b[0]]


def differences(old, new, writes, length):
    """The sectors of `new` that are not the original with the writes laid over it."""
    out, first = [], 0
    with open(old, "rb") as a, open(new, "rb") as b:
        for at in range(0, length, CHUNK):
            want = bytearray(a.read(CHUNK).ljust(min(CHUNK, length - at), b"\0"))
            while first < len(writes) and writes[first][0] + len(writes[first][1]) <= at:
                first += 1
            for off, data, _ in writes[first:]:
                if off >= at + len(want):
                    break
                low, high = max(off, at), min(off + len(data), at + len(want))
                want[low - at:high - at] = data[low - off:high - off]
            got = b.read(len(want))
            if got != want:
                out += [(at + i) // SECTOR for i in range(0, len(want), SECTOR) if got[i:i + SECTOR] != want[i:i + SECTOR]]
        if b.read(1):
            out.append(length // SECTOR)
    return out


def image_faults(old, new, replaced, films):
    """What is wrong with the layout and the bytes of a built image."""
    files, built = listing(old), listing(new)
    if set(files) != set(built):
        return ["the image lists other files"]
    writes, extents, length = planned(old, files, replaced, films)
    bad = overlaps(writes, extents)
    bad += [f"{name}: the directory has it at sector {built[name][0]}, {built[name][1]} bytes; expected sector {lba}, "
            f"{size} bytes" for name, (lba, size) in extents.items() if built[name][:2] != (lba, size)]
    bad += [f"{name}: the directory selects other bytes than the build's" for name, data in replaced.items()
            if read(new, built, name) != data]
    if stray := differences(old, new, writes, length):
        owners = sorted({name for name, (lba, size) in extents.items()
                         for s in stray[:50] if lba <= s < lba + sectors(size)})
        bad.append(f"{len(stray)} sectors are not what the build writes, first {stray[:5]} {owners}")
    return bad


def archive_faults(old, new, names):
    """What is wrong in the built archive; `old` and `new` are {hash: stored bytes}."""
    import gamefont
    bad = []
    fonts = set(map(brp.name_hash, gamefont.FONTS))
    packs = {int(name, 16): edition for edition, name in gfx.SAVE_ICONS.items()}
    drawn = {c[1] for c in textures.copies()}
    plain = {}
    for h, stored in new.items():
        if stored == old[h]:
            continue
        data, kind = brp.unpacked(stored)
        plain[h] = data
        listed = names.get(h, "").endswith(".BXI")
        if not (h in drawn or h in fonts or h in packs or listed or kind in TEXT_KINDS):
            bad.append(f"archive entry {h:08x} ({kind}) changed: not text, font or picture")
    bad += [f"texture {key}: the archive has no copy of it" for key in
            sorted(set(textures.keys()) - {c[0] for c in textures.copies()})]
    for key, h, at, size, md5 in textures.copies():
        data = plain.get(h, b"")[at:at + size]
        if hashlib.md5(data or brp.unpacked(new[h])[0][at:at + size]).hexdigest() == md5:
            bad.append(f"texture {key}: the copy in entry {h:08x} at {at:#x} is the Japanese picture")
        elif data != (textures.GIM / f"{key}.gim").read_bytes():
            bad.append(f"texture {key}: the copy in entry {h:08x} at {at:#x} is not the English picture")
    for h, edition in packs.items():
        before, after = brp.unpacked(old[h])[0], plain.get(h) or brp.unpacked(new[h])[0]
        for at, key in textures.save_icons(edition):
            room = before.index(b"IEND", at) + 8
            if before[at:room] == after[at:room]:
                bad.append(f"save icon {key} is the Japanese picture")
    return bad


def verify(edition, replaced, films):
    old, new = EDITIONS[edition]["rom"], EDITIONS[edition]["out"]
    bad = image_faults(old, new, replaced, films)
    files, built = listing(old), listing(new)
    if set(files) != set(built):
        return [f"{edition}: {fault}" for fault in bad]
    for name in [EBOOT, *textures.disc_pictures(edition)]:
        if read(old, files, name) == read(new, built, name):
            bad.append(f"{name} is the Japanese one")

    def entries(image, table):
        data = read(image, table, ARCHIVE)
        return data, {h: data[off:off + size] for h, off, size, _ in brp.index(read(image, table, INDEX))}

    (_, before), (archive, after) = entries(old, files), entries(new, built)
    names = dict(line.split("\t") for line in (ROOT / "work/names.tsv").read_text(encoding="utf-8").splitlines())
    if set(before) != set(after):
        bad.append("the archive holds other entries")
    else:
        bad += archive_faults(before, after, {int(h, 16): n for h, n in names.items()})

    # every entry, as the game checks what it reads from a data install
    bad += [f"archive entry {h:08x} fails the game's checksum"
            for h, off, size, word in brp.index(read(new, built, INDEX))
            if brp.checksum(archive[off:off + -(-size // 2048) * 2048]) != word]

    # the install data is the Japanese archive, untouched (image_faults): the game reads from it every entry that
    # starts inside it, so each of those must be the original's
    original = read(old, files, ARCHIVE)
    bad += [f"archive entry {h:08x} at {off:#x} differs from what the data install holds"
            for h, off, size, _ in brp.index(read(new, built, INDEX))
            if off < len(original) and archive[off:off + size] != original[off:off + size]]
    return [f"{edition}: {fault}" for fault in bad]


def main(argv):
    names = argv or list(EDITIONS)
    replaced, films = build.contents(names)
    bad = [f"movie {base}: {p}" for (_, old, base), (_, new) in zip(movies.movies(), films)
           for p in movies.problems(old, new) + ["it is the Japanese one"] * (old == new)]
    for edition in names:
        bad += verify(edition, replaced[edition], films)
    print(*bad, sep="\n", end="\n" * bool(bad))
    print(f"{len(names)} images, {len(textures.copies())} texture copies, {len(films)} movies, {len(bad)} problems")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

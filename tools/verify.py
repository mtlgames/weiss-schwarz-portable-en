"""The built images against the originals, byte for byte: `check.py inserted` runs it after a fresh build.

  verify.py [weiss|schwarz ...]     the images in build/, as tools/build.py left them

- Nothing of the image outside the files the build replaces (and their directory records) differs from the original.
- In the archive only the text tables and their listings, scripts, fonts, save icon packs and the entries with drawn
  textures differ; every copy of every drawn texture holds the encoded English picture.
- The install data holds the same archive.
- In the voice archive only the 15 climax movies differ, and each keeps its layout and decodes."""
import hashlib
import sys

import brp
import gfx
import iso9660
import movies
import pgd
import textures
from editions import EDITIONS, ROOT

FILES = brp.FILES
ARCHIVE, INDEX = FILES + "__FINAL.BRP", FILES + "_FINAL.BRH"
VOICE = movies.VOICE
INSTALL = "/PSP_GAME/INSDIR/INSTALL.BIN"
REPLACED = [ARCHIVE, INDEX, INSTALL, "/PSP_GAME/SYSDIR/EBOOT.BIN", VOICE]
PICTURES = ["/PSP_GAME/ICON0.PNG", "/PSP_GAME/PIC0.PNG", "/PSP_GAME/PIC1.PNG", "/PSP_GAME/INSDIR/ICON0.PNG"]
TEXT_KINDS = ("bin", "gz.BIN", "luac")
SECTOR = 2048


def listing(path):
    with open(path, "rb") as f:
        return {p: (lba, size, record) for p, lba, size, record in iso9660.listing(f)}


def read(path, files, name):
    lba, size, _ = files[name]
    with open(path, "rb") as f:
        f.seek(lba * SECTOR)
        return f.read(size)


def stray_writes(old, new, files):
    """The sectors of the original image that differ and belong to nothing the build may write."""
    allowed = {16}  # the volume descriptor holds the size
    for name, (lba, size, record) in files.items():
        allowed.add(record // SECTOR)
        if name in REPLACED or name in PICTURES:
            allowed.update(range(lba, lba + -(-size // SECTOR)))
    stray, at, step = [], 0, 512
    with open(old, "rb") as a, open(new, "rb") as b:
        while chunk := a.read(step * SECTOR):
            other = b.read(len(chunk))
            if chunk != other:
                stray += [at + i // SECTOR for i in range(0, len(chunk), SECTOR)
                          if chunk[i:i + SECTOR] != other[i:i + SECTOR] and at + i // SECTOR not in allowed]
            at += step
    return stray


def archive_faults(old, new, names):
    """What is wrong in the built archive; `old` and `new` are {hash: stored bytes}."""
    import gamefont
    bad = []
    fonts = set(map(brp.name_hash, gamefont.FONTS))
    packs = {int(name, 16) for name in gfx.SAVE_ICONS.values()}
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
    for key, h, at, size, _ in textures.copies():
        data = plain.get(h, b"")
        if data[at:at + size] != (textures.GIM / f"{key}.gim").read_bytes():
            bad.append(f"texture {key}: the copy in entry {h:08x} at {at:#x} is not the English picture")
    for h in packs - set(plain):
        bad.append(f"save icon pack {h:08x} is unchanged")
    return bad


def verify(edition, films):
    old, new = EDITIONS[edition]["rom"], EDITIONS[edition]["out"]
    files, built = listing(old), listing(new)
    bad = []
    if set(files) != set(built):
        return [f"{edition}: the image lists other files"]
    if stray := stray_writes(old, new, files):
        bad.append(f"{len(stray)} sectors changed outside the replaced files, first {stray[:5]}")
    for name in PICTURES:
        if name in files and read(old, files, name) == read(new, built, name):
            bad.append(f"{name} is the Japanese picture")

    def entries(image, table):
        data = read(image, table, ARCHIVE)
        return data, {h: data[off:off + size] for h, off, size, _ in brp.index(read(image, table, INDEX))}

    (_, before), (archive, after) = entries(old, files), entries(new, built)
    names = dict(line.split("\t") for line in (ROOT / "work/names.tsv").read_text(encoding="utf-8").splitlines())
    if set(before) != set(after):
        bad.append("the archive holds other entries")
    else:
        bad += archive_faults(before, after, {int(h, 16): n for h, n in names.items()})

    install = ROOT / "work/verify_install.bin"
    install.write_bytes(read(new, built, INSTALL))
    if pgd.decrypt(install, limit=len(archive)) != archive:
        bad.append("the install data holds another archive")
    install.unlink()

    voice, now = read(old, files, VOICE), read(new, built, VOICE)
    if len(voice) != len(now):
        bad.append("the voice archive has another size")
    else:
        rest = bytearray(now)
        for off, data in films:
            if now[off:off + len(data)] != data or voice[off:off + len(data)] == data:
                bad.append(f"the movie at {off:#x} is not the English one")
            rest[off:off + len(data)] = voice[off:off + len(data)]
        if hashlib.sha1(rest).digest() != hashlib.sha1(voice).digest():
            bad.append("the voice archive changed outside the climax movies")
    return [f"{edition}: {fault}" for fault in bad]


def main(argv):
    films = movies.patches()
    bad = [f"movie {base}: {p}" for (_, old, base), (_, new) in zip(movies.movies(), films)
           for p in movies.problems(old, new)]
    for edition in argv or EDITIONS:
        bad += verify(edition, films)
    print(*bad, sep="\n", end="\n" * bool(bad))
    print(f"{len(argv or EDITIONS)} images, {len(textures.copies())} texture copies, {len(films)} movies, "
          f"{len(bad)} problems")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

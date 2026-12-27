# Disc, archives, install data

Both editions: every data file is identical (only EBOOT, PARAM.SFO, UMD_DATA, ICON0, PIC0, PIC1 differ).

## Disc (`PSP_GAME/`) - verified (iso9660 listing)
- `USRDIR/FILES/_FINAL.BRH` + `__FINAL.BRP` (289,748,992 bytes): everything except audio/movies.
- `USRDIR/FILES/_VOICE.BRH` + `__VOICE.BRP`: 11,309 RIFF audio and 15 PSMF movies.
- `INSDIR/INSTALL.BIN` (638,976,144 bytes): PGD, see below.
- `SYSDIR/EBOOT.BIN` `~PSP`-encrypted; `pyeboot.decrypt` gives the plain ELF (1,937,393 bytes). `BOOT.BIN` is zeros.

## BRH / BRP - verified (parsed; every offset and size lands inside the BRP, no overlaps)
`BRH`: u32 n, u32 n, then four u32[n] arrays: name hash (sorted ascending), offset in the BRP (multiple of 2048),
size, fourth word. FINAL has n = 11,396, and the files cover the whole BRP.
- Fourth word: **checksum of the entry's sectors** - verified. The name hash's CRC-32 over `size` rounded up to 2048,
  padding included (which is why identical files differ). Loads from the disc ignore it; loads from the **data
  install** check it (state machine, `0xce58`) and on a mismatch the game shows "The install data could not be
  loaded" and turns the install off. `brp.pack` makes it again for every changed entry; `tools/verify.py` checks all.
- Padding after each entry (to the next multiple of 2048, 15.6 MB in all) is random-looking filler, not zeros.
- `brp.pack` leaves every original byte in place and appends changed entries at the end (Data install, below).
  Changed gzip entries are recompressed at level 9 with the game's header (no level reproduces the original
  stream; the game loads ours).
- Name hash: **verified** (read from the game's own table in RAM; matches the scripts it loads): CRC-32 of the
  upper-case path, polynomial 0x04C11DB7, MSB first, init 0, result inverted (`brp.name_hash`).
  `python -X utf8 tools/brp.py names` recovers 8,474 of the 11,396 paths into `work/names.tsv`.

## FINAL contents - verified (all unpacked into `work/unpacked/<hash>.<kind>`)
| Kind | Count | Notes |
|---|---|---|
| `BIN\0` tables | 6,004 raw + 249 gzip | `docs/re/text.md` |
| Lua 5.1 chunks | 2,040 | `docs/re/text.md` |
| gzip | 3,236 total | 2,510 GIM, 249 BIN, 208 OMG models, the rest packs |
| packs (gzip or raw) | 270 | `u32 align, u32 n, u32 offset[n], u32 size[n]`, then NUL-padded names up to `align`; hold GMO, GIM, 22 PNG, sound banks |
| RIFF | 109 | audio |

gzip members carry no file name and start `1f 8b 08 00 00 00 00 00 04 00` (XFL 4, OS 0), followed by a raw deflate
stream that looks like zlib level 1. The identity build keeps the original bytes of unchanged files.

## Data install: left original, changed entries read from the disc - verified in PPSSPP
The build does not touch `INSTALL.BIN`. It is encrypted by position, so rewriting it put the changed data, and the
unchanged pieces inside recompressed entries, into the patch a second time as bytes xdelta could not copy from the dump
(181 MB of a 298 MB patch). Instead:
- `brp.pack` appends every changed entry behind the original end (289,748,992) and leaves every original byte in place;
- the program's request setup (`0xc7ec`) turns a disc request into an install request at `0xc838`; a stub at `0x6ed4`
  (a function nothing calls) does that only when the entry's offset is inside the original archive
  (`ebootw.install_code`). Entry offsets are the request's `+0x30 -> +0x10`.
`tools/verify.py` checks that every entry inside the original end equals the original. Booted: install, reboot, new
game up to name entry, reading both.

## INSTALL.BIN - verified (`tools/pgd.py`, full decrypt compared with the disc)
PGD, drm_type 1, key_index 1, data_size 629,145,600 (600 MiB), block_size 1024, data_offset 0x90. No game key: the
version key comes from the header MAC at 0x70.
The plain data is **`__FINAL.BRP` followed by zeros**. The BRH stays on the disc.
- The data-install option copies it to the memory stick; both editions use `PSP/SAVEDATA/ULJS00420DAT`.
- MAC chain - **verified** (all 614,400 recomputed from the disc's bytes match): a 16-byte MAC per 1 KiB block of
  ciphertext in the table at data_offset + data_size; the table's MAC at header 0x60; the header MACs at 0x70 (over
  0..0x70) and 0x80 (over 0..0x80, fixed key). PPSSPP doesn't check the block MACs; a real PSP does.

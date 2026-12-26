# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [archive.md](archive.md) | disc layout, BRH/BRP, packs, gzip, INSTALL.BIN (PGD) | verified; name hash and BRH fourth word unknown |
| [text.md](text.md) | encoding, Lua chunks, BIN tables, EBOOT, the `script/` format, control codes | verified, fonts, boxes and the insert side too; two highlight codes guessed |
| [graphics.md](graphics.md) + `graphics.tsv` | GIM formats, survey of Japanese drawn as graphics | survey done; 1,241 images need a new encoder |

# Text

Encoding everywhere: **Shift-JIS (cp932)**, NUL-terminated - verified (decoded strings read as Japanese in all
three sources). The EBOOT imports `sceLibFont` (loads `disc0:/.../MODULE/LIBFONT.PRX`); no `.pgf` path in it, so the
glyphs are **guessed** to come from the console's system font. Settle font, widths and line limits in the engine spike.

## Where the Japanese is - verified (`tools/extract.py`, `tests/test_extract.py`)
| Source | What | `script/` |
|---|---|---|
| Lua constants (1,411 of 2,040 chunks) | dialogue, choices, speaker names, tutorial, menus, credits | `events/`, `lua/`, `names.json` |
| `BIN\0` table pools (97 files) | help and tutorial text, achievements, items, decks, requests | `bin/` |
| EBOOT strings (rodata 0x10c440-0x141400) | card names, traits, flavor and ability text, battle choices, system | `eboot/` |
| Graphics | `docs/re/graphics.md` | |

29,994 unique strings, 741,000 characters. Non-script files (images, models, packs) hold no Japanese strings
(scanned for NUL-terminated kana sentences).

## The script - verified
`script/**/*.json`: one entry per unique Japanese string, `{id, jp, en, box, speaker?, card?, status?}`; the first
source wins (speaker names, EBOOT, BIN, menus, events in number order) and the build looks English up by `jp`.
`status: auto` marks punctuation-only lines the extractor converted itself. `python -X utf8 tools/extract.py` reruns
it and keeps the English. Tags (`tools/textcodec.py`): `\n`, `{br}` (§), `{page}` (＃), `{hl}{/hl}`, `{hl2}{/hl2}`,
`{i:eaXX}` (glyph codes), `{given} {family} {p1} {p2} {eg} {kishi}` (name placeholders). A rerun carries `en`,
`status`, `note`, `max`, `dup`.

Box `key` (19 strings): card-name fragments the Lua card effects search for. Their English must be a substring of the
English card names it selects. Trait and card-name strings the scripts search for in full share the EBOOT entry, so
translating that entry translates both (phase 7 must feed the same table to Lua and EBOOT).

## Lua 5.1 chunks - verified (`tools/luac.py`: `dump(parse(x)) == x` on all 2,040)
Header `1b 4c 75 61 51 00 01 04 04 04 08 00` (little-endian, 32-bit size_t, double numbers). Debug info stripped.
Text is in string constants, so it can change length freely. Message tables use the keys `messagename` (speaker;
`麩` = no name) and `messagetext` (lines split with `\n`), `voicename` (voice id); choices are arguments of
`funcMessageChoice`. No Japanese constant is compared with `==` or used as a table key (`tools/luatext.py` follows
every constant to its use); the ones passed to `WSBATTLEFIELD.EXTRACTION/ADDDISTINCTION/ADDCARDNAME` select cards
by name or trait.
Placeholders: `<主人公苗字>`, `<主人公名前>` (player's family and given name), `<主人公○○>`, `<主人公△△>`, `<江賀○>`,
`<岸>` - keep them byte for byte unless the EBOOT code that replaces them is patched.

## `BIN\0` tables - verified (`tools/bin_format.py` parses all 6,502)
`"BIN\0"`, u32 n, n pairs (u32 pool offset, u32 tree offset). Pool: u32 count, u32 offsets[count] relative to the
pool start, NUL-terminated strings. A tree of values (markers `AA..`, `BB..`, `CC..`) follows each pool and refers
to strings by index. Layout is regular in all tables: header, then pool, padding to 4, tree (ends `BBBBBBBB
00000000`), next pool. `bin_format.build` rewrites pools and offsets; `build(data, {})` is byte-identical on every
table (**verified**, test); that the game accepts longer strings is a **guess** until the marker build boots.

## EBOOT - verified (program headers)
Plain ELF, two PT_LOAD: text+rodata (file 0xc0, vaddr 0, 0x10bea4) and data (file 0x16b500, vaddr 0x16b428,
.bss only, 0x3b80 file bytes 0 / memsz), relocations in a 0x700000A0 segment (0x69158 bytes). Every Japanese
string is reached through relocated pointers to its start (3,749 `R_MIPS_32` words, 69 `lui`+low-half pairs; a low
half takes the last `lui` of its base register, `eboot.Elf.refs`), none into its middle (test), so a longer string
can be moved and repointed. No free space is needed up front: the data segment can be grown (platform notes).
The Schwarz ELF differs from Weiss in 66 bytes (two spots 0x23a48-0x23af8, one byte 0x17d560); its strings are the
same (test).

Card table at 0x14c108: 60-byte records of nine string pointers (id, code, name, rarity, type, color, two traits,
flavor) and six words of numbers. 0x163768-0x164bd4: array of ability keyword/text pointers. 0x14ae2c: battle
choice labels. Below 0x141400 a few pieces that decode as text are data (`eboot.NOT_TEXT`).

## Control codes - **guess** (seen in strings, not yet proven in-game)
| Code | cp932 | Seen as |
|---|---|---|
| `\n` | 0a | line break in Lua and some BIN text |
| `§` | 81 98 | line break in card text and BIN help |
| `＃` | 81 94 | page break in help/tutorial text |
| `麁…鹽` (ea65/ea64) | | highlighted term |
| `鸞…鸛` (ea61/ea60) | | second highlight style |
| `鵲 鶉 鵝 鵤` (ea46, ea47, ea40, ea42) | | card ability icons in card text |
| `鶺 鷙 鷓 鷆` (ea54, ea58, ea59, ea55) | | button glyphs in menu hints |

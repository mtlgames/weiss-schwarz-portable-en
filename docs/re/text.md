# Text

Encoding everywhere: **Shift-JIS (cp932)**, NUL-terminated - verified (decoded strings read as Japanese in all
three sources). The EBOOT imports `sceLibFont` (loads `disc0:/.../MODULE/LIBFONT.PRX`); no `.pgf` path in it, so the
glyphs are **guessed** to come from the console's system font. Settle font, widths and line limits in the engine spike.

## Where the Japanese is (Weiss; counts from recon)
| Source | Unique strings | Characters | What |
|---|---|---|---|
| Lua constants (1,411 of 2,040 chunks) | 24,627 | ~634,000 | story and event dialogue, tutorial, choices |
| `BIN\0` table pools (97 files) | 2,031 | ~53,000 | help/tutorial text, achievements, items, decks, requests |
| EBOOT data (0x10c440-0x1d8000) | ~3,500 | ~85,000 | card names, flavor and ability text, system messages |
| Graphics | | | `docs/re/graphics.md` |

The same story text repeats across route files, so translate by unique string.

## Lua 5.1 chunks - verified (`tools/luac.py`: `dump(parse(x)) == x` on all 2,040)
Header `1b 4c 75 61 51 00 01 04 04 04 08 00` (little-endian, 32-bit size_t, double numbers). Debug info stripped.
Text is in string constants, so it can change length freely. Message tables use the keys `messagename` (speaker;
`麩` = no name) and `messagetext` (lines split with `\n`), `voicename` (voice id), and the choice keys near
`choiceanswer`/`talktext`. Strings that are also compared in code must not be translated blindly (check in phase 4).
Placeholders: `<主人公苗字>`, `<主人公名前>` (player's family and given name), `<主人公○○>`, `<主人公△△>`, `<江賀○>`,
`<岸>` - keep them byte for byte unless the EBOOT code that replaces them is patched.

## `BIN\0` tables - verified (`tools/bin_format.py` parses all 6,502)
`"BIN\0"`, u32 n, n pairs (u32 pool offset, u32 tree offset). Pool: u32 count, u32 offsets[count] relative to the
pool start, NUL-terminated strings. A tree of values (markers `AA..`, `BB..`, `CC..`) follows each pool and refers
to strings by index. **guess:** changing string lengths only needs the pool offsets, the pairs and padding rewritten;
prove with a rebuild test in phase 4.

## EBOOT - verified (program headers)
Plain ELF, two PT_LOAD: text+rodata (file 0xc0, vaddr 0, 0x10bea4) and data (file 0x16b500, vaddr 0x16b428,
.bss only, 0x3b80 file bytes 0 / memsz), relocations in a 0x700000A0 segment (0x69158 bytes). Strings are
referenced through relocated pointers (e.g. card string at va 0x11f308 has one `R_MIPS_32` word at file 0x158890), so
longer strings can be repointed. No free space is needed up front: the data segment can be grown (platform notes).
The Schwarz ELF differs from Weiss in 66 bytes (two spots 0x23a48-0x23af8, one byte 0x17d560).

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

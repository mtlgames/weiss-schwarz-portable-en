# Text

Encoding everywhere: **Shift-JIS (cp932)**, NUL-terminated - verified (decoded strings read as Japanese in all
three sources). Fonts, boxes and the build side are at the end of this file.

## Where the Japanese is - verified (`tools/extract.py`, `tests/test_extract.py`)
| Source | What | `script/` |
|---|---|---|
| Lua constants (1,411 of 2,040 chunks) | dialogue, choices, speaker names, tutorial, menus, credits | `events/`, `lua/`, `names.json` |
| `BIN\0` table pools (97 files) | help and tutorial text, achievements, items, decks, requests | `bin/` |
| EBOOT strings (rodata 0x10c440-0x141400) | card names, traits, flavor and ability text, battle choices, system | `eboot/` |
| Graphics | `docs/re/graphics.md` | |

29,783 unique strings, 767,000 characters (abilities count as whole texts). Non-script files (images, models, packs) hold no Japanese strings
(scanned for NUL-terminated kana sentences).

## The script - verified
A line that needs other English in one event scene ("ああ。" is "Yeah.", but Minami says "Indeed.") has an entry in
`script/scene_lines.json`: id `<shared id>.<scene number>`, `scene`, and `name` (a speaker the scene already uses, `麩` for
the hero) where the original's name plate is wrong. Each event is its own Lua chunk, so the build (`insert.scripts`) can
word it there only. Before changing a short reply, look at every scene that shows it: the `==` lines in
`work/qa/story/chapters/`.

`script/**/*.json`: one entry per unique Japanese string, `{id, jp, en, box, speaker?, card?, status?}`; the first
source wins (speaker names, EBOOT, BIN, menus, events in number order) and the build looks English up by `jp`.
`status: auto` marks punctuation-only lines the extractor converted itself. `python -X utf8 tools/extract.py` reruns
it and keeps the English. Tags (`tools/textcodec.py`): `\n`, `{br}` (§), `{page}` (＃), `{hl}{/hl}`, `{hl2}{/hl2}`,
`{i:eaXX}` (glyph codes), `{given} {family} {p1} {p2} {eg} {kishi}` (name placeholders). A rerun carries `en`,
`status`, `note`, `max`, `dup`.

Box `key` (26 strings): pieces of card names that card effects search for. They stay Japanese in the build (below); the
English is what the ability texts quote. A key has an entry of its own even where the same Japanese is something else:
愛 is the trait "Love" and the name "Ai". Trait strings share one entry between Lua and EBOOT, so both are translated.

**How effects find cards** (`WSBATTLEFIELD.EXTRACTION`, 0x65dac; the string's meaning is the argument before it):
1 = start of a trait, 2 = piece of a card's name, 34 = whole name, 3 = keyword. The traits select the same cards in
English. Names don't (椎菜 and 椎名 are both Shiina, "Maid" holds "Mai"), so names are matched in Japanese: the build
stores each card's name as English, NUL, Japanese; a card in battle (object + 0x1c: list of names) gets the Japanese one,
the scripts and five constants of the program (`eboot.NAME_SEARCHES`) search in Japanese, and the five places that hand a
name on to be drawn read the English from the card table (`ebootw.NAME_CODE`, `NAME_CALLS`). **Verified** offline for
every search (`test_card_effects_select_the_same_cards`) and in a fight (`tools/debug/namecheck.py`).
The Japanese also finds a kanji inside another word (涼 "Ryo" in 涼宮 "Suzumiya"). `batches.py check` reports each card
whose English and Japanese disagree about a key; `script/exceptions.tsv` says why it is right, and the abilities name
such characters.
Box `keyword`: values a card search or effect compares with the EBOOT's copy and nothing draws (応援, trigger marks such
as ☆ and 溜) stay Japanese; the search window itself is a picture. Box `unused`: debug and dead text.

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
table (**verified**, test). The game reads longer strings (**verified**, marker build), but `X/Y.BXI` lists each table
`X/Y/Z.BXI` with its unpacked length, and a table longer than listed hangs the loader: `insert.listings` updates it.

## EBOOT - verified (program headers)
Plain ELF, two PT_LOAD: text+rodata (file 0xc0, vaddr 0, 0x10bea4) and data (file 0x16b500, vaddr 0x16b428,
.bss only, 0x3b80 file bytes 0 / memsz), relocations in a 0x700000A0 segment (0x69158 bytes). Every Japanese
string is reached through relocated pointers to its start (`R_MIPS_32` words and `lui`+low-half pairs), none into its
middle (test), so a longer string can be moved and repointed. Several `lui`s, one per branch and often in a delay slot,
can share one low half: `eboot.Elf.refs` walks the code to pair them (0x10c648 has four). A string can also follow a
number with no NUL between (0x10c9b8), so `eboot.strings` goes by references.
New strings go to the old ones' places first, then behind .bss: the data segment gets file bytes up to there
(`ebootw.grow`, **verified**: the marker build moves 330 KB there).
The Schwarz ELF differs from Weiss in 66 bytes (two spots 0x23a48-0x23af8, one byte 0x17d560); its strings are the
same (test).

Card table at 0x14c108: 60-byte records of nine string pointers (id, code, name, rarity, type, color, two traits,
flavor) and six words of numbers. 0x163768-0x164bd4: array of ability keyword/text pointers. 0x14ae2c: battle
choice labels. Below 0x141400 a few pieces that decode as text are data (`eboot.NOT_TEXT`).

Abilities: function 0x1bde8 joins up to 11 numbered pieces per ability record. The build replaces it with a lookup in
a table of whole strings, one per record (`ebootw.abilities`).

## Control codes - verified in the marker build, the two highlight codes a **guess**
| Code | cp932 | Seen as |
|---|---|---|
| `\n` | 0a | line break in Lua and some BIN text |
| `§` | 81 98 | line break in card text and BIN help |
| `＃` | 81 94 | page break in help/tutorial text, not in dialogue; in profiles it parts birthday, blood type and class |
| `麁…鹽` (ea65/ea64) | | highlighted term |
| `鸞…鸛` (ea61/ea60) | | second highlight style |
| ea40, ea42, ea46, ea47 and others from ea40 up | | card ability icons in card text |
| ea50-ea53 directions, ea54 ○, ea55 ×, ea56 △, ea57 □, ea58/59 L/R, ea5a/5b START, ea5c/5d SELECT | | button glyphs in menu hints |

## Fonts - verified (`tools/gamefont.py`; torture lines in `tools/debug/rulers.tsv`)
Five proportional bitmap fonts, 16 px high, 16 grey levels: `FONT/*/*.PGF` and `SYSTEM/FONTDEFAULT` (not Sony's PGF
format). The console's own font draws only the system's dialogs: message box, save list, keyboard. The build redraws
the ASCII letters from Fira Sans Condensed (`docs/fonts.md`); all of 0x20-0x7E and double spaces draw correctly.
The game reads `\` and `~` the JIS way and draws a star, so `insert.drawable` sends the full-width codes, whose glyphs
get the ASCII shape. FONTDEFAULT and FONTSTORY1 have no backslash at all: the lint forbids it.

**Narrow letters**: A-Z a-z 0-9 & exist a second time, about 3.8 px wide instead of 5.4 (Fira Sans Extra Condensed at
78%), under the codes of the half-width katakana U+FF61-FF9F: one byte each in cp932, no glyph and no text used them. They
take the places of 63 kanji the English text never shows, since a font must keep its number of glyphs. The script holds
plain letters; `fit.drawn` turns a text into narrow ones at build time when it belongs to a list or label group
(`fit.NARROW`), overflows in the normal letters and fits in the narrow ones. Seen in the game's own dialogue box with `tools/debug/viewer.py --tsv`.

## Boxes - verified (`docs/boxes.tsv`, a shot of each in `docs/boxes/`)
Scripts draw with `be.com("FONT","SET",box,text)`; a box is a `FONTINFO` record of a BIN table: font, canvas width and
height, alignment (`tools/fontboxes.py` lists boxes and follows each call to its text). `tools/fit.py` maps every
string to its boxes and holds the budgets: `fit.py` alone is the width gate, `fit.py show GROUP` lists a group. Budgets
are the canvas, or less where a frame or a neighbour hides part of it.
- Renderer: rasteriser 0x10a20, wrap 0x13470, its line-start rule 0x133b4, fit check 0xf5f4. It broke lines between
  any two letters; `ebootw.WRAP` makes it break at spaces and keeps the space at the row's end. A word wider than its
  box is a fault the lint catches. A word that moves to the next row is wiped from the old one; the wipe (0x135b8)
  missed its last column, which left a sliver, so the build wipes one more.
- Dialogue cuts at 384 px and two rows; the build breaks every row itself.
- Popup menus of the deck editor (rows starting with a full-width space) count rows for the cursor: one row a choice.

## Name slots - verified (`tools/debug/heapcheck.py` found it)
`FONT TEXTRAMSET` (0x106a0) keeps a drawn name for the fight as `{count, width, 16 characters, 256x16 pixels}` and
checks no size. A longer deck name overwrote its own picture and then the heap (crash some minutes later). The build
copies 16 characters whatever the length (0x109c8); the picture still limits these names to 256 px (test).
A deck of the player's own is stored with 24 bytes of name; a longer one is cut there without harm (route `deck-saved`
of `tour.tsv` saves and loads one). So the starter decks' names have at most 24 letters (test, D39).
The deck's owner is stored as two names, family name first; 0x6d604 joins them (`ebootw.OWNER_NAME`, D40).

## Player names and the other placeholders - verified (0x2d510-0x2d7a8, viewer, name entry in PPSSPP)
The message command replaces the six placeholders: `{given}`/`{family}` with the player's names (麩/麥), `{p1}`/`{p2}`
with one of the two, `{eg}` with 江賀さん, 瀬利奈 or セリなん and `{kishi}` with 岸 or 麻雄, by the player's choices. `fit.py`
measures each at its widest and rejects a tag it doesn't know. Names are six characters typed on the console keyboard;
its input types come from the script's HIRAGANA/KATAKANA/ALPHABET/NUMBER/KANJI (0x4374c), which the build turns into
Latin ones (D31). A save made with the Japanese game keeps its kana or kanji name, up to 96 px: such a row can be cut.

## What checks the built images
`tools/verify.py`: each image is the original with exactly the build's writes (`build.contents`), and the directory
selects them. `tools/leftover.py`: no Japanese in the program or the archive's scripts and tables but what is meant,
by use in the code (D13, D30) or by a row of `script/leftover_ok.tsv`. It also follows every reference of the program:
each must read the English of what it read in the original, so none shows a hidden Japanese name.

## Texts the game glues together
- Trial deck names: message 1091 in front of the deck's name (group `trial-deck`).
- The fight's prize row: message 968, money, "CVP", CVP, a message (`prize-line`).
- The fight's help bar: up to five key hints in 480 px (`help-key`, 90 px each).
- Install error: e:10c4d8, e:10c524, e:10c598 or e:10c5ec, then "®", then e:10c648. The first ends with "UMD" in
  Japanese, so the English must too, and e:10c648 must go on from there.

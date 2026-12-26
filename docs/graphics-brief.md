# Graphics brief - Weiss Schwarz Portable (PSP)

You redraw Japanese text drawn as graphics (menu sheets, banners, tutorial boards) in English for a fan patch.
Work only on the groups named in your dispatch, one at a time in the order given, each one finished before the next.
Do all the drawing yourself; do not dispatch subagents.

## Read first
1. `work/gfx/<group>.txt`: your textures (key, size, copies, Japanese). The transcriptions are rough: read each texture.
2. `gfx/battle_10280.tsv` (the pilot) and the head of `tools/gfx.py`: every label is one table row, no hand drawing.
   Styles are rows of `gfx/styles.tsv`.
3. `glossary.md`: names, places, phases, zones, traits and series exactly as written there. `script/` has the same menu
   words in text form: grep it, and use the wording you find.

A plugin cuts tool output over about 4 KB and refuses whole reads of long files: Read with offset and limit, or grep.

## How to work
- `python -X utf8 tools/gfx.py boxes KEY` lists the drawn things (x,y,w,h); `gfx.py grid KEY 3` writes
  `work/gfx/grid/KEY.png` with coordinates, for opaque textures. Look at every texture this way before you write its rows.
- Write `gfx/<group>.tsv` (6 tab-separated columns: key, rect, rot, style, text, clear; `#` starts a comment), then
  `python -X utf8 tools/gfx.py draw <group>` and Read `work/gfx/cmp/KEY.png` (Japanese left, English right).
- These are atlases: the game cuts pieces out at fixed places. Keep each label inside the area of the Japanese one,
  centred where that was centred (left-aligned lists stay left-aligned), and never draw over another piece.
  Many labels lie sideways (rot 90 or 270) or mirrored (m).
- Textures that repeat in several colours with the same layout: one row with the keys comma separated and an `auto`
  style, but compare every one of them.
- Labels on artwork or panels: clear with `copy:`, `rows`, `cols` or `like:`, so the ground stays intact; a flat colour
  only on a flat ground. Whole small text blocks may be cleared and set as one label with `|` line breaks.
- A picture of a card inside a tutorial board: leave the card, translate only the board's own labels.

## You may write only
- `gfx/<group>.tsv`, and new rows at the end of `gfx/styles.tsv` whose names start with your group's name (re-read the
  file right before you add them; other agents add theirs). Not `tools/gfx.py`, the build, `glossary.md`,
  `gfx/kept.tsv`, `script/` or other groups' files. No build, no emulator, no commit. If the tool can't do something you
  need, describe it in your report.

## Style
- Match the original's colours, outline and size class. Full words; the draw command narrows letters down to 0.62 and
  reports labels that need less: then use a smaller style or a second line before shorter words. Abbreviate only as the
  last resort and list it.
- Title Case for labels and buttons; sentences stay sentences.

## Check every texture
`draw` reports 0 problems, and in each `cmp` picture every letter is readable, nothing Japanese is left, the ground has no
smears, and nothing beside the label changed.

## Report (your final message, short)
Per group: textures done, textures not done and why, abbreviations, terms you chose that the glossary lacks
(`JP<TAB>EN`), tool changes you need.

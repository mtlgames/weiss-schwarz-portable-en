# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translation in progress (phases 1-5 done 2026-12-27). Glossary, `docs/synopsis.md` (plot, reveals, chapters
  with their script files), `docs/style-reference.md`, `docs/card-text.md` and the briefs are written; 249 batches are
  split in chapter order (`work/tl/bNNN.tsv`). `python -X utf8 tools/batches.py check` counts what is merged; batches with a
  passing `work/tl/bNNN.out.tsv` only need `merge`. Order: cards (b211-b226) before abilities (b227-b249), because an ability
  must quote card names as translated. After the text: reviews with codex, story pass, graphics redraws.
- **Done:** recon, debug tool, byte-identical repack, extraction, engine work and marker build. Notes start at
  `docs/re/README.md`; the engine part is `docs/re/text.md` (fonts, boxes, name slots, glued texts).
- **Insert side:** `tools/build.py` puts `script/` into the Lua constants, BIN tables and EBOOT of both editions
  (`insert.py`, `ebootw.py`), with a narrower Latin font (`gamefont.py`), line breaks at spaces, whole ability texts and
  a fixed name slot. Proven with every string replaced: both marker ISOs boot, 33/33 scenes load, and
  `tests/test_insert.py` follows every reference in both EBOOTs to its new string.
- **Boxes:** 63 text groups measured, budgets in `docs/boxes.tsv`, a shot of each in `docs/boxes/`. One of them,
  `rival-label`, was never seen drawn: its limit comes from the memory slot it is copied to.
- **Rules the check enforces (phase 6):**
  - The build breaks rows at spaces. `{br}` only where the text needs a break; choices in deck popups (rows starting
    with a full-width space) keep one row each.
  - Entries with box `keyword` or `unused` stay Japanese (the tool leaves them out). Box `key` is a piece of a card
    name that card effects search for: it must appear in the English of each such card's name. Every trait needs its own
    English word. `batches.py check` tests all three.
  - The install error: e:10c4d8, e:10c524, e:10c598 and e:10c5ec must end in "UMD"; the game adds "®" and e:10c648.
  - Dialogue holds two rows of 384 px, about 70 letters each.
- **Scale (for planning):** 767,000 Japanese characters (23,350 dialogue boxes, 1,085 ability texts, 1,183 card flavor
  lines, 1,135 card names), about 1,147 cards with text printed on three image sizes, and 518 UI textures.
- **Check:** `tools/check.py` runs the test files, the width gate and the batch lint side by side and skips tests marked
  `slow` (the phase 3 disc rebuild: run `tests/test_identity.py` itself for it).
- **Textures (`tools/gfx.py`, `gfx/*.tsv`, `docs/graphics-brief.md`) and cards (`tools/cards.py`)** are drawn into
  `work/gfx/en` and `work/gfx/cards`; phase 7 encodes them into every copy of the GIM (large cards are RGB565 without a
  palette). Pieces the game puts together at run time need a look in the game: `11259_3EE7C` ("Game Sta" / "rt!"), the
  separate "Phase" and "Step" of themes 10469, 11259, 7265 and 7749, the pop-ups of 11259.
- **For later phases:** the ability icons in the font ({i:ea40} 自, {i:ea41} 永, {i:ea42} 起) are Japanese letters: redraw them in
  `gamefont.py` as AUTO, CONT, ACT. Extend `gim.py` for 1,241 unsupported images (before phase 7). The card search window
  (titles, traits, colors) and the menus' titles are pictures. Phase 8: boot the data install with a changed archive;
  save and load with a 16-letter-and-longer deck name; the console keyboard's prompt.
- **Changed after phase 4 passed:** the extractor missed one battle choice (手札交換をしない: no zero byte before it) and
  now has it, with a test; card abilities became whole texts, so the count went from 29,994 to 29,783.
- **Headless font:** PPSSPP's substitute system font draws only the console's own dialogs (save list, message box,
  keyboard) and lacks some glyphs; don't read that as a build bug.
- **Boot route:** `tools/routes/boot.txt` (Start at frame 2400; cross does nothing on the title screen). Title menu:
  はじめから / つづきから / データインストール.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`), since the run is unattended.
- **Open bugs:** none.
- **Waiting on the user:** nothing.

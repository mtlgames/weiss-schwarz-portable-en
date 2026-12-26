# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check: not started (phases 1-6 done 2026-12-27). All 29,788 entries and 82 scene lines
  (`script/scene_lines.json`) are in English, and every surveyed picture and card is drawn in English. Phase 6's outside
  review failed twice; every Critical and Important point of both is fixed. The second one's: card effects now find the
  same cards as in the original (D30), and the ledger and the check notice a changed speaker, scene line or chapter. None
  of the 1,096 Critical and Important findings (`docs/findings.tsv`) is open. `python -X utf8 tools/check.py translated`
  proves it.
- **Next, in phase 7:**
  1. Put the drawn pictures in (below).
  2. Work through `docs/polish.md`: 1,600 Minor review notes, most with a ready wording. The reviews are older than some
     fixes, so read the current line first. A text change makes the card pictures (`cards.py draw`), the chapter files
     (`batches.py chapters`, then `qa_gate.py init`) and their verdicts stale: do all text first, then `review.py recheck`.
     It can also open a finding again: `findings.py check`, `settle`, then `review.py rulings`.
  3. Run the skill's `rectcover.py` on the redrawn pictures. The outside review counted 125 rows in 45 textures where old
     lettering may stick out (such as `gfx/battle_10280.tsv:26`); none has been looked at.
- **Review coverage:** 118 short strings (89 traits, 26 search keys, 3 names) were read only in the story pass and by the
  lint, not in a line-by-line batch review.
- **Done:** recon, debug tool, byte-identical repack, extraction, engine work and marker build. Notes start at
  `docs/re/README.md`; the engine part is `docs/re/text.md` (fonts, boxes, name slots, glued texts).
- **Insert side:** `tools/build.py` puts `script/` into the Lua constants, BIN tables and EBOOT of both editions
  (`insert.py`, `ebootw.py`), with a narrower Latin font (`gamefont.py`), line breaks at spaces, whole ability texts and
  a fixed name slot. Proven with every string replaced: both marker ISOs boot, 33/33 scenes load, and
  `tests/test_insert.py` follows every reference in both EBOOTs to its new string. It does not insert pictures yet. The
  English build of both editions passes the smoke boot; four menus and five scenes were looked at on Weiss, not more.
- **Pictures to insert:** `work/gfx/en/<key>.png`, made again by `gfx.py pngs`, `gfx.py draw <every group in gfx/>` and
  `cards.py draw` (40 s). Each goes to every copy of its GIM (`work/gim/index.tsv`); large cards are RGB565 without a
  palette, and `gim.py` can't encode 1,241 images of such formats yet. Keys `png_*` are the disc pictures and save icons
  (offsets in the two packs are in the key). The 15 climax movies need the English card in their last second (D22;
  method: `platform-psp.md`, Video).
- **Font icons:** {i:ea40} 自, {i:ea41} 永, {i:ea42} 起 are Japanese letters: redraw them in `gamefont.py` as AUTO, CONT, ACT.
- **Boxes:** 63 text groups measured, budgets in `docs/boxes.tsv`, a shot of each in `docs/boxes/`. One of them,
  `rival-label`, was never seen drawn: its limit comes from the memory slot it is copied to.
- **Rules the check enforces:**
  - The build breaks rows at spaces. `{br}` only where the text needs a break; choices in deck popups (rows starting
    with a full-width space) keep one row each.
  - Entries with box `keyword` or `unused` stay Japanese (the tool leaves them out). Box `key` is a piece of a card
    name that card effects search for: the English of a card's name has it exactly when the Japanese does. The build keeps
    the searches and a hidden copy of every card name Japanese, so a scan for leftover Japanese (`jp_left.py`) will find
    those names in the EBOOT and the pieces in `CARDEFFECT` scripts. Every trait needs its own English word.
    `batches.py check` tests all three; lines that break a rule on purpose are in `script/exceptions.tsv`.
  - The install error: e:10c4d8, e:10c524, e:10c598 and e:10c5ec must end in "UMD"; the game adds "®" and e:10c648.
  - Dialogue holds two rows of 384 px, about 70 letters each.
- **Check:** `tools/check.py` runs the test files, the width gate and the batch lint side by side and skips tests marked
  `slow` (the phase 3 disc rebuild: run `tests/test_identity.py` itself for it).
- **To look at in the game (phase 8):**
  - Pictures the game puts together at run time: `11259_3EE7C` ("Game Sta" / "rt!") and the pop-ups of 11259; the separate
    "Phase" and "Step" of themes 10469, 11259, 7265 and 7749; the letter cells of `7749_44DD8`; the banner cells of
    `507_27050` and `507_3759C`; the round names of `129_13801C` and `129_12B00`; the name order in `6051_423A4`; the title
    cells "Ark", "Cha", "mb", "er"; the Haruhi logo in two pieces.
  - The staff roll's layout; the climax animations (the text panel is taller than the Japanese one); the tutorial boards
    (captions on cream plates).
  - The data install with a changed archive; saving and loading with a deck name of 16 letters and more; the console
    keyboard's prompt.
  - Deck and item names in narrow letters (D20) are stored as half-width katakana codes. In the menus they look right; the
    console's own keyboard and save list may show katakana for a copied trial deck's name.
- **Text left for later:** ガビーン is "Shoooock!" in ev0226 and "Gaaah!" elsewhere. Four name plates that are wrong in the
  original are corrected (D29); in ev0328 the corrected "Serina" is blue, the hero's colour, instead of pink.
- **Headless font:** PPSSPP's substitute system font draws only the console's own dialogs (save list, message box,
  keyboard) and lacks some glyphs; don't read that as a build bug.
- **Boot route:** `tools/routes/boot.txt` (Start at frame 2400; cross does nothing on the title screen). Title menu:
  はじめから / つづきから / データインストール.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`), since the run is unattended.
- **Open bugs:** none.
- **Waiting on the user** (nothing blocks; the agent's default is in place):
  - Jokes about the students' bodies were softened (D18).
  - Many readings of staff names and of the teachers Hojo and Ogoi are guesses; 襟沢 is written Erizawa (D15).
  - Series logos in the menus are lettered in English (D16).

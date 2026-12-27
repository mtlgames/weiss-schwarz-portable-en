# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release done 2026-12-28 (all phases pass). `python -X utf8 tools/release.py --version 1.0 --force` builds
  `release/WeissSchwarzPortable_EN_v1.0.zip` (two xdelta patches and the README), verified by re-applying each to a clean
  dump. Nothing is published: that is the owner's step. Agent playtests ran on the release candidate; every report line
  is in `docs/bugs.md`, fixed or ruled.
- **Phase 8 is proved by** `python -X utf8 tools/check.py played`: both images boot, `qa_gate.py check` on the verdicts in
  `work/qa/verdicts`, and `tools/textcov.py`: every string of the game was drawn, or is listed with the reason why nothing
  can show it (`docs/text_unshown.tsv`). The tours, their order and the gate: `docs/re/debug.md`.
- **What phase 8 changed:** the clipped or broken letters found in the game (D32-D40: row breaks, name orders, letters cut
  into tiles, the owner of a deck, the starter deck's name), hearts and © that showed a star (`gamefont.SIGNS`), and the
  climax cards (names between the ornaments, no Japanese left around them, in the movies too; the copyright line stays, D41).
- **The release check** takes about 10 minutes and needs some 5 GB of free memory; the patch step retries when another
  process holds it. Never `gh release create`, never change the repo's visibility without the owner.
- **After any change:** rebuild, then the tours the change touches (`docs/re/debug.md`); a new ISO makes every sheet stale,
  and a sheet with the same pixels keeps its verdict. The `skin`, `calls` and `climax` sheets are animated: their pixels
  change from run to run, so they need a review again. After a text change also `batches.py chapters`, `qa_gate.py init`,
  `review.py recheck`; `review_changes.py <commit>` reads the edits.
- **Review coverage:** 118 short strings (89 traits, 26 search keys, 3 names) were read only in the story pass and by the
  lint, not in a line-by-line batch review.
- **How it is built:** notes start at `docs/re/README.md`; text and engine in `docs/re/text.md` (fonts, boxes, name slots,
  glued texts), pictures in `docs/re/graphics.md`. `tools/build.py` puts `script/` into the Lua constants, BIN tables and
  EBOOT of both editions (`insert.py`, `ebootw.py`), with a narrower Latin font (`gamefont.py`), `textures.py` the drawn
  pictures into every copy of their GIM, `movies.py` the English cards into the 15 climax movies (ffmpeg with libx264; D22).
- **Boxes:** 63 text groups measured, budgets in `docs/boxes.tsv`, a shot of each in `docs/boxes/`. Nothing draws
  `rival-label`: a script stores it and none reads it back.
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
  `slow` (the phase 3 disc rebuild: run `tests/test_identity.py` itself for it, with no emulator running: it needs the
  memory).
- **Text left for later:** ガビーン is "Shoooock!" in ev0226 and "Gaaah!" elsewhere. Four name plates that are wrong in the
  original are corrected (D29); in ev0328 the corrected "Serina" is blue, the hero's colour, instead of pink.
- **Headless font:** PPSSPP's substitute system font draws only the console's own dialogs (save list, message box,
  keyboard) and lacks some glyphs; don't read that as a build bug. A copied trial deck's name (narrow letters, D20) may
  show as katakana there.
- **Boot route:** `tools/routes/boot.txt` (Start at frame 2400; cross does nothing on the title screen).
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`), since the run is unattended; network fights and
  trades between two consoles (their menus are checked).
- **Open bugs:** none.
- **Waiting on the user** (nothing blocks; the agent's default is in place):
  - **Before publishing (D43):** each patch carries about 116 MB of its own. Changed card pictures and models are gzip
    entries, which xdelta can't copy from, so much of their original art travels inside the patch. The skill's audit
    limit (16 MB) was raised to 128 MB. Publish as is, or ask for a patcher that unpacks the player's dump first.
  - The gold copyright line under each card keeps its Japanese names (D41), though all other lettering is English.
  - Jokes about the students' bodies were softened (D18).
  - Many readings of staff names and of the teachers Hojo and Ogoi are guesses; 襟沢 is written Erizawa (D15).
  - Series logos in the menus are lettered in English (D16).

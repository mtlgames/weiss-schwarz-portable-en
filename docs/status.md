# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build next (phases 1-2 done 2026-12-27). The builds are still unmodified copies.
- **Done:** repo wired; both editions build and cold-boot to the title menu. Recon in `docs/re/` (start at
  `README.md`). No earlier fan patch found (web search). Debug tool (`docs/re/debug.md`): `tools/debug/warp.py`
  reaches any screen or event from a cold boot (33 scenes in `scenes.tsv`), `viewer.py` shows any string in the
  game's dialogue box, `regen.py` proves both. The archive's name hash is solved (`tools/brp.py names`).
- **Next (phase 3, identity build):** unpack and repack `__FINAL.BRP`/`_FINAL.BRH` (and INSTALL.BIN) with no edits,
  byte-identical, as a test; `tools/build.py` should go through that repack. Also boot a changed file to settle the
  BRH fourth word (`docs/re/archive.md`).
- **Seen in the viewer:** the system font draws Latin text readably at about 8 px a character in the dialogue box
  (one 63-character row was cut at the box edge): font and line widths are phase 5's decision.
- **Scale (for planning):** about 27,000 unique strings / 770,000 Japanese characters (Lua 634k, BIN 53k, EBOOT
  85k), about 1,147 cards with text printed on three image sizes, and 518 UI textures.
- **For later phases:** corrupt-and-boot test of the BRH fourth word (phase 3); extend `gim.py` for 1,241
  unsupported images (before phase 7); rewrite INSTALL.BIN with its block MAC table (`docs/re/archive.md`);
  font and line widths (phase 5).
- **Boot route:** `tools/routes/boot.txt` (Start at frame 2400; cross does nothing on the title screen). Title menu:
  はじめから / つづきから / データインストール.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`), since the run is unattended.
- **Open bugs:** none.
- **Waiting on the user:** nothing.

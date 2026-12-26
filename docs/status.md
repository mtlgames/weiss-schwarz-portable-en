# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract next (phases 1-3 done 2026-12-27). The builds are still byte-identical to the dumps.
- **Done:** repo wired; both editions build and cold-boot to the title menu. Recon in `docs/re/` (start at
  `README.md`). No earlier fan patch found (web search). Debug tool (`docs/re/debug.md`): `tools/debug/warp.py`
  reaches any screen or event from a cold boot (33 scenes in `scenes.tsv`), `viewer.py` shows any string in the
  game's dialogue box, `regen.py` proves both. The archive's name hash is solved (`tools/brp.py names`).
- **Identity build:** `tools/build.py` repacks the archive (`brp.pack`) and the signed install data (`pgd.rewrite`)
  from `build.changes()`, `{name hash: new plain content}`, empty for now. Changed and moved files load
  (`docs/re/archive.md`).
- **Next (phase 4, extract):** dump every text source (Lua string constants, `BIN\0` tables, EBOOT; see
  `docs/re/text.md`) to the repo's text format under `script/`, with an `encode(decode())` roundtrip and coverage
  test. The text then feeds `build.changes()` in phase 7.
- **Seen in the viewer:** the system font draws Latin text readably at about 8 px a character in the dialogue box
  (one 63-character row was cut at the box edge): font and line widths are phase 5's decision.
- **Scale (for planning):** about 27,000 unique strings / 770,000 Japanese characters (Lua 634k, BIN 53k, EBOOT
  85k), about 1,147 cards with text printed on three image sizes, and 518 UI textures.
- **For later phases:** extend `gim.py` for 1,241 unsupported images (before phase 7); font and line widths
  (phase 5); boot the data install with a changed archive (phase 8).
- **Headless font:** PPSSPP's substitute system font lacks some glyphs (ロ shows as a box in プロローグ on the
  untouched disc); don't read that as a build bug.
- **Boot route:** `tools/routes/boot.txt` (Start at frame 2400; cross does nothing on the title screen). Title menu:
  はじめから / つづきから / データインストール.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`), since the run is unattended.
- **Open bugs:** none.
- **Waiting on the user:** nothing.

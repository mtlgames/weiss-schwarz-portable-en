# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build next (phases 1-4 done 2026-12-27). The builds are still byte-identical
  to the dumps.
- **Done:** repo wired; both editions build and cold-boot to the title menu. Recon in `docs/re/` (start at
  `README.md`). No earlier fan patch found (web search). Debug tool (`docs/re/debug.md`): `tools/debug/warp.py`
  reaches any screen or event from a cold boot (33 scenes in `scenes.tsv`), `viewer.py` shows any string in the
  game's dialogue box, `regen.py` proves both. The archive's name hash is solved (`tools/brp.py names`).
- **Identity build:** `tools/build.py` repacks the archive (`brp.pack`) and the signed install data (`pgd.rewrite`)
  from `build.changes()`, `{name hash: new plain content}`, empty for now. Changed and moved files load
  (`docs/re/archive.md`).
- **Script:** `script/*.json`, 29,994 unique strings (`tools/extract.py`; format and tags in `docs/re/text.md`).
- **Next (phase 5, engine spike and marker build):** write the insert side (a `[id] marker` for every entry into Lua
  constants with `luac.dump`, BIN pools with `bin_format.build`, EBOOT strings repointed, data segment grown) behind
  `build.changes()` and an EBOOT replacement in both editions; boot it, decide font and widths, measure every box
  group and set the phase 5 check (`boxes.py` width gate). The marker build also proves that longer BIN strings and
  moved EBOOT strings load. `tools/batches.py` (skill `assets/batches.py`) still needs copying and its ADAPTER
  fitted: tags are `{...}` (`textcodec.TOKEN`), `{br}` and `{page}` are free layout codes, box `key` entries must be
  substrings of English card names.
- **Seen in the viewer:** the system font draws Latin text readably at about 8 px a character in the dialogue box
  (one 63-character row was cut at the box edge): font and line widths are phase 5's decision.
- **Scale (for planning):** 741,000 Japanese characters (23,350 dialogue boxes, 1,301 ability texts, 1,183 card
  flavor lines, 1,135 card names), about 1,147 cards with text printed on three image sizes, and 518 UI textures.
- **Check:** `tools/check.py` runs the test files side by side (under 30 s) and skips tests marked `slow` (the phase 3
  disc rebuild: run `tests/test_identity.py` itself for it).
- **For later phases:** extend `gim.py` for 1,241 unsupported images (before phase 7); font and line widths
  (phase 5); boot the data install with a changed archive (phase 8).
- **Headless font:** PPSSPP's substitute system font lacks some glyphs (ロ shows as a box in プロローグ on the
  untouched disc); don't read that as a build bug.
- **Boot route:** `tools/routes/boot.txt` (Start at frame 2400; cross does nothing on the title screen). Title menu:
  はじめから / つづきから / データインストール.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`), since the run is unattended.
- **Open bugs:** none.
- **Waiting on the user:** nothing.

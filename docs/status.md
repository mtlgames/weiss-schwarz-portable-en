# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool next (phase 1 recon done 2026-12-27). The builds are still unmodified copies.
- **Done:** repo wired; both editions build and cold-boot to the title menu. Recon recorded in `docs/re/`
  (start at `README.md`): archives, Lua chunks, BIN tables, EBOOT strings, INSTALL.BIN, graphics-text survey.
  Tools: `tools/brp.py unpack`, `luac.py`, `bin_format.py`, `pgd.py`, `gfx_sheets.py`; `tests/test_recon.py`.
  No earlier fan patch found (web search).
- **Next (phase 2, debug tool):**
  - Reach every mode from a cold boot: story routes, events, tutorial, free fight, deck edit, card list, shop,
    collection, options. Menus and story flow are Lua (`work/unpacked/*.luac`): a warp may be a patched boot script
    or EBOOT change (`CORESTART.LUA` is named in the EBOOT). A string viewer must show any string in the game's box.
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

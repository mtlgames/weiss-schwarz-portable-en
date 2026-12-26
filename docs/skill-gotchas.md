# Gotchas for the translate-retro-game skill

- platform-psp.md: PPSSPP's WebSocket breakpoints stop at the `jal` before its delay slot runs; hook the callee's
  entry to read arguments.
- platform-psp.md: a game running Lua 5.1 with the compiler in its EBOOT can be warped by writing Lua source over a
  script at `luaL_loadbuffer` (weiss-schwarz-portable `tools/debug/warp.py`); hook `luaG_runerror` too, or script
  errors are silent black screens.
- platform-psp.md: `psp.Run.wait_stop` never times out when the game spams bad-read log events; give each run a
  kill timer.
- platform-psp.md: in PSP relocations (0x700000A0) a LO16 need not follow its HI16; pair it with the last relocated
  `lui` of its base register.
- platform-psp.md: `pyeboot.decrypt(infile, outfile)` works on files only and prints a line to stdout.
- pipeline.md: a CJK compatibility ideograph typed into a source file can be saved as its normalised twin (U+F900
  became U+8C48, so a character class swallowed the private-use glyphs); write such ranges as `\uf900` escapes.
- emulator-qa.md: `scene_states.py` doesn't cover PSP; the project needs its own regen runner.
- platform-psp.md: a rewritten PGD (`INSTALL.BIN`) needs its per-block MAC table, table MAC and header MACs again;
  PPSSPP doesn't check the block table, so prove the writer by recomputing the original's table byte for byte
  (weiss-schwarz-portable `tools/pgd.py`).

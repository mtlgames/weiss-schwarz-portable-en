# Gotchas for the translate-retro-game skill

- platform-psp.md: PPSSPP's WebSocket breakpoints stop at the `jal` before its delay slot runs; hook the callee's
  entry to read arguments.
- platform-psp.md: a game running Lua 5.1 with the compiler in its EBOOT can be warped by writing Lua source over a
  script at `luaL_loadbuffer` (weiss-schwarz-portable `tools/debug/warp.py`); hook `luaG_runerror` too, or script
  errors are silent black screens.
- platform-psp.md: `psp.Run.wait_stop` never times out when the game spams bad-read log events; give each run a
  kill timer.
- emulator-qa.md: `scene_states.py` doesn't cover PSP; the project needs its own regen runner.
- platform-psp.md: a rewritten PGD (`INSTALL.BIN`) needs its per-block MAC table, table MAC and header MACs again;
  PPSSPP doesn't check the block table, so prove the writer by recomputing the original's table byte for byte
  (weiss-schwarz-portable `tools/pgd.py`).

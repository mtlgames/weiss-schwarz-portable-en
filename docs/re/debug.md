# Script loading, and the debug tool built on it

Addresses are Weiss module vaddrs (RAM = 0x08804000 + vaddr); `tools/elfx.py` searches and disassembles the plain
EBOOT. The EBOOT is one PT_LOAD plus .bss; some `lui` pairs point into .bss (vaddr 0x16b428 + value).

## Verified (hooked in PPSSPP; `tools/debug/regen.py` depends on each)
- `luaL_loadbuffer(L, buf, size, name)` is at `0x79768`; every script passes it, with its path as `name`.
  Writing other bytes into `buf` and setting `a2` replaces the script.
- The EBOOT carries Lua's source compiler, so plain Lua source runs where bytecode did.
- `luaG_runerror(L, fmt, ...)` is at `0x7fcd4`. Script errors show nothing on screen; the hook logs them.
- The game's Lua has no `pairs`.
- Game calls: `be.com("GAMECORE","RAMSET", scope, key, value)` with scope `DBRAMNAMEGAME` (saved) or
  `DBRAMNAMESTAGE`; `be.com("LUA2","DOSTAGE", path)` changes screen, `"DOFILE"` runs an event;
  `be.com("FILELIST","LOAD"/"APPEND", ...)`, poll `"ISBUSY"` with `be.com("LUA2","YIELD")`.
- New Game runs `LUA/COMPONENTS/RAMINIT.LUA` then `LUA/NEWGAME.LUA` (1,421 bytes), which starts event 535.
  The warp overwrites that chunk.
- Events: `LUA/EVENT/EVENTnnnn.LUA`; message tables are string constants of the chunk (`messagetext`,
  `messagename`), so the string viewer rewrites them in event 109. Event 335 is a silent stage sequence.
- MyRoom shows its menu only from a later date (`DATEID=20`); on the first day it goes straight to deck building.

## The tool
```
python -X utf8 tools/debug/warp.py SCENE|event:N|LUA/PATH.LUA [--vars G:DATEID=20,S:KEY=n] [--route-str ...]
python -X utf8 tools/debug/viewer.py --text "..." | --tsv id_text.tsv
python -X utf8 tools/debug/regen.py [SCENE ...]        # all scenes + viewer check (phase 2 check)
```
Scene list: `tools/debug/scenes.tsv`. Each run writes `scripts.log` (every script load and Lua error) beside its
shots; read it first when a scene is blank. A new scene that errors usually wants more RAM variables: list the
script's `RAMGET`s with `tools/luadis.py`.

Not covered by a direct warp (reach them by playing on from these): the shop's buy/sell lists (`shop`, then
inputs), tutorial lessons 2 onwards (`tutorial-list`, move down, confirm), network battles (need a second PSP).
`LUA/TUTORIALSHORT.LUA` entered directly never leaves the loading screen: it isn't a way in.

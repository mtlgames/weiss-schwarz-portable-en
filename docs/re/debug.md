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
- Text: `0xf4a8` draws one text box, `a1` = the box, `[a1+0x28]` = the cp932 string; it is passed once per `FONT SET`, on
  the drawing thread. `0x31bac` is `String::assign(this, text)`, passed before by every string a box gets: another
  pointer in `a1` there puts any text into any box of any screen (`filler.py`). Lua can't do that from outside: each
  `DOSTAGE` makes a new `be` table.
- `0x08400000`-`0x08800000` (the PSP's volatile memory) is free: the game never asks for it.
- Holding R in an event skips every wait (`isskip`); a choice still waits for its answer.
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

The phase 8 tours, all on the same warp:
- `playevents.py [--answer 0|1|2]`: plays all 944 events in the game, shoots every message window and choice;
  `--fill` shows the lines no answer leads to in the place of others.
- `tour.py [ROUTE ...] [--jp]`: plays the menu routes of `tour.tsv`, `boxshots.tsv` and `scenes.tsv`, on the original too;
  `--serve FOLDER` keeps an emulator up to try routes out. `skin-NN` is a fight on each battle skin, `fill-...` puts every
  string of a text group through one screen's own box. A scene written `SCENE|SCRIPT.LUA|CODE` runs a line of Lua in the
  place of a script on the way, to open a window that is hard to reach by playing. `--schwarz` plays the other edition,
  `--sheets` makes the sheets again from the shots of the last run.
- `calls.py [SKIN ...] [--jp]`: win, defeat, level up and refresh on each battle skin (`OPTIONSKINID` 1 and 3-13), started
  with `be.com("ASQ","SET","BATTLEGAMEPANEL","ASQ_OPENWIN")` in the place of the first Stand Phase. `calls.py climax`
  plays the climax animation or movie of all 154 climax pictures (`DEMOCLIMAX.LUA`; it plays while the stage value
  `PLAYINGCLIMAXSETTING` is 0) and keeps the last shots of each, where the card lies open.
- `linesheets.py`: the review sheets of the lines. `tools/textcov.py`: which strings none of these has drawn yet
  (`docs/text_unshown.tsv` lists the ones nothing can show, with the reason).

`tools/debug/chain.py [step]` runs all the tours below in this order, from `step` on. A fight route that shows nothing
of its groups has been shot before the player's turn: give it more frames (`~1500`).

After a change, in this order: build; `playevents.py --answer 0` and `--answer 1` (only the events that changed play
again); `tour.py`, `calls.py`, `calls.py climax` (`--jp` only for a new route); with those finished, since it reads the logs of
all, `playevents.py --fill`, then `linesheets.py`; then
`qa_gate.py init work/qa/manifest.tsv work/qa/screens --glob "*.png" --build build/wsp_boost_weiss_en.iso`, `todo`,
`vqa.py codex`, `check`. Sheets whose pixels passed before keep their verdict. The `skin-NN` sheets go to `vqa.py` in a
chunk of their own without `--jp`: with a twin beside them it halves them (`docs/skill-gotchas.md`). `check.py played`
is the whole gate: both images boot, verdicts, text coverage.

Centred boxes (`inkbox.py`): the choice windows and the message boxes stand centred. The answers of a request, the match
list and the buttons of the free deck list sit 2-4 px off, by the same amount as in the original: the game's own.

More tools on the same warp, each with its usage in its docstring:
- `warp.py "lua:CODE"` runs a line of Lua in place of the new game script.
- `explore.py ISO OUT "NAME=SCENE:KEYS"`: a shot after every key, to find a route.
- `boxshots.py [ROUTE ...]`: replays the routes of `boxshots.tsv` on the marker build and writes `docs/boxes/*.png`,
  one per text group; fails when a group of `docs/boxes.tsv` has no route.
- `regen.py --tour FOLDER --iso ISO`: shots every 150 frames of every scene, no states.
- `heapcheck.py ISO SCENE`: finds the code that overruns a buffer.
- `namecheck.py`: a fight on both the original and the English ISO; which names card effects search and which are drawn.
- `viewer.py --tsv tools/debug/rulers.tsv`: the font test lines.

A partner's request in a fight needs `G:SHINRAI01` (trust level); without it the original game stops with a Lua error
too.

Not covered by a direct warp (reach them by playing on from these): the shop's buy/sell lists (`shop`, then
inputs), tutorial lessons 2 onwards (`tutorial-list`, move down, confirm), network battles (need a second PSP).
`LUA/TUTORIALSHORT.LUA` entered directly never leaves the loading screen: it isn't a way in.

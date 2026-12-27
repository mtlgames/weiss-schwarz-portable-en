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
- platform-psp.md: the other way round too: several HI16 (one per branch, in delay slots) can share one LO16. Pairing
  only the last one half-moves a string's address and shows another string on the other paths; follow the branches
  (weiss-schwarz-portable `eboot.Elf.uses_of`).
- platform-psp.md: a string can follow a floating-point constant with no NUL between; list strings by their
  references, not by splitting at NULs (one battle choice was missed that way).
- platform-psp.md: to find what smashes the heap, walk the game allocator's block list each few frames, then put a
  write breakpoint on the block that breaks (weiss-schwarz-portable `tools/debug/heapcheck.py`).
- pipeline.md: English longer than the Japanese can overrun fixed copies of *drawn* text kept in RAM (name plates), not
  just string buffers: the marker build must use every row's full width to show it.
- emulator-qa.md: `sheet.py --div` takes whole numbers only.
- emulator-qa.md: `scene_states.py` doesn't cover PSP; the project needs its own regen runner.
- platform-psp.md: a rewritten PGD (`INSTALL.BIN`) needs its per-block MAC table, table MAC and header MACs again;
  PPSSPP doesn't check the block table, so prove the writer by recomputing the original's table byte for byte
  (weiss-schwarz-portable `tools/pgd.py`).
- translation.md: names with no furigana can be heard: extract the voice line, run whisper with a hiragana `initial_prompt` ("ぜんぶ ひらがなで かきます ..."); it settled 焔花 = Honoka, 龍峯 = Tatsumine, 河遠 = Kawato.
- translation.md: run `qa_gate.py init` on the story chapters right after the last text change and before the verdicts:
  init stamps changed chapters with the current time, so older verdicts stop counting.
- translation.md: `batches.py merge` skips a whole batch for one bad line and says so only in its output; compare the
  number of entries without English with zero before calling the text done (two batches were missed for a while here).
- graphics.md: the survey must list the disc pictures (ICON0, PIC0, PIC1, install icon) and save icons beside the game's
  textures; a check that reads only texture rows calls the graphics done without them.
- translation.md: a story chapter exported line by line hides branches: reviewers read mutually exclusive replies as one
  talk and "fixed" repeats. Export choices, conditions and rejoins from the scene script (weiss-schwarz-portable
  `tools/scenes.py`).
- translation.md: binding terms kept as prose bullets under the glossary's tables are never checked; `batches.py lint` reads
  table rows only. Moving 450 of them into a table found 60 lines that disagreed.
- translation.md: review fixes that don't fit get dropped silently. Keep a ledger of every Critical/Important finding with the
  hash of the line it was settled with (weiss-schwarz-portable `tools/findings.py`).
- graphics.md: a survey row "whole sheet: cards" hides odd pictures in the sheet. List every texture of that size that no known
  path owns, with a reason each (weiss-schwarz-portable `gfx/not_cards.tsv`): it found two pictures the survey had missed.
- translation.md: one entry per unique Japanese line makes short replies (ああ。, はい。, うん！) carry one scene's wording into
  forty others. Show shared lines in every scene of the chapter export and let single scenes override them
  (weiss-schwarz-portable `script/scene_lines.json`): the first story pass showed each line once and missed about 30.
- pipeline.md: a game that looks for pieces of names in names (card effects) can't be translated on both sides: different
  kanji share a reading and short names hide in English words. Keep the search Japanese on a hidden copy of the name
  (English, NUL, Japanese) and test every search's result set against the original (weiss-schwarz-portable `ebootw.NAME_CODE`).
- pipeline.md: an extractor that merges equal Japanese strings also merges their uses: 凛 was first seen in a dead table, so
  18 live searches were left out of the build. Key the entries by use as well.
- platform-psp.md: PPSSPP's on-screen keyboard offers ASCII signs even when the game's input type leaves
  `LATIN_SYMBOL` out; measure the signs too when budgeting a player's name.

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
- graphics.md: lettering of several kanji can be one picture that the 3D model cuts into a tile per kanji, drawn apart,
  overlapping, or with one "・" tile drawn three times. An English word across the tiles looks right in the texture and
  falls to pieces on the screen ("Vic tory", "Det eat"). Put one short word on each tile, and prove it in the game.
- emulator-qa.md: the pictures at the end of a fight or a tournament are quick to reach by replacing one script of the
  scene with a loop that starts their animations (weiss-schwarz-portable `tools/debug/calls.py`).
- emulator-qa.md: "every string on its own screen" without a route to each: break on the engine's string assignment and
  hand it the next string of the same box group (weiss-schwarz-portable `tools/debug/filler.py`). The box, the font and
  the wrapping are the game's, so it finds overflow that a viewer with a made-up box can't.
- pipeline.md: a table can be on the disc twice, once per screen that uses it. A fix by file and index (names in Western
  order) reached the result screen only; look for every file that holds the strings.
- emulator-qa.md: with little free memory two emulators and a Python test died in the same second, with no message but a
  closed socket. Don't run the whole-disc tests beside a tour.
- vqa.py: sheets of a pass that shows lines in other scenes' boxes get "wrong name plate" findings: say in the brief which
  sheets those are.
- vqa.py: a sheet of 900 px and more with a Japanese twin goes to `sheet.py --compare --zoom 1`, and sheet.py halves
  everything unless `--div 1` or a zoom above 1 is given: the reviewer gets a quarter of the pixels and answers
  "unreadable at sheet scale" (62 of 249 sheets). Not fixed in the skill; here the sheets are under 900 px wide (two
  screens on top of each other), so vqa.py zooms them. vqa.py should pass `--div 1`.
- emulator-qa.md: lettering in a table of labels has a quad per label as wide as the Japanese was. An English label that
  fills the free space of the texture is cut on the screen: take each label's own ink width as its limit.
- Python on Windows: a file another thread has just renamed can't be read or deleted for a moment (PermissionError), and
  a worker of a ThreadPoolExecutor that dies of it says nothing until the pool ends. Print the traceback in the worker.
- graphics.md (survey): the sheet review missed one picture of ten sisters, a digits texture with one small label lying on
  its side ("ターン" of one battle skin). After a survey, list the pictures no table names and look at those alone, large and
  small ones on separate sheets; and check that every member of a family (one per skin or theme) has its row.
- emulator-qa.md: let the staff roll run to its end in the tour. Its rows are laid out with spaces, so a width gate that only
  asks "does it fit in N rows" passes names broken in two and titles that start left of the screen.
- graphics.md (edit): lettering on a 3D model can be cut into one tile per kana, each animated by itself, with tiles shared
  between words. The sheet of the texture looks right and the game shows cut letters. Read the texture coordinates of the
  model's quads first (`tools/tiles_of.py`) and deal the letters out to them (`gfx.py`, text "Stand@128-160 160-192").
- pipeline.md (checks): a label that is cleared and gets no English looks like an empty bar and passes every scan for
  Japanese. List the cleared rects no English text touches and look at those (a "vs." was missing this way).
- platform-psp.md (engine): an engine that draws first and wipes a word that doesn't fit can wipe one column too few. Only
  narrow Latin letters show it ("room. |" at a row's end): look at the row ends of wrapped text at zoom 5.
- platform-psp.md (fonts): a game font can keep its own signs (hearts, ©) in the places of rare kanji. Check the glyphs given
  up for new letters against the codes the English text sends, tags included, not against the kanji of the Japanese text.
  About 80 texts showed a star instead, and no reviewer noticed: a star looks meant. Compare each tag's glyph once.
- references/graphics.md: pictures of one card can be scaled differently (still, animation texture, movie frame): check the redrawn name plate of every KIND of copy at 4x against the original; in the movies the card lay 2 px lower and the feet of the old letters stayed. The visual review agent did not see them at sheet scale, twice.
- references/emulator-qa.md: tours that read the logs of other tours (a "fill" run over what is still unseen) must not run beside them: a tour deletes its log when it starts.
- references/emulator-qa.md: a tour that keeps "new pictures" needs a mask for parts that pulse, and must count what it expected to see (climaxes asked for against seen): 11 of 12 looked complete.
- references/platform-psp.md: PPSSPPHeadless: a climax movie started right after an animation without a movie is skipped at times, on the original disc too.
- references/platform-psp.md: boot the game's data install on the built image. The archive index can carry a checksum
  that only install reads check (identical files had different values, so it looked like none: it covers the sector
  padding), and rewriting the PGD copy puts original data into the patch. Leave it and read changed files from the disc.
- references/pipeline.md §Release: on a shared Windows machine a 400 MB single `read()` fails with EINVAL and xdelta3 on a
  disc dies silently when memory is short: read in chunks, retry the patch step.
- assets/status.json: a release check without `--force` can't be re-run, since the release files then exist.

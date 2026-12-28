# Weiss Schwarz Portable: Boost Weiss / Boost Schwarz (PSP) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: `~/.claude/plugins/marketplaces/retro-translation/skills/translate-retro-game/SKILL.md`). `python tools/skill.py` prints its folder; `python tools/skill.py X.py ...` runs one of its scripts. Read SKILL.md before ROM, text or QA work.

## Commands (run from repo root)
- Build:    `python -X utf8 tools/build.py [weiss|schwarz]` -> build/wsp_boost_weiss_en.iso, build/wsp_boost_schwarz_en.iso (checks the dumps against `rom.sha1` first)
- Marker:   `python -X utf8 tools/build.py weiss --marker` -> build/marker_weiss.iso: every string is a tag (`work/marker.tsv`) filled to its box's full width; `tools/debug/boxshots.py` shoots every box on it
- Check:    `python -X utf8 tools/check.py`  (tests + lint; the pre-commit hook runs this); `check.py inserted` also builds both ISOs and verifies them byte for byte (`tools/verify.py`; the build needs ffmpeg with libx264)
- Pictures: `tools/gfx.py` (tables in `gfx/`), `tools/rects.py` (lettering left outside a label rect; `rects.py sheet OUT.png`), `tools/tiles_of.py` (tiles the 3D models cut lettering into), `tools/textures.py`, `tools/movies.py`
- Reviews:  `tools/review.py` (batches, story, recheck, rulings, minors; by the review agent), `tools/findings.py` (ledger `docs/findings.tsv`: no Critical/Important finding may stay open), `check.py translated` proves the whole text side
- Text fit: `python -X utf8 tools/fit.py` (width gate, budgets in `docs/boxes.tsv`; `fit.py show GROUP`), `tools/batches.py` (translation batches: split, check, merge, `fit "text" --id ID`)
- Extract:  `python -X utf8 tools/extract.py` (game text -> script/*.json, keeps the English; `docs/re/text.md`)
- Smoke:    `python -X utf8 tools/smoke.py [weiss|schwarz]` (emu.py --smoke on each built ISO, side by side)
- Emulator: `python -X utf8 tools/skill.py emu.py <iso> --out work/qa/<name> --route-str "2400 -;6 start;300 -" --sheet` (never pipe it: the exit code is the result)
- Debug:    `python -X utf8 tools/debug/warp.py <scene|event:N>`, `tools/debug/viewer.py --text ...`, `tools/debug/regen.py` (all scenes; `docs/re/debug.md`): use these, never ask the user for saves
- QA tours: `tools/debug/playevents.py` (every story line in the game), `tools/debug/tour.py` (menus, fights; routes in `tour.tsv`), `tools/debug/calls.py` (win, lose, level up of every skin), `tools/debug/linesheets.py`, `tools/textcov.py` (strings never drawn); order and gate in `docs/re/debug.md`
- Release:  `python -X utf8 tools/release.py` (phase 9; patch + verify; never publish without the user)
- Clean:    `python -X utf8 "$(python tools/skill.py)/scripts/clean.py"` (published projects: lists rebuildable/downloadable files; `--yes` deletes)
- Fresh clone: `git config core.hooksPath tools/hooks`

## Paths
- Original ISOs: `rom/Weiss Schwarz Portable - Boost {Weiss,Schwarz}.iso` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`; paths in `tools/editions.py`).
- Emulator: PPSSPP v2.0.2 in `tools/ppsspp/` for playing (https://github.com/hrydgard/ppsspp/releases/download/v2.0.2/PPSSPP-v2.0.2-Windows-x64.zip); QA runs use the shared PPSSPPHeadless fork qa-4 (`tools/skill.py fetch_emu.py ppsspp-headless`).
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- One script serves both editions: every data file on the discs is identical; only the EBOOT (one constant), PARAM.SFO, UMD_DATA.BIN, ICON0, PIC0 and PIC1 differ. Build and smoke both.
- Keep commands quick: run independent slow jobs side by side; a check script should finish in about a minute.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.

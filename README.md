# Weiss Schwarz Portable English translation

Unofficial English fan translation of **Weiss Schwarz Portable: Boost Weiss** and **Boost Schwarz** (PSP, 2011): the
source text and tools that build the patches.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Story, events, choices | Translated |
| Menus, system messages, tutorial | Translated |
| Cards: names, traits, abilities, flavor text | Translated |
| Title screen, banners, buttons, card pictures, climax animations | Translated |
| Staff roll | Translated |
| Name entry | Latin letters |
| Voices and songs | Japanese (not subtitled) |

Known issues: the gold copyright line under each card stays in Japanese; tested in PPSSPP only; see
[Issues](../../issues).

## Base dumps

| Game | ID | Size | SHA-1 |
|---|---|---|---|
| Boost Weiss | ULJS-00422 | 1,249,771,520 bytes | `caa406a1ba50bc0430071aec40c14f02c67f7932` |
| Boost Schwarz | ULJS-00420 | 1,249,771,520 bytes | `718c41e03b1b7188c135dd4a199ded9ddbcb8b0b` |

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `gfx/`, `fonts/` | Lettering tables for the redrawn pictures, and the fonts (`docs/fonts.md`). |
| `tools/` | Python build chain: extract, insert, lint, verify, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched image

Needs Python 3.12+ (with `pillow`, `numpy`, `opencv-python`, `pycryptodomex`, `pyeboot`, `capstone` and `pytest`), `ffmpeg` with libx264 on the
PATH (for the climax movies), your own dumps of both Japanese games, and a clone of
[translate-retro-game](https://github.com/mtlgames/translate-retro-game), whose scripts the build uses: set the
environment variable `TRANSLATE_SKILL` to its `skills/translate-retro-game` folder.

```sh
git clone https://github.com/mtlgames/weiss-schwarz-portable-en
cd weiss-schwarz-portable-en
# copy your dumps to:
#   "rom/Weiss Schwarz Portable - Boost Weiss.iso"
#   "rom/Weiss Schwarz Portable - Boost Schwarz.iso"   (the build refuses any other dump, see rom.sha1)
# once, before the first build: unpack the game's files and list its pictures
python -X utf8 tools/brp.py unpack
python -X utf8 tools/skill.py gim.py scan work/unpacked --out work/gim
python -X utf8 tools/build.py      # -> build/wsp_boost_weiss_en.iso, build/wsp_boost_schwarz_en.iso
python -X utf8 tools/check.py      # tests + text lint
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` belongs to the game's rights holders
(bushiroad, NBGI and the series' owners) and is included only so the translation can be checked against it. Weiss
Schwarz Portable is their property; this project is not affiliated with them. Do not share patched images.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.

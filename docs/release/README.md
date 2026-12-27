# Weiss Schwarz Portable English translation v{VERSION}

Unofficial English fan translation of **Weiss Schwarz Portable: Boost Weiss** (ULJS-00422) and **Boost Schwarz**
(ULJS-00420), PSP, 2011.

This zip holds patches only. You need your own dump of the Japanese game. No patched images are offered, please do not
share any.

## Which file is which

| Your game | Patch |
|---|---|
| Boost Weiss | `WeissSchwarzPortable_EN_v{VERSION}_Boost_Weiss.xdelta` |
| Boost Schwarz | `WeissSchwarzPortable_EN_v{VERSION}_Boost_Schwarz.xdelta` |

The patch only works on a clean, unmodified dump:

{BASE}

The patched image should read:

{PATCHED}

## Patching

Any xdelta3 tool works (for example Delta Patcher on Windows, or xdelta3 on the command line):

```sh
xdelta3 -d -B 1249771520 -s "your dump.iso" WeissSchwarzPortable_EN_v{VERSION}_Boost_Weiss.xdelta "patched.iso"
```

`-B 1249771520` (the dump's size) is needed: without it xdelta3 stops on this image. The result is about 1.5 GB.

## Playing

- **Data install:** if you ever installed the game's data (from the Japanese disc, or from an older patch), delete it
  first (PSP menu > Game > Saved Data Utility, or `PSP/SAVEDATA/ULJS00420DAT` on the memory stick), then install again
  from the title menu. Old install data is read instead of the disc.
- **Start from a cold boot,** not from a savestate made with another version: a savestate keeps the old text.
- Saves made with the Japanese game load. A Japanese player name keeps its kana or kanji and can be cut off in places.
- Name entry takes Latin letters, digits and signs.

Tested in PPSSPP only (not on a PSP or Vita).

## What is translated

| Part | Status |
|---|---|
| Story, events, choices | English |
| Menus, system messages, tutorial | English |
| Cards: names, traits, abilities, flavor text | English |
| Title screen, banners, buttons, card pictures, climax animations | English |
| Staff roll | English |
| Name entry | Latin letters |
| Voices and songs | Japanese (not subtitled) |

## Known issues

- The small gold copyright line under each card stays in Japanese (the legal notice of the rights holders).
- Series logos that are part of small merchandise art (sleeves, deck boxes) stay as they are.
- A few names without an official reading are best guesses.
- Network fights and trades between two consoles have not been tried; their menus have.

Report problems at https://github.com/mtlgames/weiss-schwarz-portable-en/issues

## Credits and legal

Translation and hacking: mtlgames, with extensive AI assistance (Claude by Anthropic, reviews by OpenAI Codex).
Fonts: Fira Sans Condensed, Fira Sans Extra Condensed, Grenze and M PLUS 1p, all under the SIL Open Font License 1.1.

Weiss Schwarz is (c) bushiroad; Weiss Schwarz Portable is (c) NBGI and the rights holders of the series in it. This
project is not affiliated with any of them.

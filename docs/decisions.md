# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D8 come from the owner's standing answers for unattended runs.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-27 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western name order (given name first) |
| D2 | 2026-12-27 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons |
| D3 | 2026-12-27 | Credits | stay Japanese, translate | English |
| D4 | 2026-12-27 | Abbreviations | engine work first (default), abbreviate | Skill default: engine work first, abbreviate only as a flagged last resort |
| D5 | 2026-12-27 | Graphics text left in Japanese | none (default), list | None: translate titles, menus, banners and cards. The original Japanese logo stays only if it has no official English version |
| D6 | 2026-12-27 | Specs and plans | need approval, pre-approved | Pre-approved; keep going through every checkpoint |
| D7 | 2026-12-27 | Existing saves | none, supplied | None supplied; build the debug tool |
| D8 | 2026-12-27 | Review agent | claude, codex, opencode, antigravity | codex, through `review_agent.py` |
| D9 | 2026-12-27 | Which edition to translate (agent default, not a user ruling) | one, both | Both, from one script: the discs' data files are identical, so the second edition costs only its icons, SFO title and EBOOT |
| D10 | 2026-12-27 | How to redraw about 1,147 cards (agent default, not a user ruling) | hand redraw each image, generate from translated strings | Generate card images from the translated card strings with one layout per card type: D5 asks for cards in English, and hand redraws of three sizes each are not workable |
| D11 | 2026-12-27 | Font for English text (agent default, not a user ruling) | the game's own Latin letters (8.4 px a letter), a condensed font | Fira Sans Condensed Medium at 13 px (5.4 px a letter): dialogue rows hold about 70 letters instead of 45, so D4's full names fit |
| D12 | 2026-12-27 | Card abilities (agent default, not a user ruling) | translate the joined pieces, translate whole texts | Whole texts: the game glues up to 11 pieces per ability in Japanese word order; a patch makes it draw one string per ability |
| D13 | 2026-12-27 | Ability keywords (応援, 絆 ...) in the program (agent default, not a user ruling) | translate, keep | Keep the 47 keyword strings Japanese: card searches compare them and, with D12, nothing draws them. The keywords inside the ability texts are translated |
| D14 | 2026-12-27 | Line breaks (agent default, not a user ruling) | translators break rows, the build does | The build breaks rows at spaces for the narrowest box; `{br}` only where the text needs a break |
| D15 | 2026-12-27 | Names without an official reading (agent default, not a user ruling) | Hepburn guess, listen to the voice | Heard in the voice lines: Honoka, Tatsumine Shrine, Shio Kawato, Iko Nishida. 襟沢 is Erizawa as in the publisher's profile |

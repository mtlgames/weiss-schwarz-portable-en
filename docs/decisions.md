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
| D16 | 2026-12-27 | Series logos in menus and the tutorial (agent default, not a user ruling) | keep the Japanese logos, letter them in English | Lettered in English in the logos' colours, since D5 leaves nothing Japanese in menus. Logos that are part of small merchandise art (sleeves, deck boxes, the title art on a card) stay |
| D17 | 2026-12-27 | How UI pictures are redrawn (agent default, not a user ruling) | image editor, lettering from tables | From tables (`gfx/*.tsv`, `tools/gfx.py`): every label can be changed and checked as text. Pictures left alone are listed with a reason in `gfx/kept.tsv` |
| D18 | 2026-12-27 | Jokes about the students' bodies (agent default, not a user ruling) | literal, harmless wording | Harmless wording: the characters are at school. Teasing and embarrassment stay |
| D19 | 2026-12-27 | Lines that break a rule on purpose (agent default, not a user ruling) | loosen the rule, list the lines | `script/exceptions.tsv` with a reason for each |
| D20 | 2026-12-27 | Series names that don't fit a one-row menu box (agent default, not a user ruling) | widen the boxes, short names, narrower letters | A second, narrow alphabet for lists and labels whose full text overflows (`docs/re/text.md`, Fonts): deck, item and format names have the full titles. What even that can't hold keeps a short form: "Haruhi Suzumiya Only", "Magical Index & Railgun Only", "Angel Beats! & Kud Trial Deck Custom", "Super Dimension President Nagato", where the Japanese is a short form too |
| D21 | 2026-12-27 | The smallest card pictures, 32x32 (agent default, not a user ruling) | redraw, keep | Kept: nothing on them is readable |
| D22 | 2026-12-27 | The 15 climax movies end on a Japanese card (agent default, not a user ruling) | keep, put the English card in | Put the English card in when the pictures are inserted (phase 7): the card pictures exist, only the last second of each movie has to be encoded again |
| D23 | 2026-12-27 | Two climax cards with one English name, 無限の剣製 and "Unlimited Blade Works" (agent default, not a user ruling) | same name, tell them apart | 無限の剣製 is "Infinite Creation of Swords": card effects ask for one of the two by name |
| D24 | 2026-12-27 | 仮 in front of the name of a trial deck that is only looked at (agent default, not a user ruling) | Temporary, Trial, Draft, Test | "Test": a full word that fits the 32 px in front of the name; the names end in "Trial" already ("Test Fate Trial"), and "Draft" suggests an unfinished deck |
| D25 | 2026-12-27 | Card names of a title and a name (agent default, not a user ruling) | title first, name first | Name first with a comma ("Haruhi, Trouble Girl"), as most cards had it: 23 cards with the title first were changed. Names in quotes stay as printed ("Yagami Family" Hayate) |
| D26 | 2026-12-27 | Hearts on the cards (agent default, not a user ruling) | leave out, print | Printed as on the Japanese cards: ♡ (ea4f), ♥ (ea5e, ea68) |
| D27 | 2026-12-27 | Critical and Important review findings (agent default, not a user ruling) | trust the reports, keep a ledger | Every one is a row of `docs/findings.tsv`: applied, or settled in other words with a reason that a reviewer confirmed. `check.py translated` fails on the rest |
| D28 | 2026-12-27 | Short replies that many scenes share, such as ああ and はい (agent default, not a user ruling) | one neutral English, other English in some scenes | Other English where a scene needs it: `script/scene_lines.json`. No single wording fits both the hero and Minami, or both "No" and "Yes" |
| D29 | 2026-12-27 | Lines whose name plate is wrong in the original (agent default, not a user ruling) | keep the error, correct it | Corrected through `name` in `script/scene_lines.json`: the wrong plate reads like a translation error |
| D30 | 2026-12-27 | How card effects find cards by name (agent default, not a user ruling) | search the English names, search hidden Japanese names | Hidden Japanese names (`docs/re/text.md`, How effects find cards): every effect picks the same cards as in the original. Where that surprises in English, the ability says so: "Ryo" also counts "Suzumiya" (涼宮), "Ai" counts "Kud, Cute Girlfriend" (可愛い) but not "Ai-kun" (アイ君) |
| D31 | 2026-12-27 | What the name entry accepts (agent default, not a user ruling) | keep kana and kanji, Latin only | Latin: the console keyboard asks for letters and digits wherever the game asked for kana or kanji (`ebootw.KEYBOARD_CODE`). Six kanji are 96 px, and dialogue can't be wrapped for that; the widest the Latin keyboard offers is six "@", 72 px, which `fit.py` budgets for every name |

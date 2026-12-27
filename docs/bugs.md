# Bugs

Playtester reports on the release candidate; every line is fixed or ruled. Player reports are GitHub issues.

## Agent playtest 2026-12-28: new game and prologue

- [x] step 0039 - wording - the hero quotes Suzuka as "milk cocoa" where she said "hot chocolate" (ev0012-169).
  Fixed: both say milk cocoa.
- [x] step 0038 - wording - "Is it really that good?" answered "How good?" (ev0016-45). Fixed: "What makes it so good?
  You'll find out when you take a bite."
- [x] step 0022 - wording - the Haruhi trial deck's series logo stands sideways, thin. Ruled: the Japanese logo stands
  so too (D16 letters the logos in their own layout).
- [x] step 0009 - wording - two typefaces on the copyright screen. Ruled: lines that had Japanese are lettered again,
  the lines in Latin letters keep the game's own glyphs.

## Agent playtest 2026-12-28: common, Suzuka and Suiko scenes (events 14, 401, 12, 409, 131)

- [x] ev14 step 0004 - wording - a surprised "え‥‥？" read as "Oh...?" (ev0011-102). Fixed: "Huh...?"

## Agent playtest 2026-12-28: shop and deck editor

- [x] deckedit step 0009 - text - the ability boxes of the search popup still showed 自 永 起. Fixed: A, C, S, as on
  the cards (`gfx/shop.tsv`).
- [x] deckedit step 0005 - text - "Yellow" and "Green" cut by the search popup's edge. Fixed: narrower letters.
- [x] deckedit step 0009 - text - the popup header "Ability" ran onto the border. Fixed: narrower letters.
- [x] deckedit, trait list - text - "Snaggletooth", "Japanese Clothes", "Shrine Maiden" cut at the popup's right edge.
  Fixed: narrower letters.
- [x] shop step 0013 - wording - the tab says "Playmats", the items "Play Mat". Fixed: "Play Mats".

## Agent playtest 2026-12-28: fight and tutorial

- [x] fight step 0024 - text - "Nanoha & Fate, Irreplaceable Friendship" cut off in the card panel. Fixed: names wider
  than the panel are drawn in the narrow alphabet (197 were too wide, 23 of the longest still are; the Japanese game
  cuts its longest too, and the card view shows the whole name).
- [x] fight step 0017 - text - the highlight in the fight settings is narrower than "Effects ON" and "Finisher Only".
  Ruled: a fixed size, shorter than the word on the Japanese disc too (`docs/visual-qa-brief.md`).

## Agent playtest 2026-12-28: heroine scenes

- [x] ev98 step 0002 - text - on the name plate "E" and "i" of "Ei" nearly touch. Ruled: the two are the font's own
  letters a pixel apart, the plate's shadow fills the gap, and the name reads; a font change for it would move every line.

# Translator brief - Weiss Schwarz Portable (PSP, 2011)

You translate part of the Japanese script of Weiss Schwarz Portable into English for a fan patch: a card battle game with
a high-school romance story. The hero, a transfer student the player names, meets eight heroines at an elite academy.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next.
Do all translation yourself: no subagents, no translation scripts or word-replacement passes.
Read files over ~4 KB in parts (Read with offset/limit); a whole read or a long shell output may come back cut.

## Read first
1. `docs/style-reference.md` - character voices and example pairs. Match these voices.
2. `docs/synopsis.md` - plot, who is who, the late reveals. Don't give a reveal away early.
3. `build/terms_<batch>.txt` - binding glossary rows for the batch (full table in `glossary.md`).

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>box<TAB>limit<TAB>Japanese`. `limit` is pixels x rows and the box's name; a letter is about 5.4 px, so
dialogue (384x2) holds about 70 letters a row, 130 in all. No speaker = the hero talking, or thinking in （）, or
narration. Lines are in scene order; a scene ends with its choice texts (short lines at the end of an id group evNNNN).
A repeated line appears only once in the whole script, so a scene can have small gaps.

## Output: `work/tl/<batch>.out.tsv`, written with the Write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII plus symbols that the Japanese line has (♪ ☆ ∞ ↑): straight
quotes, `...`, `--`, no curly quotes, no backslash, no tab inside a text.
Do NOT keep the Japanese `\n`: the build breaks rows at spaces by itself. Write `{br}` only where a break must fall (lists,
titles). Drop the full-width indents; use normal spaces. A blank that starts or ends the Japanese entry must stay.

## Validate
`python -X utf8 tools/batches.py check <batch>` from the repo root; fix every reported id until it prints OK.
Dry run: `python -X utf8 tools/batches.py fit "text" --id ID`. Never edit tools, the glossary or script/.

## Style
- Faithful: keep the information and the order of ideas, adapt idiom, add nothing, skip nothing. Natural spoken English,
  not a gloss. Rebuild wordplay so the joke lands in English; no translator notes.
- Keep the speaker audible (style reference). A line any speaker could have said is a mistake.
- Glossary names and terms exactly. Never shorten a name to fit; if a line can't fit, tighten the rest, else report `LONG: id`.
- Honorifics stay, hyphenated: さん -san, くん/君 -kun, ちゃん -chan, 先輩 -senpai, 先生 -sensei. Western name order.
- Codes in braces: copy each as it is, once per occurrence. {given} {family} are the hero's names; {p1} (Ei) and {p2}
  (Kishi) are nicknames; {eg} is what the hero calls Serina (already with its honorific: add none), {kishi} what he calls
  Kishi. The hero is male. `{hl}...{/hl}` marks a term: put it around the same term. `{page}` starts a new page: keep the
  number of pages.
- Thoughts keep their round brackets. ‥‥ -> `...`; ！？ -> `!?`; 『』 -> '...'; 「」 -> "...". Stretched sounds stay stretched.
- Sound effects and laughs as English ones: アッアッ "Eek, eek!", うふふ "Ufufu", にゃはは "Nyahaha", ヌハハハ "Nwahaha".
- Numbers: full-width digits become normal digits. 円 -> yen.

## By kind of text
- Choices (`choice`): short, no final period unless the Japanese has one.
- Results such as 学力が上がった: "Academics rose", すごく "rose a lot", 少し "rose a little", 下がった "dropped". One pattern everywhere.
- Unlock lines: `涼花 をカードファイトのパートナーに選択できるようになった。` -> "You can now choose Suzuka Yukino as your Card Fight partner."
- Card abilities: the templates in `docs/card-text.md`, word for word.
- Card names, flavor text, series terms: the official English card game, dub or subtitles where you know them. A card name
  quoted in 「」 inside an ability must equal the translated card's name exactly: look it up in script/eboot/cards.json.
- Item descriptions: a line of flavor, then the effect in brackets: 【学↑、体↑↑】 -> [Academics ↑, Stamina ↑↑]; 魅 Charm, 幸 Luck,
  他 Other, ？ stays ?.
- Menus: Title Case for labels, sentence case for messages. はい　X -> "Yes, X"; いいえ　X -> "No, X".

## Mistakes from earlier reviews
- The most frequent review findings: a calque of a Japanese idiom (転んでもタダでは起きない is "come out ahead even then",
  not a fall); a line made more specific than the Japanese, which spoils the next line's question; a term said once in
  full and then shortened (天啓 is "revelation from heaven" every time); an answer that no longer fits its question.
- Result lines (You spent N yen ...) end without a period, as in the Japanese.
- Full name with honorific ({family}{given}君) -> {given} {family}-kun.
- Sexual jokes about or by the students (minors): keep the scene and the embarrassment, make the joke harmless.

## Consistency
For a recurring name or term not in the glossary, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.

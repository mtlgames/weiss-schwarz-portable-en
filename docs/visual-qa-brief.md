# Visual-QA reviewer brief - Weiss Schwarz Portable: Boost Weiss / Boost Schwarz

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/screens_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 $SKILL/scripts/sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that. Keep every file you write in
  your chunk's own folder: parallel reviewers overwrote each other's helper scripts in a shared one.
- When something looks wrong, open the same id from `screens_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box, menu row and speech bubble: a few pixels of misalignment don't show
  at sheet scale. To measure one: `python -X utf8 $SKILL/scripts/inkbox.py SHOT.png x,y,w,h`.

## Judge
An `issue` is any of:
- Japanese still visible;
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a one-word last line (a sentence that runs on in the next window is `ok`: the
  original splits it at the same place, and the windows of one message can't be joined);
- an empty box where text belongs;
- layout a player reported after release, every one passed by sheet reviewers: a cursor or icon covering a letter;
  two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the
  previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge;
  Japanese pixels left beside English;
- a list whose entries open a detail view (mail, quest, item or card description, log page) with no opened entry
  on the sheet: the tour never showed that box, so nobody has checked it (`issue`: "detail view not toured");
- a black star ★ in a text whose original has another sign there (♡ ♥ ©): the game draws it for a missing glyph;
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok` (the controller adds the game's own below):
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet.
- narrow letters in lists, labels and descriptions whose full text is long: the build's second alphabet, on purpose;
- a dialogue message without a name plate, a name in pink (others) or blue (the player, here "Hiroto Sakuma");
- Japanese inside the character art, event illustrations and backgrounds (the name tag on a swimsuit, a shop sign, a
  poster, a note): `gfx/kept.tsv` rules that these stay as drawn;
- the blue bar on the chosen option in the fight settings: a fixed size, shorter than the word in the original too;
- the console's own dialogs (save list, "Save completed", the on-screen keyboard, message boxes): PPSSPP's substitute
  font and layout;
- series titles, card names and quotes that are English or French on the Japanese cards too ("RH", "ZERO");
- help texts at the right end of the screen (top of a fight, bottom of the shop) that stop at its last pixels: the
  original's do too;
- help text that shows faintly behind other things: between the rows of the opponents' deck list, behind a dialog (the
  original's does too). Text that is dimmed, fading or half covered in one tile isn't "unreadable": name only what can't
  be read anywhere on the sheet though nothing covers it;
- the names on the school map under the figures that stand there (they change places from run to run);
- menu sheets that begin with an empty or half-drawn screen: the shot was taken while the screen came up;
- card effects, item descriptions and reward messages with one word on their last line: the game wraps them itself, at
  several widths;
- big letters (S, D, H, C, L) and shapes behind the counters at the left of a fight: part of each skin's art;
- a phase's name or icon over the Level or Clock counters, or under the help bar: it flies in and out through them;
- letters of a phase, step or turn name that stand apart, turn or bounce: each skin moves them one by one;
- the chosen pack's icon over the first letter of its name in the shop, the room menu running on past the screen's edge,
  "Magical Girl Lyrical Nanoha / Series" on two rows, an empty player name in a scene called up by the debug tool;
- small print that is readable at the sheet's own size (card details, deck names under an opponent, map labels): zoom in
  before calling it unreadable. The binder's cards and the profiles are opened in `cardcollection`, `search`, `profiles`;
- `fill-tutorial`: white letters behind a red word. These texts really stand on a dark box, see `tutorial-pages`;
- `fill-coffin`: a rarity in the place of "Opened", wider than its box.

How the sheets are made:
- `lines/...`: only the message window of each line of a story scene, in play order. Judge the text, its line break and
  the name plate; the art behind is cut off on purpose. Neighbouring windows can come from different branches.
  In `lines/forced_...` the lines are shown in other scenes' windows: the name plate belongs to the line it replaced.
- `calls-NN`: the lettering of a fight's end, level up and refresh, started one after the other on an empty field, one
  sheet per battle skin; the pieces fly in and out.
- `climax-NN`: climax animations started one after the other on an empty field, the last three moments of each: the
  card's picture zooms, slides or fades, and its text panel stands in a corner. A panel cut by a zoom in one tile is
  fine if another tile shows it whole. Series logos and the gold copyright line under a card stay as printed, Japanese
  names included.
- `fill-...`: one screen's text boxes filled with one string after another by the debug tool. The strings beside each
  other don't belong together, prices and pictures don't match them, and the same screen shows again and again. Judge
  only whether each text sits whole and readable in its own box. In `fill-names` only the name plate counts: the player
  has no name there ("Now, -kun"). In `fill-battle-request` a white square stands for the partner's picture.
- Everything else: whole screens of a route through the menus, the original disc's route beside it. The original's text
  is longer or shorter, so the two can be a step apart; its fight can be dealt other cards.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.

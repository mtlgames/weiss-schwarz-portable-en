# Polish brief

Work off the Minor review notes of one chunk, `work/polish/<chunk>.tsv`:
`id<TAB>speaker<TAB>box<TAB>limit<TAB>Japanese<TAB>current English<TAB>note(s)`.

Read `docs/translator-brief.md` (style, codes, checks) and `docs/style-reference.md` first; `docs/synopsis.md` for who is
who. Read the chunk in parts of about 30 lines (Read with offset and limit), all of it.

For each line decide on the merits, against the Japanese:
- The reviews are older than some fixes: the current English may already answer the note. Then `KEEP`.
- Take the note's wording when it is right, or write a better one. A suggestion that drifts from the Japanese, breaks a
  glossary term or does not fit the box is not taken.
- `KEEP` (with a few words of reason) is a good answer when the note is wrong or only a matter of taste.
- A note that asks for the same wording on other ids ("apply the same to ev0371-53"): look them up with Grep in script/
  and add a line for each you change.
- Card names, traits and search keys (boxes card-name, card-trait, key) are quoted by abilities and searched by the game:
  change one only when the note shows a real error, and then add every ability and line that quotes it.
- Card abilities keep the templates of `docs/card-text.md`.

Write `work/polish/<chunk>.out.tsv` with the Write tool: `id<TAB>new English` or `id<TAB>KEEP<TAB>reason`, every id of
the chunk once. The text is the whole new English of the entry, with the codes of the Japanese. Then run
`python -X utf8 tools/polish.py check <chunk>` until it reports 0 problems. Never edit tools, script/ or the glossary.

Reply with only: chunk, lines changed and kept, and `UNSURE: id - note` lines.

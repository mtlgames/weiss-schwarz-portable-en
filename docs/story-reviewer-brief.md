# Story reviewer brief - Weiss Schwarz Portable

You read one chapter of a JP->English fan translation straight through, in story order, the way a player
meets it, judging what per-batch review (single lines, +-2 context) can't see.
Read-only: no edits, no git, no subagents. Return the report as your final message.

## Inputs (paths in your dispatch)
- Chapter file, taken from the game's scene scripts. Read ALL of it before judging, in passes (Read with offset/limit)
  if over ~4 KB, until you reach its last line, `## END - N entries`. Its marks:
  - `## evNNNN`: a new scene. Scenes are met one at a time, on different days; the first line of one does not answer the
    last line of the one before.
  - `>> id | speaker | JP` / `EN`: a line. `(hero)` is the player's character; a line in round brackets is his thought.
  - `== id | speaker | JP` / `EN`: a line of this scene that is shown elsewhere too (its text is shared). It is part of
    the talk here: read it, it must fit in this place as well.
  - `CHOICE, the player picks one of:` with `(answer n)` lines: the player picks ONE.
  - `ONLY IF answer n: ...`: what follows, up to the next `ONLY IF` or `REJOIN`, is played only after that answer. Two such
    parts never follow each other: judge each as if it came straight after the choice. They often repeat a line on purpose.
  - `ONLY IF` with another condition (a parameter, an earlier event): the same, the player sees one of the parts.
  - `REJOIN: everyone reads on here`: the parts end; the next line must fit after EVERY one of them.
  - `[n]` in front is how deep a choice lies inside another.
- `docs/synopsis.md` (plot, who is who, late reveals), `docs/style-reference.md` (voice per character),
  `glossary.md` (rulings at the top).

## Judge, across the whole chapter
- Continuity: each line follows from the one the player read before it (see the marks); setups, callbacks and references
  back are kept; who knows what stays coherent; nothing gives a later reveal away early.
- Choices: each answer's text and the reactions to it belong together; the lines after a rejoin fit every answer.
- Voice: each character sounds like the same person all chapter and matches their style-reference row: speech quirks,
  register, how they address others. Name the line where a voice drifts or goes neutral.
- Emotion: anger, fear, grief and comedy beats are as strong as the Japanese; a running gag keeps its punchline.
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.

## Report
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass)
Each: `- id - JP gist - problem - suggested EN`.
### Assessment
`ok` (no Critical/Important) | `issue` - one sentence why.

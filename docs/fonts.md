# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/FiraSansCondensed-Medium.ttf` | https://github.com/google/fonts/tree/main/ofl/firasanscondensed, 4.203 | OFL 1.1 (`fonts/FiraSansCondensed-OFL.txt`) | yes, as rendered glyphs | the ASCII letters of the game's five glyph fonts (`tools/gamefont.py`) | drawn at 13 px into 16-level bitmaps |

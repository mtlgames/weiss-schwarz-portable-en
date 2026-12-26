# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/FiraSansCondensed-Medium.ttf` | https://github.com/google/fonts/tree/main/ofl/firasanscondensed, 4.203 | OFL 1.1 (`fonts/FiraSansCondensed-OFL.txt`) | yes, as rendered glyphs | the ASCII letters of the game's five glyph fonts (`tools/gamefont.py`) | drawn at 13 px into 16-level bitmaps |
| `fonts/FiraSansCondensed-Bold.ttf`, `-ExtraBoldItalic.ttf` | https://github.com/google/fonts/tree/main/ofl/firasanscondensed, 4.203 | OFL 1.1 (`fonts/FiraSansCondensed-OFL.txt`) | yes, as rendered pictures | lettering in textures and card faces (`tools/gfx.py`, `tools/cards.py`) | none |
| `fonts/FiraSansExtraCondensed-Medium.ttf`, `-Bold.ttf` | https://github.com/google/fonts/tree/main/ofl/firasansextracondensed | OFL 1.1 (`fonts/FiraSansExtraCondensed-OFL.txt`) | yes, as rendered glyphs and pictures | narrow lettering in textures, ability texts on card faces; Medium also the narrow second alphabet of the five glyph fonts (`tools/gamefont.py`) | in the glyph fonts: 13 px at 78% width, 16-level bitmaps |
| `fonts/Grenze-wght.ttf`, `Grenze-Italic-wght.ttf` | https://github.com/google/fonts/tree/main/ofl/grenze (variable fonts) | OFL 1.1 (`fonts/Grenze-OFL.txt`) | yes, as rendered pictures | titles in textures, card names on card faces | weight picked per style |
| `fonts/MPLUS1p-Bold.ttf` | https://github.com/google/fonts/tree/main/ofl/mplus1p | OFL 1.1 (`fonts/MPLUS1p-OFL.txt`) | yes, as rendered pictures | the signs ☆★♪→◇≦≧♡♥ on card faces, missing from the other fonts | none |

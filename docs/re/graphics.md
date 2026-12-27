# Graphics text

Rows: `docs/re/graphics.tsv` (`sheet, category, keys, japanese`). Keys are those of `gim.py scan` (below), or `png_*` of
`tools/gfx.py pngs` (disc pictures, save icons); the
transcriptions come from a sheet review at reduced size, so re-read each texture before redrawing it.

## Rebuild the sheets
```
python tools/skill.py gim.py scan work/unpacked --out work/gim
python -X utf8 tools/gfx_sheets.py work/gim work/gfx_sheets
```
`work/unpacked/` = every FINAL entry, gzip unpacked, named `<name hash>.<kind>` (`docs/re/archive.md`). The keys'
file index depends on that naming, so phase 4 must reproduce it exactly or re-map the keys by md5.

## Facts - verified
- GIM (`MIG.00.1PSP`): 7,260 copies, 5,526 unique, in gzip members, packs and inside OMG models. A replacement goes
  to every copy (`work/gim/index.tsv`).
- `gim.py roundtrip`: 3,440 byte-identical, 845 pixel-identical, **1,241 unsupported** (RGB565 and other formats the
  skill's writer can't encode). Extend the encoder before phase 7.

## What holds Japanese
| Kind | Size | Notes |
|---|---|---|
| Cards | 1,147 cards, each in S, M, L (BIN names `XX_W00_000_{S,M,L}`) | name, flavor, ability text, traits printed on the image; climax side panels are sideways. Card names, flavor and abilities are also strings in the EBOOT, so the English ones are generated from the translated strings, one layout per card type. Climax animations (`CLIMAX/<series>/<code>/DEMOCLIMAX.GMO`) hold the card again at double size, or its lower part. Some files have `V1`, `SP`, `SR`, `R` or `S` after the code |
| UI textures | 518 keys | battle menu, zone labels, phase/step names repeated per theme (often mirrored copies), config and tutorial screenshots, data-install and filter labels, trial-deck lists, name plates, request banners, calendar banners |
| Background signs | 18 keys | some in faint artist notes, never visible |
| Disc art | ICON0, PIC0, PIC1, `INSDIR/ICON0.PNG` (both editions) | logo is Latin with small kana subtitle ブーストヴァイス / ブーストシュヴァルツ; install icon says インストールデータ |
| Save icons | 22 PNGs in two packs (`149c89eb`, `9d22277c`) | same logo |
| Climax movies | 15 PSMF in VOICE (480x272, 6-20 s) | most end on a card image with its Japanese text |

All of it is drawn in English or listed with a reason in `gfx/kept.tsv`:
UI, signs, disc pictures and save icons from the tables in `gfx/` (`tools/gfx.py`), the cards from their strings
(`tools/cards.py`: large and medium pictures and the climax animations; 32x32 stays, nothing on it is readable). The
build encodes them back into every copy (`tools/textures.py`) and letters the card at the end of each climax movie
(`tools/movies.py`, needs ffmpeg with libx264; D22). Six
tutorial pictures show tilted cards (`ASKEW` in `cards.py`: which card lies where); every other texture of a card's size
that belongs to no card is listed with a reason in `gfx/not_cards.tsv`, and `cards.py check` fails on one that is not.
The gold copyright line under a card stays as printed (D41). The names go between the two ornaments of the plate (columns
in `cards.py`, measured on all cards); small print over a name and quotes wider than their panel are cleared too.

Lettering of the fights lies on 3D models, cut into tiles that move by themselves, one per kana. `tools/tiles_of.py KEY`
prints the tiles of a texture for every model that uses it (a texture has copies, and a copy's model can show other parts
of it). A text "Stand@128-160 160-192 ..." in the tables deals its letters out to those tiles (`gfx.dealt`).

Possible placeholders (check in-game before redrawing): the kana grids `3644_1782F8`, `664_1B4BFC`, `671_15EAAC`,
the card back `5956_8800` with a 仮データ overprint.

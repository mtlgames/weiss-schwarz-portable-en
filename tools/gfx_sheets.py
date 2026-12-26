"""Contact sheets of the unique GIMs found by `gim.py scan`, grouped by size, for the graphics-text survey.

    python -X utf8 tools/gfx_sheets.py work/gim work/gfx_sheets
Each cell is labelled with the GIM's key in work/gim/index.tsv."""
import collections
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.append(str(Path(__file__).parent))
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import gim  # noqa: E402

SHEET = 1536


def image(path):
    d = path.read_bytes()
    w, h, rows = gim.to_rgba(d, gim.parse(d)[0])
    return Image.frombytes("RGBA", (w, h), b"".join(rows))


def main(folder, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    groups = collections.defaultdict(list)
    for p in sorted(Path(folder).glob("*.gim")):
        im = image(p)
        groups[im.size].append((p.stem, im))
    for (w, h), items in sorted(groups.items()):
        # small textures are shown 1:1 or larger, big ones shrunk to at most 256 on the long side
        k = min(256 / max(w, h), 2 if max(w, h) <= 64 else 1)
        cw, ch = max(int(w * k), 80), int(h * k) + 12
        cols, lines = SHEET // cw, max(1, SHEET // ch)
        for page in range(0, len(items), cols * lines):
            chunk = items[page:page + cols * lines]
            sheet = Image.new("RGB", (cols * cw, ((len(chunk) - 1) // cols + 1) * ch), (90, 60, 90))
            draw = ImageDraw.Draw(sheet)
            for i, (key, im) in enumerate(chunk):
                x, y = i % cols * cw, i // cols * ch
                small = im.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)
                sheet.paste(small, (x, y + 12), small)
                draw.text((x, y), key, fill=(255, 255, 0))
            sheet.save(out / f"{w}x{h}_{page // (cols * lines):03d}.png")


if __name__ == "__main__":
    main(*sys.argv[1:3])

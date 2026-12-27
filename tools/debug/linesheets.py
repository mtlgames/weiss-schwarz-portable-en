"""Review sheets of every line of the story, from the shots of playevents.py (phase 8).

    python -X utf8 tools/debug/linesheets.py [--sheets work/qa/screens]

SHEETS/lines/0_ev0014-ev0016.png: the message windows of these events in play order, each window once (a line that an
earlier pass or event showed with the same speaker is left out). The number in front is the pass: the answer
playevents.py gave, or "forced". SHEETS/choices/0_NN.png: the choices. A pass doesn't change the sheets of the passes
before it, and an event keeps its sheet from build to build, so what nobody changed keeps its verdict."""
import argparse
import hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

import warp  # noqa: F401  puts tools/ on sys.path
from editions import ROOT

EVENTS = ROOT / "work/qa/events"
KEPT = ROOT / "work/qa/windows"
PASSES = "0", "1", "2", "forced"
LINE = (0, 30, 480, 96)  # of the shot window: the name plate and both rows
CHOICE = (0, 120, 480, 272)  # of the whole screen
LINES, CHOICES = (3, 23), (3, 7)  # columns and rows of a sheet


def windows(folder):
    """-> [(key, "line" or "choice", image path)] of one played event."""
    out, texts = [], []
    for row in (folder / "draws.log").read_text(encoding="utf-8").splitlines():
        frame, _, text = row.partition("\t")
        if frame != "SHOT":
            texts.append(text)
            continue
        spoken = [i for i, t in enumerate(texts) if t[:1] in "鹽鸛" and t]
        if spoken:
            out.append((tuple(texts[max(0, spoken[-1] - 1):spoken[-1] + 1]), "line", folder / f"{int(text):03d}.png"))
        elif any(t and not t.startswith("@@EVENT") for t in texts):  # else the emptied window at an event's end
            out.append((tuple(texts), "choice", folder / f"full_{int(text):03d}.png"))
        texts = []
    return out


def same_ink(a, b):
    """Whether two shots show the same letters. The art behind moves; the letters alone are nearly black: shots of one
    line differ in up to 0.11 of these pixels (98 of 100), shots of two lines in 0.67 and more."""
    a, b = (np.asarray(image).max(axis=2) < 18 for image in (a, b))
    return (a ^ b).sum() <= 0.2 * max(1, min(a.sum(), b.sum()))


def window(key, name, box):
    """The part of a shot that goes on the sheet: the one an earlier sheet had while the letters are the same, so that a
    new tour doesn't change the sheets of lines nobody touched."""
    kept = KEPT / f"{hashlib.sha1(repr((key, box)).encode()).hexdigest()}.png"
    with Image.open(name) as image:
        new = image.convert("RGB").crop(box)
    if kept.exists():
        with Image.open(kept) as image:
            old = image.convert("RGB")
        if same_ink(old, new):
            return old
    kept.parent.mkdir(parents=True, exist_ok=True)
    new.save(kept)
    return new


def paste(images, box, grid, path):
    wide, high = box[2] - box[0] + 4, box[3] - box[1] + 4
    cols, rows = grid
    canvas = Image.new("RGB", (cols * wide, -(-len(images) // cols) * high), (64, 0, 64))
    for i, (key, name) in enumerate(images):
        canvas.paste(window(key, name, box), (i % cols * wide, i // cols * high))
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)


def line_sheets(lines, folder, tag):
    """[(images, box, grid, path)]: whole events together while they fit."""
    jobs, group, count, size = [], [], 0, LINES[0] * LINES[1]

    def flush():
        images = [i for n in group for i in lines[n]]
        for page, at in enumerate(range(0, len(images), size), 1):
            more = f"__{page}" if len(images) > size else ""
            jobs.append((images[at:at + size], LINE, LINES, folder / f"{tag}_{group[0]}-{group[-1]}{more}.png"))

    for name in lines:
        if group and count + len(lines[name]) > size:
            flush()
            group, count = [], 0
        group.append(name)
        count += len(lines[name])
    flush()
    return jobs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheets", type=Path, default=ROOT / "work/qa/screens")
    a = ap.parse_args()
    seen, jobs, counts = set(), [], [0, 0]
    for tag in PASSES:
        lines, choices = {}, []
        for folder in sorted((EVENTS / tag).glob("ev*")):
            if not (folder / "draws.log").exists():
                continue
            for key, kind, image in windows(folder):
                if key in seen or not image.exists():
                    continue
                seen.add(key)
                if kind == "line":
                    lines.setdefault(folder.name, []).append((key, image))
                else:
                    choices.append((key, image))
        if lines:
            jobs += line_sheets(lines, a.sheets / "lines", tag)
        size = CHOICES[0] * CHOICES[1]
        jobs += [(choices[at:at + size], CHOICE, CHOICES, a.sheets / "choices" / f"{tag}_{page:02d}.png")
                 for page, at in enumerate(range(0, len(choices), size), 1)]
        counts[0] += sum(map(len, lines.values()))
        counts[1] += len(choices)
    with ProcessPoolExecutor(6) as ex:
        list(ex.map(paste, *zip(*jobs)))
    new = {job[3] for job in jobs}
    for old in [*(a.sheets / "lines").glob("*.png"), *(a.sheets / "choices").glob("*.png")]:
        if old not in new:
            old.unlink()
    print(f"{counts[0]} lines, {counts[1]} choices on {len(jobs)} sheets")


if __name__ == "__main__":
    main()

"""tools/scenes.py: the play order of the event scripts, which the story chapters show."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import scenes  # noqa: E402
import textcodec  # noqa: E402
from editions import EDITIONS  # noqa: E402

pytestmark = pytest.mark.skipif(not EDITIONS["weiss"]["rom"].is_file(), reason="needs the Weiss dump")


@pytest.fixture(scope="module")
def played():
    return {name: [row for chunk in chunks for row in scenes.rows(scenes.flow(chunk))]
            for name, chunks in scenes.events().items()}


def test_every_string_of_every_event_is_reached(played):
    """A branch the reader lost would be missing from the story pass."""
    lost = []
    for path in (ROOT / "script/events").glob("ev*.json"):
        texts = set()
        for _, kind, *rest in played[path.stem]:
            texts |= {rest[1]} if kind == "line" else set(rest[0]) if kind == "choice" else set()
        texts = {textcodec.decode(t) for t in texts}
        lost += [e["id"] for e in json.loads(path.read_text(encoding="utf-8")) if e["jp"] not in texts]
    assert lost == []


def test_the_answers_to_a_choice_are_branches_that_rejoin(played):
    """ev0339: the reviewers once read its two replies about the pupil as one talk."""
    kinds = [(kind, rest[0] if rest else None) for _, kind, *rest in played["ev0339"] if kind != "line"]
    first = next(n for n, (kind, _) in enumerate(kinds) if kind == "choice")
    labels = [label.decode("cp932") for label in kinds[first][1]]
    answers = [text for kind, text in kinds[first:] if kind == "case"][:len(labels)]
    assert answers == [f"answer {n}: {label}" for n, label in enumerate(labels, 1)]
    assert "join" in [kind for kind, _ in kinds[first:]]

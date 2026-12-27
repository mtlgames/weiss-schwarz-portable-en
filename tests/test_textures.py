"""The picture cache can't drop a picture: what must exist comes from the tables, not from the files that are there."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import textures  # noqa: E402
from editions import EDITIONS  # noqa: E402


@pytest.fixture
def cache(tmp_path, monkeypatch):
    """A drawn cache of two pictures with a valid stamp."""
    monkeypatch.setattr(textures, "inventory", lambda: frozenset({"11259_3EE7C", "png_install"}))
    for key in textures.inventory():
        (tmp_path / f"{key}.png").write_bytes(key.encode())
    files = {key: textures.digest(tmp_path / f"{key}.png") for key in textures.inventory()}
    (tmp_path / ".stamp").write_text(json.dumps({"sources": "now", "files": files}))
    return tmp_path


def test_a_complete_cache_is_used(cache):
    assert textures.stale(cache / ".stamp", "now") is None


def test_a_missing_picture_makes_a_valid_stamp_stale(cache):
    (cache / "11259_3EE7C.png").unlink()
    assert "11259_3EE7C" in textures.stale(cache / ".stamp", "now")


def test_a_changed_picture_makes_a_valid_stamp_stale(cache):
    (cache / "png_install.png").write_bytes(b"other")
    assert "png_install" in textures.stale(cache / ".stamp", "now")


def test_a_stamp_without_every_picture_is_stale(cache, monkeypatch):
    monkeypatch.setattr(textures, "inventory", lambda: frozenset({"11259_3EE7C", "png_install", "new"}))
    assert textures.stale(cache / ".stamp", "now")


def test_a_missing_picture_is_still_in_the_list_of_copies(monkeypatch):
    """copies() and keys() name it whether or not its PNG exists, so the build and the verifier both ask for it."""
    monkeypatch.setattr(textures, "EN", ROOT / "work/no such directory")
    if not textures.INDEX.is_file() or not all(e["rom"].is_file() for e in EDITIONS.values()):
        pytest.skip("needs the dumps and the unpacked textures")
    textures.copies.cache_clear()
    assert "11259_3EE7C" in textures.keys()
    assert "11259_3EE7C" in {c[0] for c in textures.copies()}

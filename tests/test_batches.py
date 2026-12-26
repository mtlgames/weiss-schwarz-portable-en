"""tools/batches.py with this game's text: what the translators' output is checked for."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batches
from editions import EDITIONS

pytestmark = pytest.mark.skipif(not EDITIONS["weiss"]["rom"].is_file(), reason="needs the Weiss dump")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A tiny script beside an empty work folder."""
    entries = [
        {"id": "e:1", "jp": "桜", "en": "", "box": "key"},
        {"id": "e:2", "jp": "間桐 桜", "en": "", "box": "card-name"},
        {"id": "e:3", "jp": "桜並木のシャロ", "en": "", "box": "card-name"},
        {"id": "ev-1", "jp": "{given}、おはよう。", "en": "", "box": "message", "speaker": "涼花"},
        {"id": "e:4", "jp": "応援", "en": "", "box": "keyword"},
    ]
    (tmp_path / "script").mkdir()
    (tmp_path / "script/s.json").write_text(json.dumps(entries), encoding="utf-8")
    for name, value in {"ROOT": tmp_path, "TL": tmp_path / "work/tl", "SCRIPT": tmp_path / "script",
                        "GLOSSARY": tmp_path / "glossary.md"}.items():
        monkeypatch.setattr(batches, name, value)
    caches = batches.name_keys, batches.traits, batches.card_names, batches.exceptions  # a test may replace the names
    for cached in caches:
        cached.cache_clear()
    yield tmp_path
    for cached in caches:
        cached.cache_clear()


def problems(eid, en):
    return batches.problems(batches.index()[eid], en, [])


def test_split_check_merge(repo):
    batches.main(["split"])
    rows = batches.read_tsv(batches.TL / "b001.tsv")
    assert [r[0] for r in rows] == ["e:1", "e:2", "e:3", "ev-1"]  # a keyword stays Japanese
    assert rows[3][3] == "384x2 dialogue"
    out = batches.TL / "b001.out.tsv"
    out.write_text("e:1\tSakura\ne:2\tSakura Matou\ne:3\tSharo Among Cherry Trees\nev-1\tMorning.\n", encoding="utf-8")
    assert batches.main(["merge", "b001"]) == 1  # {given} is lost
    out.write_text("e:1\tSakura\ne:2\tSakura Matou\ne:3\tSharo Among Cherry Trees\nev-1\tMorning, {given}.\n", encoding="utf-8")
    assert batches.main(["merge", "b001"]) == 0
    assert batches.index()["ev-1"]["en"] == "Morning, {given}."
    assert batches.main(["lint"]) == 0


def test_card_names_keep_the_names_effects_search_for(repo):
    batches.merge({"e:1": "Sakura"}, False)
    assert problems("e:2", "Matou Sakura") == []
    assert problems("e:2", "Miss Matou") == ["card effects look for 'Sakura' in this name"]
    assert problems("e:3", "Sharo Among Cherry Trees") == ["card effects look for 'Sakura' in this name"]
    (repo / "script/exceptions.tsv").write_text("e:3\tcard effects look for 'Sakura'\tcherry trees\n", encoding="utf-8")
    batches.exceptions.cache_clear()
    assert problems("e:3", "Sharo Among Cherry Trees") == []


def test_card_names_read_as_a_searched_name_only_when_they_are_found(repo, monkeypatch):
    monkeypatch.setattr(batches, "name_keys", lambda: {"椎菜": "Shiina", "舞": "Mai"})
    monkeypatch.setattr(batches, "card_names", lambda: {"椎名": "Shiina", "佐倉 舞": "Mai Sakura"})
    card = lambda jp, en: batches.game_problems({"jp": jp, "box": "card-name"}, en)
    assert card("メイド 椎名", "Shiina, Maid") == ["reads as 'Shiina', but card effects that look for 椎菜 do not find it"]
    assert card("メイド", "Maid") == []  # Mai is no word of its own there
    assert card("水原 舞", "Mai Sakura") == ["the card 佐倉 舞 has the same English"]


def test_traits_stay_apart(repo, monkeypatch):
    """The card search compares whole traits, so two with one English word would find each other's cards."""
    monkeypatch.setattr(batches, "traits", lambda: {"魔法": "Magic"})
    assert batches.game_problems({"jp": "魔術", "box": "card-trait"}, "Magic") == ["the trait 魔法 has the same English"]
    assert batches.game_problems({"jp": "魔法", "box": "card-trait"}, "Magic") == []


def test_abilities_quote_cards_as_translated(repo, monkeypatch):
    batches.merge({"e:1": "Sakura", "e:2": "Sakura Matou"}, False)
    monkeypatch.setattr(batches, "traits", lambda: {"魔法": "Magic"})
    ability = {"jp": "あなたの「間桐 桜」と《魔法》のキャラすべてに、パワーを＋500。", "box": "ability"}
    assert batches.game_problems(ability, 'All your "Sakura Matou" and <<Magic>> characters get +500 power.') == []
    assert batches.game_problems(ability, 'All your "Matou Sakura" and Magic characters get +500 power.') == [
        '間桐 桜 is "Sakura Matou"', "魔法 is <<Magic>>"]


def test_honorifics_after_the_hero_stay(repo):
    line = {"jp": "ねえ、{given}くん。", "box": "message"}
    assert batches.game_problems(line, "Hey, {given}-kun.") == []
    assert batches.game_problems(line, "Hey, {given}.") == ["{given}くん needs {given}-kun"]
    lord = {"jp": "かたじけない、{given}殿！", "box": "message"}
    assert batches.game_problems(lord, "My thanks, {given}!") == ["{given}殿 needs {given}-dono"]
    full = {"jp": "{family}{given}君のことが", "box": "message"}
    assert batches.game_problems(full, "You, {given} {family}-kun, are the one.") == []
    envelope = {"jp": "{family}　{given}　殿", "box": "message"}
    assert batches.game_problems(envelope, "To {given} {family}-dono:") == []
    assert batches.game_problems(envelope, "To {given} {family}:") == ["{given}殿 needs {given}-dono"]


def test_batches_follow_the_chapters(repo):
    """A batch holds one chapter's scenes in the synopsis' order; files in no chapter come after."""
    for name in ("a", "b"):
        (repo / f"script/{name}.json").write_text(json.dumps([{"id": name, "jp": "はい", "en": "", "box": "message"}]),
                                                  encoding="utf-8")
    (repo / "docs").mkdir()
    (repo / "docs/synopsis.md").write_text("## One\nscripts: b.json\n\n## Two\nscripts: a.json\n", encoding="utf-8")
    batches.main(["split"])
    assert [[r[0] for r in batches.read_tsv(p)][:1] for p in batches.existing()] == [["b"], ["a"], ["e:1"]]


def test_an_exception_lifts_one_problem_of_one_line(repo):
    batches.merge({"e:1": "Sakura"}, False)
    (repo / "script/exceptions.tsv").write_text("e:2\tcard effects look for\ta reason\n", encoding="utf-8")
    assert problems("e:2", "Miss Matou") == []
    assert "unencodable" in problems("e:2", "Matou\u00e9")[0]
    batches.exceptions.cache_clear()
    (repo / "script/exceptions.tsv").write_text("e:3\tcard effects look for\ta reason\n", encoding="utf-8")
    assert problems("e:2", "Miss Matou") != []


def test_dialogue_fits_two_rows(repo):
    assert problems("ev-1", "Good morning, {given}. " + "I walked here with everyone today. " * 2) == []
    assert re.match("dialogue: page 1 takes 3 rows", problems("ev-1", "{given}! " + "I walked here with everyone. " * 5)[0])
    assert problems("ev-1", "{given}, caf\u00e9") == ["unencodable characters ['\u00e9']"]
    assert "a backslash" in problems("ev-1", "{given} \\ me")[0]

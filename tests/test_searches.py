"""Card faces and ability texts against what the game does: the traits it compares and the names its search finds."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batches  # noqa: E402
import cards  # noqa: E402

pytestmark = pytest.mark.skipif(not (ROOT / "work/eboot").is_dir(), reason="needs the unpacked disc")

SEARCH = re.compile(r"カード名に((?:「[^」]+」か?)+)を含む")
QUOTED = r'"[^"{}]+"'
SOME = rf"{QUOTED}(?:(?:, or |, | or | and ){QUOTED})*"
# 'the word "Ai" in the card name (also "A" and "B", but not "C")', '"Ryo" or "Suzumiya" ... card name, and "D",'
STATED = re.compile(rf"({SOME}) in the card name(?: \((?:also ({SOME})(?:, but not ({QUOTED}))?|(.+?) only)\)"
                    rf"|, and ({SOME}),)?")
SERIES = {"Kud Wafter": "KW/"}


def test_card_faces_print_each_trait_as_the_game_has_it():
    traits = batches.traits()
    wrong = [f"{code} {jp}: {en}" for code, card in cards.deck().items()
             for jp, en in zip(card["jp_traits"], card["traits"]) if en != traits.get(jp, jp)]
    assert not wrong
    assert "Love" in cards.deck()["MF/S13-027"]["traits"]


def quoted(text):
    return [q.strip('"') for q in re.findall(QUOTED, text or "")]


def test_abilities_name_exactly_the_characters_their_search_finds():
    """The game compares cp932 bytes one by one (EBOOT 0x1c7d8), so 舞 is also found across ＆大."""
    characters = {code: (card["jp_name"], card["name"]) for code, card in cards.deck().items() if card["type"] == "CH"}
    wrong, searches = [], 0
    for _, _, entries in batches.docs():
        for e in entries:
            found = SEARCH.search(e["jp"]) if e.get("box") == "ability" else None
            if not found:
                continue
            searches += 1
            keys = [k.encode("cp932") for k in re.findall("「([^」]+)」", found[1])]
            game = {code for code, (jp, _) in characters.items() if any(k in jp.encode("cp932") for k in keys)}
            said = STATED.search(e["en"])
            if not said:
                wrong.append(f"{e['id']}: the searched name is not stated as '\"..\" in the card name'")
                continue
            words, also, but, only, more = said.groups()
            named = set(quoted(also) + quoted(more))
            # A card with the word of its own reads as meant (the rule of batches.name_problems); one with it inside
            # another word does too ("Gil": Gilgamesh), except after "the word" ("Mai", not "Maika")
            word, part = set(), set()
            for code, (_, en) in characters.items():
                if en in quoted(but) or not code.startswith(SERIES.get(only, "")):
                    continue
                if en in named or any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", en) for w in quoted(words)):
                    word.add(code)
                elif "the word " + words not in e["en"] and any(w in en for w in quoted(words)):
                    part.add(code)
            wrong += [f"{e['id']}: finds {characters[c][1]!r} ({c}), not stated" for c in sorted(game - word - part)]
            wrong += [f"{e['id']}: states {characters[c][1]!r} ({c}), not found" for c in sorted(word - game)]
    assert searches > 50
    assert not wrong, "\n".join(wrong)

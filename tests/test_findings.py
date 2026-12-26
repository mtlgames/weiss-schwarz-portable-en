"""tools/findings.py: no Critical or Important finding gets lost."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import findings  # noqa: E402

REPORT = """### Issues
#### Critical
None.
### Important
- ev1-1 - the joke is dead - New line
- ev1-2, ev1-3 - the voice drifts
  over two rows
#### Minor
- ev1-4 - a comma
### Assessment
`issue` - see above
```fixes
ev1-1\tNew line
```
"""


@pytest.fixture
def desk(tmp_path, monkeypatch):
    script = {f"ev1-{n}": {"jp": "あ", "en": f"Line {n}"} for n in range(1, 5)}
    (tmp_path / "b001.md").write_text(REPORT, encoding="utf-8")
    (tmp_path / "fix_b001.tsv").write_text("ev1-1\tNew line\n", encoding="utf-8")
    monkeypatch.setattr(findings, "LEDGER", tmp_path / "findings.tsv")
    monkeypatch.setattr(findings, "REPORTS", (tmp_path,))
    monkeypatch.setattr(findings.batches, "index", lambda: script)
    return tmp_path, script


def test_reports_are_read_at_both_heading_levels():
    assert [ids for _, ids, _ in findings.items(REPORT, "critical", "important")] == [["ev1-1"], ["ev1-2", "ev1-3"]]
    assert [ids for _, ids, _ in findings.items(REPORT, "minor")] == [["ev1-4"]]


def test_a_finding_stays_open_until_applied_or_confirmed(desk):
    folder, script = desk
    assert findings.collect() == 0
    assert findings.check() == 1
    script["ev1-1"]["en"] = "New line"
    (folder / "s.tsv").write_text("ev1-2\treworded\nev1-3\tnot so\n", encoding="utf-8")
    assert findings.update(folder / "s.tsv", False) == 1  # settled, but no reviewer has looked
    (folder / "c.tsv").write_text("ev1-2\tok\t\nev1-3\tok\t\n", encoding="utf-8")
    assert findings.update(folder / "c.tsv", True) == 0
    script["ev1-3"]["en"] = "Another line"
    assert findings.check() == 1  # changed since it was settled
    assert findings.collect() == 0 and len(findings.load()) == 3  # collecting again adds nothing


def test_a_changed_scene_or_speaker_opens_the_finding(desk):
    """Also when the shared line still reads as the reviewer wanted."""
    _, script = desk
    script["ev1-1"]["en"] = "New line"
    script["ev1-1.0002"] = {"scene": "ev0002", "jp": "あ", "en": "There", "name": "瀬利奈"}
    findings.collect()
    state = lambda: next(r["state"] for r in findings.load() if r["id"] == "ev1-1")
    assert state() == "applied"
    for field, value in (("name", ""), ("en", "Elsewhere")):
        old, script["ev1-1.0002"][field] = script["ev1-1.0002"][field], value
        findings.collect()
        assert state() == "open"
        findings.collect()
        assert state() == "open"  # it stays so until somebody settles it
        script["ev1-1.0002"][field] = old
        findings.collect()
        assert state() == "applied"


def test_a_rejected_ruling_is_open_again(desk):
    folder, _ = desk
    findings.collect()
    (folder / "s.tsv").write_text("ev1-2\treworded\n", encoding="utf-8")
    findings.update(folder / "s.tsv", False)
    (folder / "c.tsv").write_text("ev1-2\tno\tstill wrong\n", encoding="utf-8")
    findings.update(folder / "c.tsv", True)
    row = next(r for r in findings.load() if r["id"] == "ev1-2")
    assert row["state"] == "open" and "still wrong" in row["reason"]

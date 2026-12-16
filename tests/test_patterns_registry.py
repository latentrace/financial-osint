"""The pattern library as data: `inputs/patterns/patterns.csv` beside
the prose library in `docs/Investigation_Records_Map.md`. The prose stays the reading text; the
registry is what code reads, and these tests hold the two in step: one row per entry, every
catalogue row an entry names in its row, the generated index equal to a fresh render, and the
question a job asks ("which shapes can these records carry") answered on known cases.
"""
import csv
from pathlib import Path

import pytest

from wt.patterns import registry as P

_ROOT = Path(__file__).resolve().parents[1]
MD = _ROOT / "docs" / "Investigation_Records_Map.md"


def _row(**kw):
    r = {"id": "a-shape", "name": "A shape", "group": "join", "block": "core", "catalogue_rows": "INFL-03",
         "hunt_kind": "hand", "hunt_ref": "", "notes": ""}
    r.update(kw)
    return r


# ------------------------------------------------------------------ the rules

def test_the_committed_registry_passes_its_rules():
    header, rows = P.load()
    assert P.validate(header, rows) == []
    assert len(rows) == 41


def test_vocabularies_are_closed_and_every_shape_names_a_catalogue_row():
    for field in ("group", "hunt_kind"):
        assert any(field in p for p in P.validate(P.FIELDS, [_row(**{field: "maybe"})], root=_ROOT))
    assert any("kebab" in p for p in P.validate(P.FIELDS, [_row(id="Not A Slug")], root=_ROOT))
    assert any("duplicate" in p for p in P.validate(P.FIELDS, [_row(), _row()], root=_ROOT))
    assert any("names no catalogue row" in p for p in P.validate(P.FIELDS, [_row(catalogue_rows="")], root=_ROOT))
    assert any("ZZZZ-99" in p for p in P.validate(P.FIELDS, [_row(catalogue_rows="INFL-03;ZZZZ-99")], root=_ROOT))


def test_a_hunt_in_code_must_resolve_and_a_hunt_by_hand_names_nothing():
    assert P.validate(P.FIELDS, [_row(hunt_kind="screen", hunt_ref="asset-held-while-deciding")], root=_ROOT) == []
    assert any("not a live screen" in p for p in P.validate(P.FIELDS, [_row(hunt_kind="screen", hunt_ref="no-such-screen")], root=_ROOT))
    assert P.validate(P.FIELDS, [_row(hunt_kind="module", hunt_ref="wt/sources/lda/lda_hunts.py")], root=_ROOT) == []
    assert any("is not a file" in p for p in P.validate(P.FIELDS, [_row(hunt_kind="module", hunt_ref="wt/nope.py")], root=_ROOT))
    assert any("by hand" in p for p in P.validate(P.FIELDS, [_row(hunt_kind="hand", hunt_ref="wt/sources/lda/lda_hunts.py")], root=_ROOT))


# ------------------------------------------------------------------ the registry against the prose library

def test_the_prose_library_is_read_entry_by_entry():
    entries = P.library_entries(MD.read_text(encoding="utf-8"))
    assert len(entries) == 41
    assert list(entries)[0] == "The revolver" and list(entries)[-1] == "The supplier out of its line"
    assert entries["The interval"].startswith("**The interval.** The days between a private act")
    assert "Kill check" in entries["The revival"] and "One more, added 2026-11-03" not in entries["The revival"]
    assert "Kill check" in entries["The next edition"] and "Five more, added 2026-12-14" not in entries["The next edition"]
    assert "Two more, added 2026-12-15" not in entries["The claim nobody defends"]
    last = entries["The supplier out of its line"]
    assert "Kill check" in last and "## The connections pass" not in last


def test_catalogue_ids_are_read_from_an_entry_with_ranges_opened():
    text = "Record: the lists (CORP-08 to CORP-13), the register (CORP-14, CORP-15), the courts (LEGAL-19 to LEGAL-21)."
    assert P.entry_rows(text) == {"CORP-08", "CORP-09", "CORP-10", "CORP-11", "CORP-12", "CORP-13", "CORP-14", "CORP-15",
                                  "LEGAL-19", "LEGAL-20", "LEGAL-21"}


def test_one_row_per_entry_and_every_catalogue_row_an_entry_names_is_in_its_row():
    header, rows = P.load()
    assert P.check_against_library(rows, MD.read_text(encoding="utf-8")) == []
    # the check itself: a missing row, an extra row and a dropped catalogue id each say so
    assert any("has no row" in p for p in P.check_against_library(rows[1:], MD.read_text(encoding="utf-8")))
    assert any("is not an entry" in p for p in P.check_against_library(rows + [_row(name="A shape nobody wrote")], MD.read_text(encoding="utf-8")))
    cut = [dict(r, catalogue_rows="INFL-03") if r["id"] == "the-interval" else r for r in rows]
    assert any("the-interval" in p and "XBRD-06" in p for p in P.check_against_library(cut, MD.read_text(encoding="utf-8")))


def test_the_committed_index_matches_a_fresh_render():
    header, rows = P.load()
    text = MD.read_text(encoding="utf-8")
    assert P.index_block(text) == P.render_index(rows), "run: python3 -m wt.patterns.registry --write"
    assert P.START in text and P.END in text


# ------------------------------------------------------------------ the question a job asks

def test_applicable_returns_the_shapes_a_record_set_can_carry_on_the_known_case():
    # the Turkish Trade Registry Gazette (XBRD-06) stands for a record set that carries several shapes
    header, rows = P.load()
    got = P.applicable(rows, ["XBRD-06"])
    ids = [m["id"] for m in got]
    assert {"recapitalization-on-the-eve", "the-interval", "the-burst", "the-common-hand"} <= set(ids)
    assert "the-parked-title" not in ids
    hit = next(m for m in got if m["id"] == "the-interval")
    assert hit["matched"] == ["XBRD-06"] and "CORP-05" in hit["missing"] and hit["hunt_kind"] == "screen"


def test_applicable_ranks_by_rows_in_hand_takes_a_group_prefix_and_refuses_a_typo():
    header, rows = P.load()
    assert P.applicable(rows, []) == []
    two = P.applicable(rows, ["XBRD-06", "CORP-05"])
    assert len(two[0]["matched"]) == 2 and len(two[-1]["matched"]) == 1
    by_group = {m["id"] for m in P.applicable(rows, ["XBRD"])}
    assert {"recapitalization-on-the-eve", "the-facilitator-as-the-subject"} <= by_group
    with pytest.raises(ValueError, match="XBRD-99"):
        P.applicable(rows, ["XBRD-99"])       # a typo must not read as "no shape applies"


def test_the_next_edition_applies_to_each_record_set_it_compares_and_stays_by_hand_until_the_parser_lands():
    # the first hunt is planned in the 278e parser's brief, not built
    header, rows = P.load()
    for row in ("OFFL-01", "INFL-03", "INFL-01", "CORP-01"):
        hit = next(m for m in P.applicable(rows, [row]) if m["id"] == "the-next-edition")
        assert hit["matched"] == [row] and hit["group"] == "filing-set" and hit["hunt_kind"] == "hand"
    assert "the-next-edition" not in {m["id"] for m in P.applicable(rows, ["XBRD-06"])}


def test_the_asked_block_lists_each_shape_with_its_hunt_and_an_empty_outcome():
    header, rows = P.load()
    block = P.asked_block(P.applicable(rows, ["XBRD-06"]))
    lines = block.splitlines()
    assert lines[0] == "| Shape | Hunt | Rows in hand | Rows not read | Outcome |"
    assert any(ln.startswith("| The interval | screen `the-interval` | XBRD-06 |") and ln.endswith("|  |") for ln in lines)


def test_cli_validates_and_answers(capsys):
    assert P.main([]) == 0
    assert "41 shape(s)" in capsys.readouterr().out
    assert P.main(["--applicable", "XBRD-06"]) == 0
    assert "the-interval" in capsys.readouterr().out
    assert P.main(["--show", "the-interval"]) == 0
    assert "The days between a private act" in capsys.readouterr().out
    assert P.main(["--applicable", "NOPE-01"]) == 2


def test_the_registry_csv_is_lf_and_utf8():
    raw = P.REGISTRY_PATH.read_bytes()
    assert b"\r" not in raw and raw.decode("utf-8")
    assert next(csv.reader(raw.decode("utf-8").splitlines())) == P.FIELDS

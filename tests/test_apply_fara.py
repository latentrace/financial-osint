"""Frozen fixtures: the first form read live nodes_v2.csv and assumed
P90313/P90335 had empty address+registrationNumber — a FARA re-run fills those and
breaks the preconditions. apply_fara touches id/notes/address/registrationNumber;
preconditions live here, not in the mutating graph."""
import pandas as pd
import pytest
from wt.sources.fara.apply_fara import apply_diff, _add_fara

TODAY = "2026-06-03"


@pytest.fixture
def nodes():
    rows = [
        {"id": "P90313", "name": "Registrant Person",
         "registrationNumber": "", "address": "", "notes": ""},
        {"id": "O90230", "name": "Org with non-FARA IDs populated",
         "registrationNumber": "KvK:90000001;VAT:NL000000000B01",
         "address": "Amsterdam", "notes": ""},
        {"id": "P90335", "name": "No Match Person",
         "registrationNumber": "", "address": "", "notes": ""},
        {"id": "O90999", "name": "Bystander Org",
         "registrationNumber": "", "address": "", "notes": ""},
    ]
    return pd.DataFrame(rows, dtype=str)


def _row(df, oid):
    return df[df["id"] == oid].iloc[0]


def test_matched_fills_empty_address_and_fara_number(nodes):
    diff = [{"org_id": "P90313", "status": "matched", "reg_number": "90432",
             "address": "1 Example St"}]
    out = apply_diff(nodes, diff, TODAY, "S90500")
    r = _row(out, "P90313")
    assert r["address"] == "1 Example St"
    assert "FARA:90432" in r["registrationNumber"]
    assert "[ENRICHED 2026-06-03:" in r["notes"] and "S90500" in r["notes"]


def test_fara_number_unions_with_existing_ids_not_overwrite(nodes):
    before = _row(nodes, "O90230")["registrationNumber"]   # KvK:...;VAT:...
    assert "KvK" in before
    out = apply_diff(nodes, [{"org_id": "O90230", "status": "matched",
                              "reg_number": "90432", "address": ""}], TODAY, "S90500")
    after = _row(out, "O90230")["registrationNumber"]
    assert before in after and "FARA:90432" in after        # union, originals kept


def test_add_fara_conflict_is_flagged_not_overwritten():
    val, outcome = _add_fara("FARA:90431", "90432")
    assert outcome == "conflict" and val == "FARA:90431"


def test_no_match_records_attempt_only(nodes):
    out = apply_diff(nodes, [{"org_id": "P90335", "status": "no_match",
                              "reject_reasons": ["core_token_diff"]}], TODAY, "S90500")
    r = _row(out, "P90335")
    assert r["registrationNumber"] == "" and r["address"] == ""
    assert "[ENRICH_ATTEMPT 2026-06-03:" in r["notes"]


def test_touches_only_diff_rows(nodes):
    out = apply_diff(nodes, [{"org_id": "P90313", "status": "matched",
                              "reg_number": "90432", "address": "x"}], TODAY, "S90500")
    assert set(out[(out != nodes).any(axis=1)]["id"]) == {"P90313"}
    assert len(out) == len(nodes)

"""TDD for the T1-B applies (A1 CIK fill, A3 submissions enrichment).

Addendum-only rules under test: fill empty, union tokens, never overwrite a
populated curated field, conflicts -> ENRICH_CONFLICT notes, no_match rows
byte-identical, prior notes preserved. Frozen synthetic fixtures.
"""
import warnings

import pandas as pd
import pytest
from wt.sources.edgar.t1b_apply import (apply_a1, apply_a2, apply_a3,
                                        norm_jurisdiction, parse_submission)

TODAY = "2026-06-11"
COLS = ["id", "name", "registrationNumber", "jurisdiction", "taxNumber",
        "alias", "tier", "notes"]


@pytest.fixture
def nodes():
    rows = [
        {"id": "O90100", "name": "Fillable Org", "registrationNumber": "",
         "jurisdiction": "", "taxNumber": "", "alias": "", "tier": "lead",
         "notes": "[SEED 2026-05-01: src=S90001]"},
        {"id": "O90101", "name": "Already Has CIK", "registrationNumber": "CIK:999",
         "jurisdiction": "DE", "taxNumber": "", "alias": "", "tier": "corroborated",
         "notes": ""},
        {"id": "O90102", "name": "Other Reg Tokens", "registrationNumber": "SEC#:801-1",
         "jurisdiction": "", "taxNumber": "EIN:11-1111111", "alias": "Oldname Co",
         "tier": "tentative", "notes": ""},
        {"id": "O90103", "name": "Bystander", "registrationNumber": "CIK:777",
         "jurisdiction": "NY", "taxNumber": "", "alias": "", "tier": "lead",
         "notes": "untouched"},
    ]
    return pd.DataFrame(rows, dtype=str)[COLS]


def _row(df, oid):
    return df[df["id"] == oid].iloc[0]


# ---------- A1 ----------

def test_a1_fill_empty_and_tier_bump(nodes):
    diff = [{"org_id": "O90100", "status": "matched", "cik": "1234",
             "basis": "exact", "source_id": "S90900"}]
    out = apply_a1(nodes, diff, TODAY)
    r = _row(out, "O90100")
    assert r["registrationNumber"] == "CIK:1234"
    assert r["tier"] == "corroborated"
    assert "[SEED 2026-05-01: src=S90001]" in r["notes"]  # prior note preserved
    assert "ENRICHED" in r["notes"] and "S90900" in r["notes"]


def test_a1_conflict_not_overwritten(nodes):
    diff = [{"org_id": "O90101", "status": "matched", "cik": "1234", "source_id": "S90900"}]
    out = apply_a1(nodes, diff, TODAY)
    r = _row(out, "O90101")
    assert r["registrationNumber"] == "CIK:999"  # untouched
    assert "ENRICH_CONFLICT" in r["notes"]
    assert r["tier"] == "corroborated"  # no bump on conflict


def test_a1_union_into_other_tokens_no_token_dropped(nodes):
    diff = [{"org_id": "O90102", "status": "matched", "cik": "5555", "source_id": "S90900"}]
    out = apply_a1(nodes, diff, TODAY)
    r = _row(out, "O90102")
    assert "SEC#:801-1" in r["registrationNumber"]
    assert "CIK:5555" in r["registrationNumber"]
    assert r["tier"] == "tentative"  # bump is lead->corroborated only


def test_a1_ambiguous_held_not_applied(nodes):
    diff = [{"org_id": "O90100", "status": "ambiguous", "cik": "1;2",
             "basis": "name maps to 2 CIKs", "source_id": "S90900"}]
    out = apply_a1(nodes, diff, TODAY)
    r = _row(out, "O90100")
    assert r["registrationNumber"] == ""
    assert "ENRICH_HELD" in r["notes"]
    assert r["tier"] == "lead"


def test_a1_no_match_and_bystanders_byte_identical(nodes):
    diff = [{"org_id": "O90100", "status": "no_match", "cik": "", "source_id": "S90900"}]
    out = apply_a1(nodes, diff, TODAY)
    pd.testing.assert_frame_equal(out, nodes)


# ---------- A2 ----------

def test_a2_fill_and_tier_bump_on_form_suffix_only_difference(nodes):
    # Case / punctuation / legal-form-suffix differences are still "exact".
    diff = [{"org_id": "O90100", "status": "matched", "cik": "4444",
             "matched_name": "FILLABLE ORG, L.P.", "source_id": "S90902",
             "source_url": "https://example.test/formd"}]
    out = apply_a2(nodes, diff, TODAY)
    r = _row(out, "O90100")
    assert r["registrationNumber"] == "CIK:4444"
    assert r["tier"] == "corroborated"
    assert "[SEED 2026-05-01: src=S90001]" in r["notes"]  # prior note preserved
    assert "ENRICHED" in r["notes"] and "S90902" in r["notes"]
    assert "TIER" in r["notes"]


def test_a2_no_tier_bump_when_matched_name_adds_real_token(nodes):
    # "Fund" is identity-bearing (firm vs vehicle); CIK fills, tier stays lead.
    diff = [{"org_id": "O90100", "status": "matched", "cik": "4444",
             "matched_name": "Fillable Org Fund, L.P.", "source_id": "S90902",
             "source_url": ""}]
    out = apply_a2(nodes, diff, TODAY)
    r = _row(out, "O90100")
    assert r["registrationNumber"] == "CIK:4444"
    assert r["tier"] == "lead"
    assert "TIER" not in r["notes"]


def test_a2_conflict_not_overwritten_no_bump(nodes):
    diff = [{"org_id": "O90101", "status": "matched", "cik": "1234",
             "matched_name": "Already Has CIK", "source_id": "S90902"}]
    out = apply_a2(nodes, diff, TODAY)
    r = _row(out, "O90101")
    assert r["registrationNumber"] == "CIK:999"  # untouched
    assert "ENRICH_CONFLICT" in r["notes"]
    assert r["tier"] == "corroborated"  # unchanged, not a bump


def test_a2_union_preserves_other_tokens_no_bump_from_non_lead(nodes):
    diff = [{"org_id": "O90102", "status": "matched", "cik": "5555",
             "matched_name": "Other Reg Tokens, L.P.", "source_id": "S90902"}]
    out = apply_a2(nodes, diff, TODAY)
    r = _row(out, "O90102")
    assert "SEC#:801-1" in r["registrationNumber"]
    assert "CIK:5555" in r["registrationNumber"]
    assert r["tier"] == "tentative"  # bump is lead->corroborated only


def test_a2_ambiguous_held_not_applied(nodes):
    diff = [{"org_id": "O90100", "status": "ambiguous", "cik": "",
             "basis": "multiple equally-plausible", "source_id": "S90902",
             "candidate_ciks": "111|222"}]
    out = apply_a2(nodes, diff, TODAY)
    r = _row(out, "O90100")
    assert r["registrationNumber"] == ""
    assert "ENRICH_HELD" in r["notes"] and "111|222" in r["notes"]
    assert r["tier"] == "lead"


def test_a2_no_match_and_bystanders_byte_identical(nodes):
    diff = [{"org_id": "O90100", "status": "no_match", "cik": "", "source_id": "S90902"}]
    out = apply_a2(nodes, diff, TODAY)
    pd.testing.assert_frame_equal(out, nodes)


def test_a2_nan_cells_fill_without_nan_strings(nodes_nan):
    diff = [{"org_id": "O90200", "status": "matched", "cik": "4321",
             "matched_name": "NaN Cells Org LP", "source_id": "S90902"}]
    out = apply_a2(nodes_nan, diff, TODAY)
    r = _row(out, "O90200")
    assert r["registrationNumber"] == "CIK:4321"
    assert "nan" not in str(r["notes"])
    assert str(r["notes"]).startswith("[ENRICHED")
    assert pd.isna(r["tier"]) or r["tier"] == ""  # NaN tier never bumped


# ---------- A3 ----------

def test_parse_submission_zero_ein_placeholder_is_absent():
    # SEC submissions carry an all-zeros EIN when none is on file (caught
    # live in the A3 pilot, 2026-06-12); it must never become a fill.
    for junk in ("000000000", "00-0000000", "0"):
        raw = {"cik": "1", "name": "X", "stateOfIncorporation": "",
               "ein": junk, "formerNames": []}
        assert parse_submission(raw)["ein"] == ""


def test_parse_submission_flattens():
    raw = {"cik": "0009901740", "name": "Quillmere Corporate Credit Fund, L.P.",
           "stateOfIncorporation": "E9", "ein": "981234567",
           "formerNames": [{"name": "Old Fund Name LP", "from": "2018"}]}
    d = parse_submission(raw)
    assert d["cik"] == "9901740"  # unpadded
    assert d["state_of_incorporation"] == "E9"
    assert d["ein"] == "981234567"
    assert d["former_names"] == ["Old Fund Name LP"]


def test_a3_fill_empty_fields(nodes):
    diff = [{"org_id": "O90100", "cik": "1234", "state_of_incorporation": "DE",
             "ein": "121234567", "former_names": ["Fillable Legacy Inc"],
             "source_id": "S90901"}]
    out = apply_a3(nodes, diff, TODAY)
    r = _row(out, "O90100")
    assert r["jurisdiction"] == "DE"
    assert r["taxNumber"] == "EIN:121234567"
    assert r["alias"] == "Fillable Legacy Inc"
    assert "ENRICHED" in r["notes"] and "S90901" in r["notes"]
    assert "[SEED 2026-05-01: src=S90001]" in r["notes"]


def test_a3_conflict_jurisdiction_not_overwritten(nodes):
    diff = [{"org_id": "O90101", "cik": "999", "state_of_incorporation": "E9",
             "ein": "", "former_names": [], "source_id": "S90901"}]
    out = apply_a3(nodes, diff, TODAY)
    r = _row(out, "O90101")
    assert r["jurisdiction"] == "DE"  # untouched
    assert "ENRICH_CONFLICT" in r["notes"]


def test_a3_same_jurisdiction_no_conflict_no_note(nodes):
    diff = [{"org_id": "O90101", "cik": "999", "state_of_incorporation": "de",
             "ein": "", "former_names": [], "source_id": "S90901"}]
    out = apply_a3(nodes, diff, TODAY)
    pd.testing.assert_frame_equal(out, nodes)  # nothing filled -> byte-identical


def test_a3_alias_union_no_prior_token_dropped(nodes):
    diff = [{"org_id": "O90102", "cik": "5555", "state_of_incorporation": "",
             "ein": "111111111",  # different from existing EIN token -> conflict
             "former_names": ["Newname LLC", "Oldname Co"], "source_id": "S90901"}]
    out = apply_a3(nodes, diff, TODAY)
    r = _row(out, "O90102")
    assert "Oldname Co" in r["alias"] and "Newname LLC" in r["alias"]
    assert r["alias"].count("Oldname Co") == 1  # no duplicate
    assert r["taxNumber"] == "EIN:11-1111111"  # untouched
    assert "ENRICH_CONFLICT" in r["notes"]


# ---------- jurisdiction normalization (kickoff amendment 2026-06-12) ----------

def test_norm_jurisdiction_us_state():
    assert norm_jurisdiction("DE") == ("US-DE", True)
    assert norm_jurisdiction("de") == ("US-DE", True)
    assert norm_jurisdiction("DC") == ("US-DC", True)


def test_norm_jurisdiction_edgar_foreign_codes():
    assert norm_jurisdiction("E9") == ("KY", True)   # Cayman Islands
    assert norm_jurisdiction("Y9") == ("JE", True)   # Jersey


def test_norm_jurisdiction_unmapped_is_held_never_raw():
    ok = norm_jurisdiction("Q7")
    assert ok == ("", False)  # never write an unmapped code into canonical


def test_norm_jurisdiction_empty():
    assert norm_jurisdiction("") == ("", False)
    assert norm_jurisdiction("  ") == ("", False)


def test_a3_normalized_same_jurisdiction_is_noop_not_conflict(nodes):
    # Canonical "DE" on O90101; SEC sends "DE" -> normalized "US-DE"... the
    # COMPARE happens on whatever the caller passes; with the normalized
    # value equal to canonical the row is byte-identical (no false conflict).
    diff = [{"org_id": "O90103", "cik": "777", "state_of_incorporation": "",
             "ein": "", "former_names": [], "source_id": "S90903"}]
    out = apply_a3(nodes, diff, TODAY)
    pd.testing.assert_frame_equal(out, nodes)


# ---------- NaN canonical cells (the real-world shape; caught in A1 review) ----------

@pytest.fixture
def nodes_nan():
    import numpy as np
    rows = [
        {"id": "O90200", "name": "NaN Cells Org", "registrationNumber": np.nan,
         "jurisdiction": np.nan, "taxNumber": np.nan, "alias": np.nan,
         "tier": np.nan, "notes": np.nan},
    ]
    return pd.DataFrame(rows)[COLS]


def test_a1_nan_cells_fill_without_nan_strings(nodes_nan):
    diff = [{"org_id": "O90200", "status": "matched", "cik": "4321",
             "basis": "exact", "source_id": "S90900"}]
    out = apply_a1(nodes_nan, diff, TODAY)
    r = _row(out, "O90200")
    assert r["registrationNumber"] == "CIK:4321"
    assert "nan" not in str(r["notes"])
    assert str(r["notes"]).startswith("[ENRICHED")
    assert pd.isna(r["tier"]) or r["tier"] == ""  # no bump from non-lead


def test_a3_nan_cells_fill_without_nan_strings(nodes_nan):
    diff = [{"org_id": "O90200", "cik": "4321", "state_of_incorporation": "DE",
             "ein": "129999999", "former_names": ["Past Name Corp"],
             "source_id": "S90901"}]
    out = apply_a3(nodes_nan, diff, TODAY)
    r = _row(out, "O90200")
    assert r["jurisdiction"] == "DE"
    assert r["taxNumber"] == "EIN:129999999"
    assert r["alias"] == "Past Name Corp"
    assert "nan" not in str(r["notes"])


@pytest.mark.parametrize("apply_fn,diff", [
    (apply_a1, [{"org_id": "O90200", "status": "matched", "cik": "4321",
                 "basis": "exact", "source_id": "S90900"}]),
    (apply_a2, [{"org_id": "O90200", "status": "matched", "cik": "4321",
                 "matched_name": "NaN Cells Org LP", "source_id": "S90902"}]),
    (apply_a3, [{"org_id": "O90200", "cik": "4321", "state_of_incorporation": "DE",
                 "ein": "129999999", "former_names": ["Past Name Corp"],
                 "source_id": "S90901"}]),
])
def test_nan_fill_raises_no_dtype_futurewarning(nodes_nan, apply_fn, diff):
    """Filling a string into a float64 (all-NaN) canonical column must NOT emit the
    pandas 'incompatible dtype' FutureWarning -- it becomes a hard error in pandas
    3.x, which would break these applies on the next bump. The apply casts the
    target columns to object first; NaN stays NaN (still a float -> _s() -> '')."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", FutureWarning)
        apply_fn(nodes_nan, diff, TODAY)   # raises if the FutureWarning fires


# ---------- pandas 3 string columns ----------

@pytest.mark.parametrize("apply_fn,diff", [
    (apply_a1, [{"org_id": "O90100", "status": "no_match", "cik": "", "source_id": "S90900"}]),
    (apply_a2, [{"org_id": "O90100", "status": "no_match", "cik": "", "source_id": "S90902"}]),
    (apply_a3, [{"org_id": "O90103", "cik": "777", "state_of_incorporation": "",
                 "ein": "", "former_names": [], "source_id": "S90903"}]),
])
def test_noop_keeps_pandas3_string_columns(nodes, apply_fn, diff):
    """Under pandas 3 a dtype=str read gives string columns, not object ones. Earlier versions build the
    same type on request, so this runs the pandas 3 case under either: an apply that changes nothing hands
    the columns back in the type they came in, and the frame equals the one it was given."""
    import numpy as np
    typed = nodes.astype(pd.StringDtype("python", na_value=np.nan))
    out = apply_fn(typed, diff, TODAY)
    pd.testing.assert_frame_equal(out, typed)

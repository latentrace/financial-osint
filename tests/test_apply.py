"""TDD for the append-only canonical apply step.

Enforces the surgical-changes / addendum-only mutation rules from
lt-graph-mutation: fill empty external_ids, append a provenance note,
never overwrite a populated curated field, touch only the rows in the diff.

Fixtures are frozen in-test: a test that reads live nodes_v2.csv and assumes
O93974/O93984 are unfilled breaks on the next EDGAR pass. Ids mirror canonical
ids for readability but rows are synthetic; preconditions live here, not in
the mutating graph.
"""
import pandas as pd
import pytest
from wt.sources.edgar.apply import apply_diff

TODAY = "2026-06-03"


@pytest.fixture
def nodes():
    rows = [
        {"id": "O90001", "name": "Anchor Org (CIK pre-populated)",
         "registrationNumber": "CIK:9900133", "notes": "curated anchor row"},
        {"id": "O93974", "name": "Enrich Target Org",
         "registrationNumber": "",
         "notes": "[OGE_278E_EXTRACT 2026-05-28: src=S90210]"},
        {"id": "O93984", "name": "No Match Org",
         "registrationNumber": "",
         "notes": "[OGE_278E_EXTRACT 2026-05-28: src=S90210]"},
        {"id": "O90500", "name": "Bystander Org",
         "registrationNumber": "LEI:529900EXAMPLE000000", "notes": ""},
    ]
    return pd.DataFrame(rows, dtype=str)


def _row(nodes, oid):
    return nodes[nodes["id"] == oid].iloc[0]


def test_matched_fills_empty_external_ids_with_cik(nodes):
    diff = [{"org_id": "O93974", "status": "matched", "cik": "0001700000",
             "source_id": "S90401", "source_url": "https://www.sec.gov/x"}]
    out = apply_diff(nodes, diff, TODAY)
    assert "CIK:0001700000" in _row(out, "O93974")["registrationNumber"]


def test_matched_appends_enriched_note_preserving_prior_notes(nodes):
    before = _row(nodes, "O93974")["notes"]
    assert "OGE_278E_EXTRACT" in before
    diff = [{"org_id": "O93974", "status": "matched", "cik": "0001700000",
             "source_id": "S90401", "source_url": "https://www.sec.gov/x"}]
    out = apply_diff(nodes, diff, TODAY)
    note = _row(out, "O93974")["notes"]
    assert "OGE_278E_EXTRACT" in note            # prior preserved
    assert "[ENRICHED 2026-06-03:" in note        # addendum added
    assert "CIK=0001700000" in note and "S90401" in note


def test_the_fill_tag_names_its_column_for_the_commit_boundary(nodes):
    """ADR-045: the tag a fill appends credits the value at tools/commit_canon.py's attribute check."""
    from wt.checkers.attr_source import credited
    before = _row(nodes, "O93974")["notes"]
    diff = [{"org_id": "O93974", "status": "matched", "cik": "0001700000",
             "source_id": "S90401", "source_url": "https://www.sec.gov/x"}]
    after = _row(apply_diff(nodes, diff, TODAY), "O93974")["notes"]
    assert credited("registrationNumber", after[len(before):])


def test_the_opencorporates_fill_tag_names_its_column_too(nodes):
    from wt.checkers.attr_source import credited
    from wt.sources.opencorporates.apply import apply_diff as oc_apply
    before = _row(nodes, "O93974")["notes"]
    diff = [{"org_id": "O93974", "status": "matched", "scheme": "US-DE", "company_number": "1234567",
             "source_id": "S90402", "source_url": "https://opencorporates.com/x"}]
    out = _row(oc_apply(nodes, diff, TODAY), "O93974")
    assert "US-DE:1234567" in out["registrationNumber"]
    assert credited("registrationNumber", out["notes"][len(before):])


def test_no_match_leaves_external_ids_empty_but_records_attempt(nodes):
    diff = [{"org_id": "O93984", "status": "no_match", "cik": "",
             "reject_reasons": ["sibling_numeral:['ii']"]}]
    out = apply_diff(nodes, diff, TODAY)
    r = _row(out, "O93984")
    assert r["registrationNumber"] == ""               # no ID invented
    assert "[ENRICH_ATTEMPT 2026-06-03:" in r["notes"]
    assert "OGE_278E_EXTRACT" in r["notes"]       # prior preserved


def test_never_overwrites_a_populated_external_ids(nodes):
    # O90001 already carries CIK:9900133 — a (wrong) diff must not clobber it
    assert "CIK:9900133" in _row(nodes, "O90001")["registrationNumber"]
    diff = [{"org_id": "O90001", "status": "matched", "cik": "9999999999",
             "source_id": "S90401", "source_url": "https://x"}]
    out = apply_diff(nodes, diff, TODAY)
    eid = _row(out, "O90001")["registrationNumber"]
    assert "CIK:9900133" in eid                    # original kept
    assert "CIK:9999999999" not in eid             # not overwritten/appended
    assert "ENRICH_CONFLICT" in _row(out, "O90001")["notes"]


def test_touches_only_rows_in_the_diff(nodes):
    diff = [{"org_id": "O93974", "status": "matched", "cik": "0001700000",
             "source_id": "S90401", "source_url": "https://x"}]
    out = apply_diff(nodes, diff, TODAY)
    changed = (out != nodes).any(axis=1)
    changed_ids = set(out[changed]["id"])
    assert changed_ids == {"O93974"}

    assert len(out) == len(nodes)                  # no rows added/dropped


# ---- provenance helpers (Document node minting) ----
from wt.sources.edgar.apply import next_s_id, append_docs


@pytest.fixture
def docs():
    rows = [
        {"id": "S90001", "name": "Seed doc", "doc_type": "filing",
         "sourceUrl": "https://x/1", "tier": "corroborated"},
        {"id": "S90210", "name": "OGE 278e extract", "doc_type": "oge_278e",
         "sourceUrl": "https://x/2", "tier": "ground_truth"},
        {"id": "S90401", "name": "EDGAR submissions", "doc_type": "sec_submissions",
         "sourceUrl": "https://x/3", "tier": "ground_truth"},
    ]
    return pd.DataFrame(rows, dtype=str)


def test_next_s_id_is_max_plus_one(docs):
    nxt = next_s_id(docs)
    nums = docs["id"].str.extract(r"S(\d+)").astype(float)
    assert int(nxt[1:]) == int(nums.max().iloc[0]) + 1


def test_append_docs_adds_rows_without_touching_existing(docs):
    new = [{"id": "S99001", "name": "EDGAR submissions CIK 0001700000",
            "doc_type": "sec_submissions", "sourceUrl": "https://data.sec.gov/x",
            "tier": "ground_truth"}]
    out = append_docs(docs, new)
    assert len(out) == len(docs) + 1
    assert (out.iloc[:len(docs)].reset_index(drop=True)
            == docs.reset_index(drop=True)).all().all()   # originals untouched
    assert out[out["id"] == "S99001"].iloc[0]["doc_type"] == "sec_submissions"

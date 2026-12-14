"""acceptance tests for wt.security.safe_merge, the owned applier for canon changes
that DROP or REWIRE rows (an entity-resolution merge, an edge dedup).

safe_apply validates only prefix-preserving ADDs.
These tests hold the assertions a drop or a rewire needs, once, on frozen synthetic fixtures built
here with the live canonical HEADERS (cell shapes mirror canon: empty is "", never NaN); no live
canonical is read or written. The branch scan is injected, so no test needs git.
ASCII-only source.
"""
import hashlib
import importlib.util
import json
import pathlib

import pytest

from wt.security import commit_guard, contract_digest, safe_apply, safe_merge

ROOT = pathlib.Path(__file__).resolve().parents[1]

HDR = {
    "nodes_v2.csv": (
        "id,name,schema,subtype_legacy,classification,ownership_context,person_role,jurisdiction,"
        "nationality,incorporationDate,address,address_normalized,key_identifier,leiCode,taxNumber,"
        "registrationNumber,legalForm,status,tier,canonical_node_id,external_ids,notes,alias,topics,"
        "cikCode,uniqueEntityId,vatCode,cageCode,giiNumber,isin,isinCode,ticker,wikidataId,dunsCode,"
        "country,amountUsd,innCode,ogrnCode,idNumber,id_provenance").split(","),
    "edges_v2.csv": (
        "edge_id,source,target,relationship_canonical,original_verb,role,post,tier,Q,R,F,C,"
        "confidence_score,source_ids,startDate,endDate,status,extraction_method,lead_type,notes,"
        "amountUsd,currency,sharesValue").split(","),
    "edges_v2_leaf.csv": (
        "edge_id,source,target,relationship_canonical,original_verb,role,tier,Q,R,F,C,"
        "confidence_score,source_ids,startDate,endDate,status,extraction_method,lead_type,"
        "notes").split(","),
    "documents_v2.csv": "id,name,type,doc_type,outlet,sourceUrl,archive_url,date,tier,notes,contentHash".split(","),
    "deals_v2.csv": (
        "id,name,type,deal_type,instrument_legacy,value_usd_low,value_usd_high,date,legal_authority,"
        "cfius_status,status,tier,canonical_node_id,notes,amountUsd,currency").split(","),
}

LEI = "DEMO00GRAPH000012640"
NOOP_SCAN = lambda new_ids, cwd: {}  # noqa  (no git in tests)


def row(fname, /, **kv):
    r = [""] * len(HDR[fname])
    for k, v in kv.items():
        r[HDR[fname].index(k)] = v
    return r


def cell(rows, rid, col):
    h = rows[0]
    for r in rows[1:]:
        if r[0] == rid:
            return r[h.index(col)]
    raise KeyError(rid)


def ids(rows):
    return [r[0] for r in rows[1:]]


def _canon():
    N, E, L, S, D = "nodes_v2.csv", "edges_v2.csv", "edges_v2_leaf.csv", "documents_v2.csv", "deals_v2.csv"
    return {
        N: [HDR[N],
            row(N, id="O1", name="Acme Holdings LLC", schema="Organization", taxNumber="12-3456789",
                status="active", tier="corroborated", alias="Acme", topics="defense",
                notes="[SEED 2026-01-01: src=S1] Acme parent; see also O2."),
            row(N, id="O2", name="Acme Holdings", schema="Organization", leiCode=LEI, jurisdiction="GB",
                legalForm="CHARITY", status="active", tier="lead", alias="Acme UK", topics="defense|uk",
                notes="UK body. Kin of O3."),
            row(N, id="O3", name="ACME HOLDINGS LLC - Fairfax", schema="Organization",
                subtype_legacy="company", status="unknown", tier="lead", topics="finance",
                notes="payer line"),
            row(N, id="O4", name="Beta Corp", schema="Organization", status="active",
                notes="Partner of O2 and O3; [MERGED 2026-05-01: absorbed O99; distinct from O2]"),
            row(N, id="O5", name="Acme LLC (old)", schema="Organization", status="inactive",
                canonical_node_id="O2"),
            row(N, id="O6", name="Treasurer, Acme", schema="Position", key_identifier="org=O3"),
            row(N, id="O7", name="Acme 5% note 2030", schema="Security"),
            row(N, id="P1", name="Jane Roe", schema="Person", notes="")],
        E: [HDR[E],
            row(E, edge_id="E1", source="P1", target="O1", relationship_canonical="RECEIVED_COMPENSATION",
                tier="lead", confidence_score="0.5", source_ids="S1", notes="278e Part 4"),
            row(E, edge_id="E2", source="P1", target="O3", relationship_canonical="RECEIVED_COMPENSATION",
                tier="corroborated", confidence_score="0.6", source_ids="S2", notes="278e Part 2"),
            row(E, edge_id="E3", source="O2", target="O4", relationship_canonical="OWNS",
                tier="tentative", confidence_score="0.5", source_ids="S1", notes="O2 stake"),
            row(E, edge_id="E6", source="P1", target="O4", relationship_canonical="HELD_POSITION_AT",
                tier="lead", confidence_score="0.4", source_ids="S1", notes="Board seat; O2 affiliate")],
        L: [HDR[L],
            row(L, edge_id="E5", source="O3", target="O7", relationship_canonical="HOLDS_ASSET",
                tier="lead", confidence_score="0.5", source_ids="S2")],
        S: [HDR[S],
            row(S, id="S1", name="Acme 10-K", type="Document", doc_type="web_page", tier="corroborated"),
            row(S, id="S2", name="Roe 278e", type="Document", doc_type="web_page", tier="corroborated",
                notes="cites O3 filing")],
        D: [HDR[D],
            row(D, id="D1", name="Acme buyout", type="Deal", canonical_node_id="O2")],
    }


PROV = {
    "O2": ("[MERGED 2026-10-04: absorbed O2; same entity as O1 on EIN 12-3456789 (S3); O2's leiCode "
           "%s, jurisdiction GB and legalForm CHARITY are the UK body's and not carried]" % LEI),
    "O3": "[MERGED 2026-10-04: absorbed O3; ' - Fairfax' is the form's city (S3)]",
    "E2": "[DEDUP 2026-10-04: absorbed E2 (tier corroborated, src S2) into E1; one payment, one edge]",
}
DOC_S3 = row("documents_v2.csv", id="S3", name="Acme EIN letter", type="Document", doc_type="web_page",
             tier="corroborated", notes="[SAMPLE-MERGE-TEST 2026-10-04] cited in the O2/O3 merge basis")
DELTAS = {"nodes_v2.csv": -2, "edges_v2.csv": -1, "edges_v2_leaf.csv": 0, "documents_v2.csv": 1,
          "deals_v2.csv": 0}


def _spec(**over):
    s = dict(nodes={"O2": "O1", "O3": "O1"}, edges={"E2": "E1"}, provenance=dict(PROV),
             fill={"O3": ["subtype_legacy"]},
             do_not_carry={"O2": ["leiCode", "jurisdiction", "legalForm"]},
             union_cols=("alias", "topics"), union_add={"O1": {"alias": ["Acme Holdings"]}},
             add_rows={"documents_v2.csv": [list(DOC_S3)]},
             expect={"O2": {"leiCode": LEI}, "O1": {"taxNumber": "12-3456789"},
                     "E2": {"tier": "corroborated"}})
    s.update(over)
    return s


def _write_canon(d, frames):
    d.mkdir(parents=True, exist_ok=True)
    for name, rows in frames.items():
        safe_apply.write_rows(d / name, rows)


def _run(tmp_path, canon=None, apply=False, **over):
    cd = tmp_path / "canon"
    if not cd.exists():
        _write_canon(cd, canon or _canon())
    kw = dict(canon_dir=cd, expected_deltas=dict(DELTAS), stage_dir=tmp_path / "stage",
              bak_suffix=".bak.test", apply=apply, branch_scan=NOOP_SCAN)
    kw.update(_spec())
    kw.update(over)
    return safe_merge.safe_merge(**kw)


def _bytes(d):
    return {n: (d / n).read_bytes() for n in safe_merge.FILES}


# ===========================================================================
# 1. A three-node cluster with a do-not-carry LEI (plus the edge dedup it forces)
# ===========================================================================

def test_three_node_cluster_merges_and_does_not_carry_the_lei(tmp_path):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    before = _bytes(cd)
    res = _run(tmp_path, apply=True, receipt_path=tmp_path / "receipt.json", job_id="T-CLUSTER")
    assert res.ok and res.gate_green and res.applied
    out = {n: safe_apply.read_rows(cd / n) for n in safe_merge.FILES}
    N, E, L = out["nodes_v2.csv"], out["edges_v2.csv"], out["edges_v2_leaf.csv"]
    assert ids(N) == ["O1", "O4", "O5", "O6", "O7", "P1"]                 # victims dropped, order kept
    # the do-not-carry fields: O1's empty leiCode/jurisdiction/legalForm stay empty
    assert cell(N, "O1", "leiCode") == "" and cell(N, "O1", "jurisdiction") == ""
    assert cell(N, "O1", "legalForm") == ""
    assert cell(N, "O1", "subtype_legacy") == "company"                    # the one allowed fill
    assert cell(N, "O1", "alias") == "Acme|Acme UK|Acme Holdings"          # union + caller add
    assert cell(N, "O1", "topics") == "defense|uk|finance"
    assert cell(N, "O1", "status") == "active"                             # curated status kept
    notes = cell(N, "O1", "notes")
    assert notes.startswith("[SEED 2026-01-01: src=S1] Acme parent; see also O2.")
    assert "[from O2] UK body. Kin of O3." in notes and "[from O3] payer line" in notes
    assert notes.count(PROV["O2"]) == 1 and notes.count(PROV["O3"]) == 1
    # every pointer space rewired: edge endpoints (core AND leaf), canonical_node_id, key_identifier
    assert (cell(E, "E3", "source"), cell(L, "E5", "source")) == ("O1", "O1")
    assert cell(N, "O5", "canonical_node_id") == "O1"
    assert cell(N, "O6", "key_identifier") == "org=O1"
    assert cell(out["deals_v2.csv"], "D1", "canonical_node_id") == "O1"
    # the edge dedup the rewire forced (E2 became P1 -> O1 RECEIVED_COMPENSATION, E1's key)
    assert ids(E) == ["E1", "E3", "E6"]
    assert cell(E, "E1", "tier") == "corroborated" and cell(E, "E1", "source_ids") == "S1;S2"
    assert cell(E, "E1", "notes").endswith(PROV["E2"])
    assert ids(out["documents_v2.csv"]) == ["S1", "S2", "S3"]
    # every file changed here (leaf E5 rewired, deals D1 remapped): one byte-exact .bak each
    for n in safe_merge.FILES:
        assert (cd / (n + ".bak.test")).read_bytes() == before[n]


def test_do_not_carry_suppresses_the_union_for_that_victim_only(tmp_path):
    # O2's alias is the UK body's: not carried; O2's topics and O3's alias still union
    _run(tmp_path, apply=True, do_not_carry={"O2": ["leiCode", "jurisdiction", "legalForm", "alias"]},
         union_add={"O1": {"alias": ["Acme Holdings"]}})
    N = safe_apply.read_rows(tmp_path / "canon" / "nodes_v2.csv")
    assert cell(N, "O1", "alias") == "Acme|Acme Holdings"
    assert cell(N, "O1", "topics") == "defense|uk|finance"


def test_do_not_carry_is_refused_in_a_fill_list(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="do-not-carry"):
        _run(tmp_path, fill={"O2": ["leiCode"], "O3": ["subtype_legacy"]})


def test_a_carried_do_not_carry_value_is_caught_by_the_verifier(tmp_path):
    # planted fault: a build that leaked O2's LEI onto O1 must not pass verify_merge
    canon = _canon()
    plan = safe_merge.plan_merge(canon, **_spec())
    result, _, _ = safe_merge.build_merge(canon, plan)
    N = result["nodes_v2.csv"]
    N[ids(N).index("O1") + 1][HDR["nodes_v2.csv"].index("external_ids")] = "LEI=" + LEI
    errs = safe_merge.verify_merge(canon, result, plan, DELTAS)
    assert any("do-not-carry" in e for e in errs), errs


# ===========================================================================
# 2. An edge dedup with a tier raise (the edge_fix shape: no node merge)
# ===========================================================================

def test_edge_dedup_raises_tier_unions_sources_and_fills(tmp_path):
    canon = _canon()
    res = _run(tmp_path, canon=canon, apply=True, nodes={}, edges={"E2": "E1"},
               provenance={"E2": PROV["E2"]}, fill={"E2": {"amountUsd": "25000", "currency": "USD",
                                                             "startDate": "2024-05-17"}},
               do_not_carry={}, union_add={}, add_rows={}, expect={"E2": {"tier": "corroborated"}},
               expected_deltas={"nodes_v2.csv": 0, "edges_v2.csv": -1, "edges_v2_leaf.csv": 0,
                                "documents_v2.csv": 0, "deals_v2.csv": 0})
    assert res.applied
    E = safe_apply.read_rows(tmp_path / "canon" / "edges_v2.csv")
    assert ids(E) == ["E1", "E3", "E6"]
    assert cell(E, "E1", "tier") == "corroborated"                         # lead -> corroborated
    assert cell(E, "E1", "source_ids") == "S1;S2"
    assert (cell(E, "E1", "amountUsd"), cell(E, "E1", "currency")) == ("25000", "USD")
    assert cell(E, "E1", "confidence_score") == "0.5"                      # tier flip leaves the score
    assert cell(E, "E1", "notes") == "278e Part 4 " + PROV["E2"]
    # files the dedup does not touch are byte-identical and get no .bak
    assert not (tmp_path / "canon" / "nodes_v2.csv.bak.test").exists()


def test_shared_dedup_line_for_two_victims_lands_once(tmp_path):
    canon = _canon()
    E = canon["edges_v2.csv"]
    E.append(row("edges_v2.csv", edge_id="E7", source="O1", target="P1", relationship_canonical="RECEIVED_COMPENSATION",
                  tier="tentative", confidence_score="0.5", source_ids="S1"))
    line = "[DEDUP 2026-10-04: absorbed E2 and E7 into E1]"
    res = _run(tmp_path, canon=canon, apply=True, nodes={}, edges={"E2": "E1", "E7": "E1"},
               provenance={"E2": line, "E7": line}, fill={}, do_not_carry={}, union_add={}, add_rows={},
               expect={}, expected_deltas={"nodes_v2.csv": 0, "edges_v2.csv": -2, "edges_v2_leaf.csv": 0,
                                           "documents_v2.csv": 0, "deals_v2.csv": 0})
    assert res.applied
    out = safe_apply.read_rows(tmp_path / "canon" / "edges_v2.csv")
    assert cell(out, "E1", "notes").count(line) == 1
    assert cell(out, "E1", "tier") == "corroborated"


def test_an_explicit_fill_into_a_populated_cell_is_refused(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="populated"):
        _run(tmp_path, nodes={}, edges={"E2": "E1"}, provenance={"E2": PROV["E2"]},
             fill={"E2": {"notes": "overwrite"}}, do_not_carry={}, union_add={}, add_rows={}, expect={},
             expected_deltas={"nodes_v2.csv": 0, "edges_v2.csv": -1, "edges_v2_leaf.csv": 0,
                              "documents_v2.csv": 0, "deals_v2.csv": 0})


def test_tier_raise_to_ground_truth_below_the_floor_is_gate_red(tmp_path):
    canon = _canon()
    E = canon["edges_v2.csv"]
    E[2][HDR["edges_v2.csv"].index("tier")] = "ground_truth"               # E2, confidence 0.6
    E[2][HDR["edges_v2.csv"].index("confidence_score")] = "0.9"
    with pytest.raises(safe_merge.SafeMergeRefused, match="RED"):
        _run(tmp_path, canon=canon, nodes={}, edges={"E2": "E1"}, provenance={"E2": PROV["E2"]}, fill={},
             do_not_carry={}, union_add={}, add_rows={}, expect={},
             expected_deltas={"nodes_v2.csv": 0, "edges_v2.csv": -1, "edges_v2_leaf.csv": 0,
                              "documents_v2.csv": 0, "deals_v2.csv": 0})


# ===========================================================================
# 3. A residual reference in a third-party note; 4. the survivor-notes exemption
# ===========================================================================

def test_third_party_notes_are_remapped_and_history_is_kept(tmp_path):
    _run(tmp_path, apply=True)
    cd = tmp_path / "canon"
    N = safe_apply.read_rows(cd / "nodes_v2.csv")
    E = safe_apply.read_rows(cd / "edges_v2.csv")
    assert cell(E, "E6", "notes") == "Board seat; O1 affiliate"
    assert cell(E, "E3", "notes") == "O1 stake"
    assert cell(safe_apply.read_rows(cd / "documents_v2.csv"), "S2", "notes") == "cites O1 filing"
    # a [MERGED ...] segment is a dated record of what happened: kept as written
    assert cell(N, "O4", "notes") == "Partner of O1 and O1; [MERGED 2026-05-01: absorbed O99; distinct from O2]"


def test_a_residual_in_a_column_the_merge_does_not_remap_refuses(tmp_path):
    canon = _canon()
    canon["nodes_v2.csv"][4][HDR["nodes_v2.csv"].index("alias")] = "Beta (see O2)"   # O4.alias
    with pytest.raises(safe_merge.SafeMergeRefused, match="residual"):
        _run(tmp_path, canon=canon)
    assert not (tmp_path / "canon" / "nodes_v2.csv.bak.test").exists()


def test_survivor_notes_are_exempt_for_their_own_victims_only(tmp_path):
    canon = _canon()
    N = canon["nodes_v2.csv"]
    N.append(row("nodes_v2.csv", id="O8", name="Gamma SA", schema="Organization", notes="twin of O9"))
    N.append(row("nodes_v2.csv", id="O9", name="Gamma S.A.", schema="Organization", notes="Gamma"))
    N[1][HDR["nodes_v2.csv"].index("notes")] += " Supplier: O8."            # O1 names ANOTHER cluster's victim
    prov = dict(PROV, O8="[MERGED 2026-10-04: absorbed O8; punctuation twin of O9]")
    deltas = dict(DELTAS, **{"nodes_v2.csv": -3})
    _run(tmp_path, canon=canon, apply=True, nodes={"O2": "O1", "O3": "O1", "O8": "O9"}, provenance=prov,
         expected_deltas=deltas)
    out = safe_apply.read_rows(tmp_path / "canon" / "nodes_v2.csv")
    o1 = cell(out, "O1", "notes")
    assert "see also O2." in o1                  # own victim: exempt, kept as written
    assert "Supplier: O9." in o1 and "O8" not in o1.split("[from")[0]   # other cluster's victim: remapped
    assert "[from O8] twin of O9" in cell(out, "O9", "notes")


# ===========================================================================
# 5. A refused out-of-allow-list cell; 6. a refused delta mismatch
# ===========================================================================

def test_a_cell_outside_the_allowed_set_is_refused(tmp_path):
    # planted fault: the survivor's curated status flipped by the build
    canon = _canon()
    plan = safe_merge.plan_merge(canon, **_spec())
    result, _, _ = safe_merge.build_merge(canon, plan)
    assert safe_merge.verify_merge(canon, result, plan, DELTAS) == []
    N = result["nodes_v2.csv"]
    N[1][HDR["nodes_v2.csv"].index("status")] = "inactive"
    errs = safe_merge.verify_merge(canon, result, plan, DELTAS)
    assert any("O1.status" in e and "allowed set" in e for e in errs), errs
    # and a third-party row edited where the merge has no business
    result, _, _ = safe_merge.build_merge(canon, plan)
    result["documents_v2.csv"][1][HDR["documents_v2.csv"].index("name")] = "renamed"
    errs = safe_merge.verify_merge(canon, result, plan, DELTAS)
    assert any("S1.name" in e for e in errs), errs


def _set(result, f, rid, col, val):
    r = result[f][ids(result[f]).index(rid) + 1]
    r[HDR[f].index(col)] = val


@pytest.mark.parametrize("fault, needle", [
    (lambda r: r["nodes_v2.csv"].__setitem__(slice(2, 4), r["nodes_v2.csv"][3:1:-1]), "not preserved in order"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "notes",
                    cell(r["nodes_v2.csv"], "O1", "notes").replace(" " + PROV["O3"], "")), "provenance"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "notes",
                    cell(r["nodes_v2.csv"], "O1", "notes") + " " + PROV["O2"]), "provenance"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "notes",
                    cell(r["nodes_v2.csv"], "O1", "notes") + " [MERGED 2026-10-04: absorbed O2 twice]"),
     "new provenance segments"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "notes",
                    cell(r["nodes_v2.csv"], "O1", "notes").replace("Acme parent", "Acme")), "append-only"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "alias", "Acme UK|Acme Holdings"), "dropped a prior token"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "topics", "defense|uk|finance|invented"), "from nowhere"),
    (lambda r: _set(r, "edges_v2.csv", "E1", "tier", "tentative"), "maximum"),
    (lambda r: _set(r, "edges_v2.csv", "E1", "source_ids", "S1"), "union of the pair"),
    (lambda r: _set(r, "edges_v2.csv", "E6", "notes", "Board seat; O2 affiliate"), "residual"),
    (lambda r: _set(r, "edges_v2.csv", "E6", "notes", "Board seat; O4 affiliate"), "not the remap"),
    (lambda r: _set(r, "edges_v2_leaf.csv", "E5", "source", "O3"), "residual"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "subtype_legacy", "fund"), "not a value the plan fills"),
    # the survivor cell reads as UNCHANGED, but the fold never happened
    (lambda r: _set(r, "edges_v2.csv", "E1", "tier", "lead"), "maximum"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "subtype_legacy", ""), "the plan fills"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "topics", "defense"), "missing victim token"),
    (lambda r: _set(r, "nodes_v2.csv", "O1", "alias", "Acme|Acme UK"), "added value"),
])
def test_every_assertion_bites_on_a_planted_fault(fault, needle):
    canon = _canon()
    plan = safe_merge.plan_merge(canon, **_spec())
    result, _, _ = safe_merge.build_merge(canon, plan)
    fault(result)
    errs = safe_merge.verify_merge(canon, result, plan, DELTAS)
    assert any(needle in e for e in errs), errs


def test_a_delta_mismatch_is_refused_before_any_write(tmp_path):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    before = _bytes(cd)
    with pytest.raises(safe_merge.SafeMergeRefused, match="delta"):
        _run(tmp_path, apply=True, expected_deltas=dict(DELTAS, **{"nodes_v2.csv": -1}))
    assert _bytes(cd) == before
    assert not list(cd.glob("*.bak.test"))


def test_expected_deltas_must_name_all_five_files(tmp_path):
    d = dict(DELTAS)
    d.pop("deals_v2.csv")
    with pytest.raises(safe_merge.SafeMergeRefused, match="deals_v2.csv"):
        _run(tmp_path, expected_deltas=d)


def test_a_touched_edge_duplicate_without_an_edge_survivor_is_refused(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="duplicate"):
        _run(tmp_path, edges={}, provenance={k: v for k, v in PROV.items() if k != "E2"},
             expect={"O2": {"leiCode": LEI}}, expected_deltas=dict(DELTAS, **{"edges_v2.csv": 0}))


def test_a_new_touched_self_loop_is_refused(tmp_path):
    canon = _canon()
    canon["edges_v2.csv"].append(row("edges_v2.csv", edge_id="E8", source="O2", target="O1",
                                     relationship_canonical="OWNS", tier="lead", confidence_score="0.5",
                                     source_ids="S1"))
    with pytest.raises(safe_merge.SafeMergeRefused, match="self-loop"):
        _run(tmp_path, canon=canon)


@pytest.mark.parametrize("over, needle", [
    (dict(nodes={"O2": "O1", "O1": "O4"}), "chain"),
    (dict(nodes={"O2": "O7", "O3": "O1"}), "schema"),
    (dict(nodes={"O2": "O1", "O3": "O1", "O99": "O1"}), "not in canon"),
    (dict(provenance={k: v for k, v in PROV.items() if k != "O3"}), "provenance"),
    (dict(provenance=dict(PROV, O3="[MERGED 2026-10-04: absorbed something else]")), "provenance"),
    (dict(provenance=dict(PROV, E2=PROV["O3"].replace("O3", "E2"))), "[DEDUP"),
    (dict(edges={"E2": "E5"}), "same file"),
    (dict(expect={"O2": {"leiCode": "OTHER"}}), "adjudicated"),
    (dict(add_rows={"documents_v2.csv": [row("documents_v2.csv", id="S1", name="dup", type="Document",
                                            doc_type="web_page", tier="corroborated")]}), "already in canon"),
])
def test_bad_plans_refuse_closed(tmp_path, over, needle):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    before = _bytes(cd)
    with pytest.raises(safe_merge.SafeMergeRefused) as ei:
        _run(tmp_path, apply=True, **over)
    assert needle in str(ei.value)
    assert _bytes(cd) == before


# ===========================================================================
# 7. CRLF preserved byte-for-byte
# ===========================================================================

def test_untouched_rows_keep_their_exact_bytes_and_the_file_stays_crlf(tmp_path):
    canon = _canon()
    # a cell csv must quote: comma, a doubled quote, an embedded LF, and non-ASCII (Cyrillic, U+010D)
    canon["nodes_v2.csv"][8][HDR["nodes_v2.csv"].index("notes")] = (       # P1, untouched by the merge
        'Roe, J. "Jr."\nsecond line АЛЬФА č')
    cd = tmp_path / "canon"
    _write_canon(cd, canon)
    before = _bytes(cd)
    _run(tmp_path, apply=True)
    after = _bytes(cd)
    untouched = {"nodes_v2.csv": (b"O7,", b"P1,"), "documents_v2.csv": (b"S1,",)}
    for n, prefixes in untouched.items():
        recs = [r for r in before[n].split(b"\r\n") if r.startswith(prefixes)]
        assert len(recs) == len(prefixes)
        for rec in recs:
            assert rec in after[n].split(b"\r\n"), rec[:40]
    assert "АЛЬФА".encode("utf-8") in after["nodes_v2.csv"]
    for n in safe_merge.FILES:
        # every record terminator is CRLF: no bare LF outside the one quoted cell
        assert after[n].endswith(b"\r\n")
        assert after[n].replace(b"\r\n", b"").count(b"\n") == (1 if n == "nodes_v2.csv" else 0)
    assert after["deals_v2.csv"] != before["deals_v2.csv"]   # D1 remapped
    # the .bak restores byte-identical
    for n in safe_merge.FILES:
        bak = cd / (n + ".bak.test")
        if bak.exists():
            safe_apply.revert(cd / n, ".bak.test")
    assert _bytes(cd) == before


def test_a_file_that_does_not_round_trip_is_refused(tmp_path):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    p = cd / "edges_v2.csv"
    p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n"))      # an LF-only file would be rewritten whole
    before = _bytes(cd)
    with pytest.raises(safe_merge.SafeMergeRefused, match="round-trip"):
        _run(tmp_path, apply=True)
    assert _bytes(cd) == before


# ===========================================================================
# 8. The receipt: commit_canon's validator accepts it unchanged
# ===========================================================================

def _commit_canon():
    spec = importlib.util.spec_from_file_location("commit_canon_sm", ROOT / "tools" / "commit_canon.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_receipt_is_accepted_by_commit_canons_validator(tmp_path):
    rp = tmp_path / "receipt.json"
    res = _run(tmp_path, apply=True, receipt_path=rp, job_id="T-RECEIPT")
    cd = tmp_path / "canon"
    cc = _commit_canon()
    receipt = cc._load_receipt(rp)
    assert receipt["applied"] is True and receipt["gate"] == "GREEN" and receipt["job_id"] == "T-RECEIPT"
    staged = ["data/%s" % n for n in safe_merge.FILES if (cd / (n + ".bak.test")).exists()]
    assert set(staged) == {"data/nodes_v2.csv", "data/edges_v2.csv", "data/edges_v2_leaf.csv",
                           "data/documents_v2.csv", "data/deals_v2.csv"}

    def sha_of(p):
        return hashlib.sha256((cd / p.split("/")[-1]).read_bytes()).hexdigest()
    ok, why = cc.commit_guard.receipt_ok(receipt, staged, sha_of)
    assert ok, why
    f = receipt["files"]["nodes_v2.csv"]
    assert (f["rows_before"], f["rows_after"], f["delta"]) == (9, 7, -2)
    assert receipt["files"]["documents_v2.csv"]["delta"] == 1
    assert f["sha256_after"] == res.staged_sha256["nodes_v2.csv"]          # applied bytes == staged bytes
    assert receipt["mode"] == "merge" and receipt["merge"]["nodes"] == {"O2": "O1", "O3": "O1"}
    # TOCTOU: any edit after the gated apply mismatches at the boundary
    (cd / "nodes_v2.csv").write_bytes((cd / "nodes_v2.csv").read_bytes() + b"x\r\n")
    ok, why = commit_guard.receipt_ok(receipt, staged, sha_of)
    assert not ok and "changed after the gated apply" in why


def test_no_write_and_no_receipt_on_check(tmp_path):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    before = _bytes(cd)
    rp = tmp_path / "receipt.json"
    res = _run(tmp_path, apply=False, receipt_path=rp)
    assert res.ok and res.gate_green and res.applied is False
    assert _bytes(cd) == before and not rp.exists() and not list(cd.glob("*.bak*"))
    assert set(res.staged_sha256) == set(safe_merge.FILES)
    assert res.report["dropped"] == {"nodes_v2.csv": ["O2", "O3"], "edges_v2.csv": ["E2"]}
    assert res.report["added"] == {"documents_v2.csv": ["S3"]}
    # rewired SURVIVING edges only (E2 was rewired too, then absorbed into E1)
    assert res.report["touched_edges"] == {"edges_v2.csv": ["E3"], "edges_v2_leaf.csv": ["E5"]}


# ===========================================================================
# The apply leg's other locks: staged hash, kickoff digest, branch scan, .bak, on-disk re-assert
# ===========================================================================

def test_apply_refuses_unless_byte_identical_to_what_check_staged(tmp_path):
    chk = _run(tmp_path, apply=False)
    man = tmp_path / "STAGED_SHA256.txt"
    safe_merge.write_manifest(man, chk.staged_sha256)
    assert safe_merge.read_manifest(man) == chk.staged_sha256
    cd = tmp_path / "canon"
    # canon moves between check and apply (another lane annotates S1)
    S = safe_apply.read_rows(cd / "documents_v2.csv")
    S[1][HDR["documents_v2.csv"].index("notes")] = "annotated later"
    safe_apply.write_rows(cd / "documents_v2.csv", S)
    before = _bytes(cd)
    with pytest.raises(safe_merge.SafeMergeRefused, match="staged"):
        _run(tmp_path, apply=True, staged_sha256=man, stage_dir=tmp_path / "stage_apply")
    assert _bytes(cd) == before


def test_apply_with_a_matching_staged_manifest_writes(tmp_path):
    chk = _run(tmp_path, apply=False)
    res = _run(tmp_path, apply=True, staged_sha256=dict(chk.staged_sha256), stage_dir=tmp_path / "stage_apply")
    assert res.applied
    cd = tmp_path / "canon"
    for n in safe_merge.FILES:
        assert hashlib.sha256((cd / n).read_bytes()).hexdigest() == chk.staged_sha256[n]


def test_an_unsigned_kickoff_refuses_before_anything_stages(tmp_path):
    k = tmp_path / "Kickoff.md"
    k.write_text("# Kickoff\n\n## Expected-delta assertions\n\nnodes -2\n", encoding="utf-8")
    with pytest.raises(safe_merge.SafeMergeRefused, match="contract digest"):
        _run(tmp_path, apply=True, kickoff=k)
    assert not (tmp_path / "stage").exists()
    signed, _ = contract_digest.sign_text(k.read_text(encoding="utf-8"))
    k.write_text(signed, encoding="utf-8")
    assert _run(tmp_path, apply=True, kickoff=k).applied


def test_new_ids_are_branch_scanned_and_a_collision_refuses(tmp_path):
    seen = {}

    def scan(new_ids, cwd):
        seen.update(new_ids)
        return {"claude/other-lane": {"documents_v2.csv": ["S3"]}}
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    before = _bytes(cd)
    with pytest.raises(safe_merge.SafeMergeRefused, match="point-of-harm"):
        _run(tmp_path, apply=True, branch_scan=scan)
    assert seen == {"documents_v2.csv": {"S3"}}          # only minted ids; victims are never "new"
    assert _bytes(cd) == before


def test_an_existing_bak_is_never_overwritten(tmp_path):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    (cd / "nodes_v2.csv.bak.test").write_bytes(b"an earlier run's backup")
    with pytest.raises(safe_merge.SafeMergeRefused, match="bak"):
        _run(tmp_path, apply=True)
    assert (cd / "nodes_v2.csv.bak.test").read_bytes() == b"an earlier run's backup"


def test_an_on_disk_mismatch_after_write_reverts_from_the_bak(tmp_path, monkeypatch):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    before = _bytes(cd)
    real = safe_merge.write_rows

    def short_write(path, rows):                     # a writer that loses the last row
        real(path, rows[:-1])
    monkeypatch.setattr(safe_merge, "write_rows", short_write)
    with pytest.raises(safe_merge.SafeMergeRefused, match="ON-DISK"):
        _run(tmp_path, apply=True, receipt_path=tmp_path / "r.json")
    assert _bytes(cd) == before
    assert not (tmp_path / "r.json").exists()


def test_safe_apply_still_writes_the_same_receipt_shape(tmp_path):
    # the receipt and branch-scan code moved into shared helpers; safe_apply's output is unchanged
    cd = tmp_path / "canon"
    frames = _canon()
    _write_canon(cd, frames)
    merged = frames["documents_v2.csv"] + [list(DOC_S3)]
    rp = tmp_path / "r.json"
    safe_apply.safe_apply(canon_dir=cd, merged={"documents_v2.csv": merged},
                          expected_deltas={"documents_v2.csv": 1}, stage_dir=tmp_path / "st",
                          bak_suffix=".bak.t", apply=True, branch_scan=NOOP_SCAN, receipt_path=rp,
                          job_id="T-SA")
    r = json.loads(rp.read_text(encoding="utf-8"))
    assert sorted(r) == ["applied", "bak_suffix", "files", "gate", "job_id", "tier_a_changes", "ts"]
    assert sorted(r["files"]["documents_v2.csv"]) == ["delta", "rows_after", "rows_before", "sha256_after"]


@pytest.mark.parametrize("field,value", [
    ("notes", "DUPLICATE of O90465 (Northmarch Forward Inc); all edges redirect to O90465"),   # C019, O90168
    ("notes", "[MERGED 2026-06-05: redirect -> O90195; confirmed same org via shared EIN]"),        # C021, O90240
    ("name", "CIGIE (duplicate of O90201)"),                                                         # C022, O90239
    ("status", "redirect"),
])
def test_a_victim_that_is_already_a_tombstone_is_refused(field, value):
    """A resolved duplicate (a tombstone) carries its survivor's id in its name or notes, so a name clusterer
    can offer it as a fresh merge. Merging a tombstone again overrides the preserved status and writes a second,
    contradictory [MERGED] trail, so the plan refuses it. An inactive
    status alone is a real company's state, not a tombstone, and passes."""
    canon = _canon()
    idx = [r[0] for r in canon["nodes_v2.csv"]].index("O3")
    canon["nodes_v2.csv"][idx][HDR["nodes_v2.csv"].index(field)] = value
    with pytest.raises(safe_merge.SafeMergeRefused, match="already a tombstone"):
        safe_merge.plan_merge(canon, **_spec())


def test_an_inactive_company_is_not_a_tombstone():
    canon = _canon()
    idx = [r[0] for r in canon["nodes_v2.csv"]].index("O3")
    canon["nodes_v2.csv"][idx][HDR["nodes_v2.csv"].index("status")] = "inactive"
    safe_merge.plan_merge(canon, **_spec())


# ===========================================================================
# 7. The in-place update route
# ===========================================================================
# An `update` plan, {edge_id: {column: (before, after)}}, changes cells of an edge where it stands.
# notes are append-only; every other column's `before` must equal the live cell. The fixtures are the
# invented canon above: E6 is P1 -> O4 HELD_POSITION_AT with notes "Board seat; O2 affiliate".

E6_NOTES = "Board seat; O2 affiliate"
RETYPE = "[RETYPE 2026-11-29: src=S1] the seat is a directorship"
ZERO = {n: 0 for n in safe_merge.FILES}


def _upd(**over):
    s = dict(relationship_canonical=("HELD_POSITION_AT", "DIRECTOR_OF"),
             notes=(E6_NOTES, E6_NOTES + " " + RETYPE))
    s.update(over)
    return {"E6": s}


def _run_update(tmp_path, update, apply=False, **over):
    kw = dict(nodes={}, edges={}, provenance={}, fill={}, do_not_carry={}, union_add={}, add_rows={},
              expect={}, expected_deltas=dict(ZERO), update=update)
    kw.update(over)
    return _run(tmp_path, apply=apply, **kw)


def test_update_changes_the_planned_cells_in_place(tmp_path):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    before = _bytes(cd)
    rp = tmp_path / "receipt.json"
    res = _run_update(tmp_path, _upd(), apply=True, receipt_path=rp, job_id="T-UPDATE")
    assert res.ok and res.gate_green and res.applied
    E = safe_apply.read_rows(cd / "edges_v2.csv")
    assert ids(E) == ["E1", "E2", "E3", "E6"]                              # no row moved
    assert cell(E, "E6", "relationship_canonical") == "DIRECTOR_OF"
    assert cell(E, "E6", "notes") == E6_NOTES + " " + RETYPE
    assert cell(E, "E6", "tier") == "lead" and cell(E, "E6", "source_ids") == "S1"
    assert sorted((c[1], c[2]) for c in res.changes) == [("E6", "notes"), ("E6", "relationship_canonical")]
    # only the changed file gets a .bak, byte-exact; the others are untouched
    assert (cd / "edges_v2.csv.bak.test").read_bytes() == before["edges_v2.csv"]
    for n in safe_merge.FILES:
        if n != "edges_v2.csv":
            assert not (cd / (n + ".bak.test")).exists() and (cd / n).read_bytes() == before[n]
    r = json.loads(rp.read_text(encoding="utf-8"))
    assert r["mode"] == "update"
    assert r["update"] == {"E6": {"relationship_canonical": ["HELD_POSITION_AT", "DIRECTOR_OF"],
                                  "notes": [E6_NOTES, E6_NOTES + " " + RETYPE]}}
    cc = _commit_canon()

    def sha_of(p):
        return hashlib.sha256((cd / p.split("/")[-1]).read_bytes()).hexdigest()
    ok, why = cc.commit_guard.receipt_ok(cc._load_receipt(rp), ["data/edges_v2.csv"], sha_of)
    assert ok, why


def test_update_check_leg_writes_nothing_and_its_manifest_binds_the_apply(tmp_path):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    before = _bytes(cd)
    chk = _run_update(tmp_path, _upd())
    assert chk.ok and chk.applied is False and _bytes(cd) == before
    safe_merge.write_manifest(tmp_path / "manifest.txt", chk.staged_sha256)
    res = _run_update(tmp_path, _upd(), apply=True, staged_sha256=tmp_path / "manifest.txt")
    assert res.applied


def test_update_refuses_when_canon_moved_since_the_check(tmp_path):
    cd = tmp_path / "canon"
    _write_canon(cd, _canon())
    chk = _run_update(tmp_path, _upd())
    canon = _canon()
    canon["edges_v2.csv"][1][HDR["edges_v2.csv"].index("notes")] = "278e Part 4, revised"
    _write_canon(cd, canon)
    with pytest.raises(safe_merge.SafeMergeRefused, match="differs from what the check staged"):
        _run_update(tmp_path, _upd(), apply=True, staged_sha256=chk.staged_sha256)


def test_update_refuses_a_before_that_is_not_the_live_cell(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="before"):
        _run_update(tmp_path, _upd(relationship_canonical=("OWNS", "DIRECTOR_OF")))
    assert not (tmp_path / "canon" / "edges_v2.csv.bak.test").exists()


def test_update_refuses_a_notes_overwrite(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="append-only"):
        _run_update(tmp_path, _upd(notes=(E6_NOTES, RETYPE)))


def test_update_refuses_a_notes_before_that_is_not_the_live_cell(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="before"):
        _run_update(tmp_path, _upd(notes=("Board seat", "Board seat " + RETYPE)))


def test_update_refuses_an_unknown_edge_id(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="E90999 is not in canon"):
        _run_update(tmp_path, {"E90999": {"relationship_canonical": ("HELD_POSITION_AT", "DIRECTOR_OF")}})


def test_update_refuses_a_row_id_that_is_not_an_edge(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="O4 is not in canon"):
        _run_update(tmp_path, {"O4": {"status": ("active", "inactive")}})


def test_update_refuses_a_column_outside_the_edge_schema(tmp_path):
    # amountUsd is a core column the leaf file does not carry; "colour" is in neither
    with pytest.raises(safe_merge.SafeMergeRefused, match="colour.*not a column of edges_v2.csv"):
        _run_update(tmp_path, {"E6": {"colour": ("", "red")}})
    with pytest.raises(safe_merge.SafeMergeRefused, match="amountUsd.*not a column of edges_v2_leaf.csv"):
        _run_update(tmp_path, {"E5": {"amountUsd": ("", "100")}})


def test_update_refuses_the_id_column_and_a_no_op(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="edge_id"):
        _run_update(tmp_path, {"E6": {"edge_id": ("E6", "E60")}})
    with pytest.raises(safe_merge.SafeMergeRefused, match="no change"):
        _run_update(tmp_path, {"E6": {"tier": ("lead", "lead")}})


def test_update_refuses_a_malformed_pair(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="before, after"):
        _run_update(tmp_path, {"E6": {"tier": "corroborated"}})


def test_update_refuses_an_edge_the_merge_plan_also_folds(tmp_path):
    # E2 is a dedup victim and E1 its survivor in the default merge plan; an update on either is refused
    with pytest.raises(safe_merge.SafeMergeRefused, match="also in the merge plan"):
        _run(tmp_path, update={"E1": {"tier": ("lead", "tentative")}})


def test_update_alongside_a_merge_keeps_the_remap(tmp_path):
    # E3 is O2 -> O4 OWNS; the merge rewires O2 to O1, and the update retypes E3's tier in the same run
    res = _run(tmp_path, apply=True, update={"E3": {"tier": ("tentative", "corroborated"),
                                                    "notes": ("O2 stake", "O2 stake " + RETYPE)}})
    assert res.applied
    E = safe_apply.read_rows(tmp_path / "canon" / "edges_v2.csv")
    assert cell(E, "E3", "source") == "O1" and cell(E, "E3", "tier") == "corroborated"
    assert cell(E, "E3", "notes") == "O1 stake " + RETYPE                  # the update's notes, remapped


def test_update_refuses_a_gate_red_after(tmp_path):
    # a verb outside the vocabulary turns the staged result RED at gate check #7
    with pytest.raises(safe_merge.SafeMergeRefused, match="gate.py-RED"):
        _run_update(tmp_path, {"E6": {"relationship_canonical": ("HELD_POSITION_AT", "NOT_A_VERB")}})


def test_verify_catches_an_unplanned_cell_on_an_updated_edge():
    # planted fault: a build that also moved E6's tier must not pass verify_merge
    canon = _canon()
    plan = safe_merge.plan_merge(canon, update=_upd())
    result, _, _ = safe_merge.build_merge(canon, plan)
    E = result["edges_v2.csv"]
    E[ids(E).index("E6") + 1][HDR["edges_v2.csv"].index("tier")] = "ground_truth"
    errs = safe_merge.verify_merge(canon, result, plan, ZERO)
    assert any("E6.tier changed outside the allowed set" in e for e in errs), errs


def test_verify_catches_an_update_that_never_landed():
    canon = _canon()
    plan = safe_merge.plan_merge(canon, update=_upd())
    result, _, _ = safe_merge.build_merge(canon, plan)
    E = result["edges_v2.csv"]
    E[ids(E).index("E6") + 1][HDR["edges_v2.csv"].index("relationship_canonical")] = "HELD_POSITION_AT"
    errs = safe_merge.verify_merge(canon, result, plan, ZERO)
    assert any("E6.relationship_canonical" in e and "DIRECTOR_OF" in e for e in errs), errs


def test_update_refuses_a_verb_change_that_duplicates_an_edge(tmp_path):
    # A verb change counts as touching the edge, so a verb-only update cannot land
    # P1 -> O4 DIRECTOR_OF twice.
    canon = _canon()
    canon["edges_v2.csv"].append(row("edges_v2.csv", edge_id="E8", source="P1", target="O4",
                                     relationship_canonical="DIRECTOR_OF", tier="lead",
                                     confidence_score="0.4", source_ids="S1"))
    with pytest.raises(safe_merge.SafeMergeRefused, match="duplicate"):
        _run_update(tmp_path, {"E6": {"relationship_canonical": ("HELD_POSITION_AT", "DIRECTOR_OF")}},
                    canon=canon)


# two more refusals

@pytest.mark.parametrize("col,pair", [("source", ("P1", "O3")), ("target", ("O4", "O1"))])
def test_update_refuses_an_endpoint_move(tmp_path, col, pair):
    # an endpoint move is a rewire: it runs through the merge plan's survivor map, as fill already holds
    with pytest.raises(safe_merge.SafeMergeRefused, match="endpoint"):
        _run_update(tmp_path, {"E6": {col: pair}})
    assert not (tmp_path / "stage").exists()


def test_update_may_still_change_source_ids(tmp_path):
    res = _run_update(tmp_path, {"E6": {"source_ids": ("S1", "S1;S2")}}, apply=True)
    assert res.applied
    E = safe_apply.read_rows(tmp_path / "canon" / "edges_v2.csv")
    assert cell(E, "E6", "source_ids") == "S1;S2" and cell(E, "E6", "source") == "P1"


def test_update_refuses_a_plan_that_names_no_edge(tmp_path):
    with pytest.raises(safe_merge.SafeMergeRefused, match="names no edge"):
        _run_update(tmp_path, {})
    with pytest.raises(safe_merge.SafeMergeRefused, match="names no edge"):
        safe_merge.plan_merge(_canon(), update={})


# ===========================================================================
# 9. attr_provenance rides the fold
#
# Since an earlier job every filled attribute cell carries an attr_provenance entry. A merge's fill
# copies a victim's value into the survivor's empty cell and drops the victim row, so the fold carries
# the victim's entries for each cell it fills: the entry that credits the value, and any `conflicting`
# entry the victim holds for that column. A cell the survivor already holds, a column the plan does not
# fill, and a "set" fill (a normalized value, a new write that names its own source) carry nothing.
# ===========================================================================

AP = "attr_provenance"
AP_O1 = "taxNumber tie=tagged job=SEED date=2026-01-01 src=S1"
AP_O2_J = "jurisdiction tie=tagged job=GLEIF date=2026-06-05 src=S1"
AP_O2 = "; ".join(["leiCode tie=tagged job=GLEIF date=2026-06-05 src=S1", AP_O2_J,
                   "legalForm tie=sole_source job=JOB-VMGCML-B date=2026-12-07 src=S1"])
AP_O3_J = "jurisdiction tie=sole_source job=JOB-VMGCML-B date=2026-12-07 src=S2"
AP_O3_JC = "jurisdiction:US-DE tie=conflicting job=JOB-VMGCML-B date=2026-12-07 src=S1"
AP_O3_I = "incorporationDate tie=unattributed job=JOB-VMGCML-B date=2026-12-07 candidates=S1,S2"
AP_O3_A = "address tie=read job=ADDR-READ date=2026-12-07 src=S2"
AP_O3_T = "taxNumber tie=sole_source job=JOB-VMGCML-B date=2026-12-07 src=S2"
AP_O3 = "; ".join([AP_O3_J, AP_O3_A, AP_O3_JC, AP_O3_T, AP_O3_I])
FILL_ATTR = {"O3": ["subtype_legacy", "jurisdiction", "incorporationDate", "taxNumber"]}
# what O1 holds after the fold: its own entry, then O3's entries for the two cells the fold filled, in
# the order O3's cell lists them. taxNumber is O1's already (the fill is skipped); address is not filled.
AP_O1_AFTER = "; ".join([AP_O1, AP_O3_J, AP_O3_JC, AP_O3_I])


def _attr_canon(o1=AP_O1, o2=AP_O2, o3=AP_O3):
    canon = _canon()
    N = canon["nodes_v2.csv"]
    N[0] = list(N[0]) + [AP]                       # a new list: HDR stays the fixture's 40 columns
    for r in N[1:]:
        r.append({"O1": o1, "O2": o2, "O3": o3}.get(r[0], ""))
    h = N[0]
    o3r = N[ids(N).index("O3") + 1]
    for col, val in (("jurisdiction", "US-VA"), ("incorporationDate", "2001-02-03"),
                     ("address", "1 Main St, Fairfax"), ("taxNumber", "99-9999999")):
        o3r[h.index(col)] = val
    return canon


def _put(result, f, rid, col, val):
    rows = result[f]
    rows[ids(rows).index(rid) + 1][rows[0].index(col)] = val


def _text(rows):
    return safe_merge.serialize(rows).decode("utf-8")


def test_the_fold_carries_the_victims_entries_for_each_cell_it_fills(tmp_path):
    canon = _attr_canon()
    res = _run(tmp_path, canon=canon, apply=True, fill=dict(FILL_ATTR))
    assert res.applied
    N = safe_apply.read_rows(tmp_path / "canon" / "nodes_v2.csv")
    assert (cell(N, "O1", "jurisdiction"), cell(N, "O1", "incorporationDate")) == ("US-VA", "2001-02-03")
    assert cell(N, "O1", "taxNumber") == "12-3456789"                      # populated: fill skipped
    assert ("nodes_v2.csv", "O1", "taxNumber", "O3") in res.report["fills_skipped"]
    assert cell(N, "O1", AP) == AP_O1_AFTER
    # every covered cell O1 holds has an entry, and the commit boundary's check reads the change as clean
    from wt.checkers import attr_source
    have = {e.column for e in attr_source.parse_attr_provenance(cell(N, "O1", AP))}
    filled = {c for c in attr_source.ATTR_COLUMNS if cell(N, "O1", c)}
    assert filled <= have, filled - have
    assert attr_source.unsourced_cells(_text(canon["nodes_v2.csv"]), _text(N)) == []


def test_entries_for_cells_the_fold_does_not_fill_stay_behind(tmp_path):
    _run(tmp_path, canon=_attr_canon(), apply=True, fill=dict(FILL_ATTR))
    got = cell(safe_apply.read_rows(tmp_path / "canon" / "nodes_v2.csv"), "O1", AP)
    assert AP_O3_A not in got                      # address: O3 holds it, the plan does not fill it
    assert AP_O3_T not in got                      # taxNumber: O1 holds its own value
    assert "leiCode" not in got and AP_O2_J not in got   # O2 fills nothing (do-not-carry)


def test_a_survivor_with_no_entries_takes_the_carried_ones_alone(tmp_path):
    _run(tmp_path, canon=_attr_canon(o1=""), apply=True, fill=dict(FILL_ATTR))
    got = cell(safe_apply.read_rows(tmp_path / "canon" / "nodes_v2.csv"), "O1", AP)
    assert got == "; ".join([AP_O3_J, AP_O3_JC, AP_O3_I])


def test_two_victims_filling_one_column_carry_the_entries_of_the_one_that_filled_it(tmp_path):
    res = _run(tmp_path, canon=_attr_canon(), apply=True,
               do_not_carry={"O2": ["leiCode", "legalForm"]},
               fill={"O2": ["jurisdiction"], "O3": ["jurisdiction"]})
    assert res.applied
    N = safe_apply.read_rows(tmp_path / "canon" / "nodes_v2.csv")
    assert cell(N, "O1", "jurisdiction") == "GB"                           # O2 comes first in the plan
    assert cell(N, "O1", AP) == "; ".join([AP_O1, AP_O2_J])
    assert ("nodes_v2.csv", "O1", "jurisdiction", "O3") in res.report["fills_skipped"]


def test_a_set_fill_carries_no_entry(tmp_path):
    # a normalized value is a new write: its source is the caller's to name, never the victim's entry's
    res = _run(tmp_path, canon=_attr_canon(), apply=True,
               fill={"O3": {"jurisdiction": "US-VA (Virginia)"}})
    assert res.applied
    N = safe_apply.read_rows(tmp_path / "canon" / "nodes_v2.csv")
    assert cell(N, "O1", "jurisdiction") == "US-VA (Virginia)" and cell(N, "O1", AP) == AP_O1


def test_a_filled_cell_whose_victim_holds_no_entry_is_reported(tmp_path):
    o3 = "; ".join([AP_O3_J, AP_O3_A, AP_O3_JC, AP_O3_T])          # no incorporationDate entry
    res = _run(tmp_path, canon=_attr_canon(o3=o3), apply=True, fill=dict(FILL_ATTR))
    assert res.applied
    assert res.report["attr_unentried"] == [("nodes_v2.csv", "O1", "incorporationDate", "O3")]
    got = cell(safe_apply.read_rows(tmp_path / "canon" / "nodes_v2.csv"), "O1", AP)
    assert got == "; ".join([AP_O1, AP_O3_J, AP_O3_JC])


def test_a_file_without_the_column_folds_as_before():
    canon = _canon()                               # the fixture's nodes header ends at id_provenance
    plan = safe_merge.plan_merge(canon, **_spec(fill=dict(FILL_ATTR)))
    result, _, report = safe_merge.build_merge(canon, plan)
    assert safe_merge.verify_merge(canon, result, plan, DELTAS) == []
    assert report["attr_unentried"] == []


@pytest.mark.parametrize("fault", [
    lambda r: _put(r, "nodes_v2.csv", "O1", AP, AP_O1),                          # the carry never happened
    lambda r: _put(r, "nodes_v2.csv", "O1", AP, AP_O1_AFTER + "; " + AP_O3_A),   # an entry for an unfilled cell
    lambda r: _put(r, "nodes_v2.csv", "O1", AP, "; ".join([AP_O3_J, AP_O3_JC, AP_O3_I])),   # O1's own dropped
    lambda r: _put(r, "nodes_v2.csv", "O1", AP, "; ".join([AP_O1, AP_O3_J, AP_O3_I])),      # the conflict lost
])
def test_the_verifier_holds_the_carry(fault):
    canon = _attr_canon()
    plan = safe_merge.plan_merge(canon, **_spec(fill=dict(FILL_ATTR)))
    result, _, _ = safe_merge.build_merge(canon, plan)
    assert safe_merge.verify_merge(canon, result, plan, DELTAS) == []
    fault(result)
    errs = safe_merge.verify_merge(canon, result, plan, DELTAS)
    assert any("the fold carries" in e for e in errs), errs


def test_a_third_party_rows_entries_never_change():
    canon = _attr_canon()
    _put(canon, "nodes_v2.csv", "O4", AP, "address tie=unattributed job=JOB-VMGCML-B date=2026-12-07")
    plan = safe_merge.plan_merge(canon, **_spec(fill=dict(FILL_ATTR)))
    result, _, _ = safe_merge.build_merge(canon, plan)
    _put(result, "nodes_v2.csv", "O4", AP, "")
    errs = safe_merge.verify_merge(canon, result, plan, DELTAS)
    assert any("O4.attr_provenance" in e and "allowed set" in e for e in errs), errs


@pytest.mark.parametrize("over, needle", [
    (dict(fill={"O3": ["subtype_legacy", AP]}), "carried by the fold"),
    (dict(fill={"O3": {AP: "jurisdiction tie=read job=X date=2026-12-07 src=S2"}}), "carried by the fold"),
    (dict(union_cols=("alias", "topics", AP)), "union_cols may not include"),
    (dict(fill=dict(FILL_ATTR)), "O3's attr_provenance does not parse"),
])
def test_attr_provenance_plans_refuse_closed(tmp_path, over, needle):
    o3 = AP_O3 if "union_cols" in over or AP in str(over) else AP_O3 + "; jurisdiction tie=guessed job=X date=2026-12-07"
    with pytest.raises(safe_merge.SafeMergeRefused) as ei:
        safe_merge.plan_merge(_attr_canon(o3=o3), **_spec(**over))
    assert needle in str(ei.value)


def test_a_malformed_entry_on_a_victim_with_no_covered_fill_does_not_block_the_merge():
    canon = _attr_canon(o2=AP_O2 + "; leiCode tie=guessed job=X date=2026-12-07")
    plan = safe_merge.plan_merge(canon, **_spec(fill=dict(FILL_ATTR)))   # O2 fills nothing
    result, _, _ = safe_merge.build_merge(canon, plan)
    assert safe_merge.verify_merge(canon, result, plan, DELTAS) == []


# ---------------------------------------------------------------------------
# with the staged gate's attribute leg: the merge stages over a canon the gate
# reads as a stage of HEAD (head_nodes_baseline stubbed to this fixture's nodes)
# ---------------------------------------------------------------------------

def _head_is_the_fixture(monkeypatch, canon_dir):
    from wt.security import gate
    rows = gate.nodes_rows(gate.load(str(canon_dir))["nodes_v2.csv"])
    monkeypatch.setattr(gate, "head_nodes_baseline", lambda: rows)
    monkeypatch.setattr(gate, "head_baseline", lambda: None)
    monkeypatch.setattr(gate, "live_baseline", lambda: None)


def test_a_carried_fill_passes_the_staged_gates_attribute_leg(tmp_path, monkeypatch):
    cd = tmp_path / "canon"
    _write_canon(cd, _attr_canon())
    _head_is_the_fixture(monkeypatch, cd)
    res = _run(tmp_path, fill=dict(FILL_ATTR))
    assert res.ok and res.gate_green


def test_a_set_fill_with_no_named_source_is_refused_at_the_stage(tmp_path, monkeypatch):
    cd = tmp_path / "canon"
    _write_canon(cd, _attr_canon())
    before = _bytes(cd)
    _head_is_the_fixture(monkeypatch, cd)
    with pytest.raises(safe_merge.SafeMergeRefused, match="O1 jurisdiction"):
        _run(tmp_path, apply=True, fill={"O3": {"jurisdiction": "US-VA (Virginia)"}})
    assert _bytes(cd) == before


def test_a_set_fill_whose_merged_line_names_its_source_passes_the_stage(tmp_path, monkeypatch):
    cd = tmp_path / "canon"
    _write_canon(cd, _attr_canon())
    _head_is_the_fixture(monkeypatch, cd)
    prov = dict(PROV, O3="[MERGED 2026-10-04: absorbed O3; ' - Fairfax' is the form's city (S3); "
                         "src=S2; filled=jurisdiction]")
    res = _run(tmp_path, provenance=prov, fill={"O3": {"jurisdiction": "US-VA (Virginia)"}})
    assert res.ok and res.gate_green

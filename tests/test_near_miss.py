"""Contract tests for wt.graph.near_miss (extraction-side near-miss check, the near-miss check Phase 0).

Frozen synthetic fixtures only (the frozen-fixture rule - never live canonical). The check is a
pure function over a candidate list and a nodes DataFrame; the driver test
monkeypatches wt.paths.NODES at a tmp CSV and asserts it stages to work/, never
to canon.
"""
from pathlib import Path

import pandas as pd
import pytest

from wt import paths
from wt.graph import near_miss as nm

NM_COLS = ["id", "name", "schema", "leiCode", "taxNumber",
           "registrationNumber", "external_ids", "alias"]

CANARY_FIXTURE = Path(__file__).parent / "fixtures" / "near_miss_canary.csv"


def _n(nid, name, schema="Organization", **over):
    row = {c: "" for c in NM_COLS}
    row.update(id=nid, name=name, schema=schema)
    row.update(over)
    return row


@pytest.fixture
def nodes():
    rows = [
        _n("O1", "Quillmere Capital Management LP",
           leiCode="DEMO00GRAPH000012931", taxNumber="EIN:00-0000011",
           registrationNumber="CIK:0009900101"),
        _n("O2", "Beta LLC"),
        _n("O3", "Gamma LP"),
        _n("O4", "Apollo Fund II"),
        _n("O5", "Acme Corporation", registrationNumber="CIK:123"),
        _n("O6", "Quillmere GSI AIV LP", registrationNumber="PFID:805-1111111111"),
        _n("O7", "Orion Industries", alias="Orion Labs|Orion Industries Inc"),
        _n("P1", "John Smythe", schema="Person"),
    ]
    return pd.DataFrame(rows, dtype=str)[NM_COLS]


def _run(nodes, candidates):
    return {f.cand_id: f for f in nm.check_candidates(candidates, nodes)}


# ---------- 1. CLEAR: genuinely new, no neighbour ----------

def test_clear_when_no_neighbour(nodes):
    f = _run(nodes, [{"cand_id": "C", "name": "Wholly Unrelated Widgets",
                      "schema": "Organization"}])["C"]
    assert f.disposition == "CLEAR"
    assert f.near_id == ""


# ---------- 2. HOLD: exact distinctive core, likely duplicate ----------

def test_hold_on_core_match(nodes):
    # "management" is a related-vehicle role token, so core is {quillmere,capital}
    # for both -> exact core match -> HOLD (likely duplicate).
    f = _run(nodes, [{"cand_id": "C", "name": "Quillmere Capital Management",
                      "schema": "Organization"}])["C"]
    assert f.disposition == "HOLD"
    assert f.near_id == "O1"
    assert "POSSIBLE_DUPLICATE" in f.note()


# ---------- 3. the dotted-form regression (the Phase 0 win) ----------

def test_dotted_legal_form_is_flagged_not_minted(nodes):
    # The L.L.C./S.A. bug: dotted forms must not slip past matching and mint a
    # duplicate. "Beta L.L.C." must land on "Beta LLC", not CLEAR.
    f = _run(nodes, [{"cand_id": "C", "name": "Beta L.L.C.",
                      "schema": "Organization"}])["C"]
    assert f.disposition == "HOLD"
    assert f.near_id == "O2"


# ---------- 4. HOLD presumed-distinct: LP vs LLC (the form trap) ----------

def test_hold_distinct_on_legal_form_mismatch(nodes):
    f = _run(nodes, [{"cand_id": "C", "name": "Gamma LLC",
                      "schema": "Organization"}])["C"]
    assert f.disposition == "HOLD"
    assert f.near_id == "O3"
    assert "legalform_mismatch" in f.basis


# ---------- 5. HOLD presumed-distinct: numbered siblings (Fund I vs II) ----------

def test_hold_distinct_on_sibling_numeral(nodes):
    f = _run(nodes, [{"cand_id": "C", "name": "Apollo Fund III",
                      "schema": "Organization"}])["C"]
    assert f.disposition == "HOLD"
    assert f.near_id == "O4"
    assert "sibling_numeral" in f.basis


# ---------- 6. LINK: deterministic ID + name agrees ----------

def test_link_on_deterministic_id_with_name_agreement(nodes):
    f = _run(nodes, [{"cand_id": "C", "name": "Acme Corporation",
                      "schema": "Organization", "cik": "123"}])["C"]
    assert f.disposition == "LINK"
    assert f.near_id == "O5"
    assert f.note().startswith("[LINK O5")


def test_link_tolerates_cik_zero_padding(nodes):
    # candidate gives a zero-padded CIK; O5 carries the bare form.
    f = _run(nodes, [{"cand_id": "C", "name": "Acme Corp",
                      "schema": "Organization", "cik": "0000123"}])["C"]
    assert f.disposition == "LINK"
    assert f.near_id == "O5"


# ---------- 7. REVIEW: ID matches but the name disagrees (suspicious) ----------

def test_review_on_id_name_conflict(nodes):
    f = _run(nodes, [{"cand_id": "C", "name": "Zenith Industries",
                      "schema": "Organization", "cik": "123"}])["C"]
    assert f.disposition == "REVIEW"
    assert f.near_id == "O5"
    assert "id_name_conflict" in f.basis


# ---------- 8. Quillmere floor: a new Quillmere-family node never CLEARs ----------

def test_a_new_spine_family_node_is_review_not_clear(nodes, monkeypatch):
    monkeypatch.setattr(nm, "SPINE_FAMILY", frozenset({"quillmere"}))
    # shares only "quillmere" with canon (core distance > 1 to every node) ->
    # would be CLEAR, but the spine floors it at REVIEW.
    f = _run(nodes, [{"cand_id": "C", "name": "Quillmere Frontier Trust",
                      "schema": "Organization"}])["C"]
    assert f.disposition == "REVIEW"
    assert f.basis == "spine_family_new"


def test_quillmere_near_neighbour_is_hold(nodes):
    # exact distinctive core {quillmere,gsi} vs O6 -> HOLD (the C070 case:
    # two distinct GSI AIV vehicles must be held, never auto-collapsed).
    f = _run(nodes, [{"cand_id": "C", "name": "Quillmere GSI AIV LLC",
                      "schema": "Organization"}])["C"]
    assert f.disposition == "HOLD"
    assert f.near_id == "O6"


# ---------- 9. schema isolation: never cross Organization/Person ----------

def test_schema_isolation_blocks_cross_schema_match(nodes):
    # an org named like the person must not match the Person node.
    f = _run(nodes, [{"cand_id": "C", "name": "John Smythe Holdings",
                      "schema": "Organization"}])["C"]
    assert f.disposition == "CLEAR"
    person = _run(nodes, [{"cand_id": "D", "name": "John Smythe",
                           "schema": "Person"}])["D"]
    assert person.disposition == "HOLD"
    assert person.near_id == "P1"


# ---------- 10. alias recall: a candidate matching a node's former name ----------

def test_match_against_node_alias(nodes):
    # "Orion Labs" is an alias of O7; a candidate by that name must be flagged.
    f = _run(nodes, [{"cand_id": "C", "name": "Orion Labs",
                      "schema": "Organization"}])["C"]
    assert f.disposition == "HOLD"
    assert f.near_id == "O7"


# ---------- 11. driver stages a report to work/, writes no canonical ----------

def test_driver_writes_report_to_work_not_canon(tmp_path, monkeypatch):
    nodes_csv = tmp_path / "nodes_v2.csv"
    pd.DataFrame([_n("O2", "Beta LLC")], dtype=str)[NM_COLS].to_csv(
        nodes_csv, index=False, encoding="utf-8")
    cand_csv = tmp_path / "candidates.csv"
    pd.DataFrame([{"cand_id": "C1", "name": "Beta L.L.C.", "schema": "Organization"},
                  {"cand_id": "C2", "name": "Nova Robotics", "schema": "Organization"}]
                 ).to_csv(cand_csv, index=False, encoding="utf-8")
    out_csv = tmp_path / "report.csv"
    before = nodes_csv.read_bytes()

    monkeypatch.setattr(paths, "NODES", nodes_csv)
    rc = nm.main([str(cand_csv), str(out_csv)])

    assert rc == 0
    assert out_csv.exists()
    rep = pd.read_csv(out_csv, dtype=str).fillna("")
    disp = dict(zip(rep["cand_id"], rep["disposition"]))
    assert disp == {"C1": "HOLD", "C2": "CLEAR"}
    # canon untouched
    assert nodes_csv.read_bytes() == before


# ---------- 12. Phase-1 canary: duplicates are flagged; controls stay CLEAR ----------

def _canary_rows():
    return pd.read_csv(CANARY_FIXTURE, dtype=str, encoding="utf-8").fillna("")


def _canary_nodes(rows):
    """Build a frozen synthetic nodes frame from the fixture's true_node columns.

    Each must-NOT-CLEAR row names the real existing node it should land on; the
    controls name none. Synthetic strings only (never live canonical).
    """
    seen, recs = set(), []
    for _, r in rows.iterrows():
        nid = r["true_node_id"].strip()
        if nid and nid not in seen:
            seen.add(nid)
            recs.append(_n(nid, r["true_node_name"].strip(), schema="Organization"))
    return pd.DataFrame(recs, dtype=str)[NM_COLS]


def test_near_miss_canary_no_false_clear_and_controls_stay_clear():
    """The Affinity-ingest canary (the near-miss check Phase 1).

    Two contracts, both must hold:
      - no `expect_not=CLEAR` row is CLEAR  (no false CLEAR:
        acronym/expansion + subset/superset duplicates must be flagged), AND
      - every control (genuinely new) stays CLEAR  (no over-HOLD).
    """
    rows = _canary_rows()
    nodes = _canary_nodes(rows)
    cands = rows[["cand_id", "name", "schema"]].to_dict("records")
    res = {f.cand_id: f for f in nm.check_candidates(cands, nodes)}

    must_not_clear, false_clears, flipped_controls = [], [], []
    for _, r in rows.iterrows():
        f = res[r["cand_id"]]
        if r["expect_not"].strip() == "CLEAR":
            must_not_clear.append(r["cand_id"])
            if f.disposition == "CLEAR":
                false_clears.append((r["cand_id"], r["name"], r["true_node_id"]))
        else:  # control: genuinely new -> must STAY clear
            if f.disposition != "CLEAR":
                flipped_controls.append((r["cand_id"], r["name"], f.disposition,
                                         f.near_id, f.basis))

    assert must_not_clear, "fixture must contain expect_not=CLEAR rows"
    assert not false_clears, f"false-CLEAR (duplicate slipped through): {false_clears}"
    assert not flipped_controls, f"control over-HELD (must stay CLEAR): {flipped_controls}"


# ---------- 13. the ID probe reads its anchors from the taxonomy ----------
# Canon moved its native identifiers into bare FtM-named columns on 2026-06-20 (IDCOLS); the
# cases below carry that encoding. Frozen synthetic rows; every number is synthetic.

NM_COLS_V2 = NM_COLS + ["cikCode", "uniqueEntityId", "wikidataId", "ticker", "vatCode",
                        "cageCode", "giiNumber", "isin", "isinCode", "dunsCode"]


def _n2(nid, name, schema="Organization", **over):
    row = {c: "" for c in NM_COLS_V2}
    row.update(id=nid, name=name, schema=schema)
    row.update(over)
    return row


@pytest.fixture
def nodes_v2():
    rows = [
        _n2("O10", "Quillmere Capital Management LP", cikCode="9900134",
            leiCode="DEMO00GRAPH000012931"),
        _n2("O11", "Bare Registry Holdings", registrationNumber="123456"),
        _n2("O12", "Northmarch Progress LLC", external_ids="INN=0043012346;OGRN=1215000111116"),
        _n2("O13", "Pettibone Construction Group", external_ids="littlesis:entity:428"),
        _n2("O14", "Listed Widgets Inc", ticker="LWI"),
        _n2("O15", "Sam Registrant LLC", uniqueEntityId="X7LUTTEST001"),
        _n2("P10", "Ivan Petrov", schema="Person", external_ids="INN=000100732230"),
        # one CIK on two nodes with two LEIs (the fixture's F12 shape)
        _n2("O16", "Exchange E", cikCode="1679001", leiCode="TEST00ANCHOR00000363"),
        _n2("O17", "Exchange E Global Inc", cikCode="1679001", leiCode="TEST00ANCHOR00000460"),
    ]
    return pd.DataFrame(rows, dtype=str)[NM_COLS_V2]


def test_a_shared_decisive_id_beside_a_disagreeing_one_is_review_not_link(nodes_v2):
    # the CIK and the second node's own LEI: links to the second node, never the first
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Exchange E", "schema": "Organization",
                         "cik": "1679001", "lei": "TEST00ANCHOR00000460"}])["C"]
    assert f.disposition == "LINK"
    assert f.near_id == "O17"
    # the CIK and a third LEI: a conflict on both nodes, so REVIEW, never a LINK
    g = _run(nodes_v2, [{"cand_id": "D", "name": "Exchange E", "schema": "Organization",
                         "cik": "1679001", "lei": "TEST00ANCHOR00000169"}])["D"]
    assert g.disposition == "REVIEW"
    assert g.near_id == "O16"                     # deterministic: the lowest id
    assert g.basis.startswith("id_disagree:lei")


def test_cik_in_its_column_under_an_unrelated_name_is_review(nodes_v2):
    # the probe-5 red case: a candidate carrying a canon node's own CIK (held in cikCode)
    # under an unrelated name was CLEAR; the near-miss check requires REVIEW.
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Zzyzx Unrelated Probe Name",
                         "schema": "Organization", "cik": "0009900134"}])["C"]
    assert f.disposition == "REVIEW"
    assert f.near_id == "O10"
    assert "id_name_conflict" in f.basis


def test_cik_in_its_column_with_an_agreeing_name_links(nodes_v2):
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Quillmere Capital Management",
                         "schema": "Organization", "cik": "9900134"}])["C"]
    assert f.disposition == "LINK"
    assert f.near_id == "O10"


def test_bare_registration_number_is_never_labelled_cik(nodes_v2):
    # O11 carries a bare registrationNumber; a candidate CIK of the same digits is no id hit
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Zzyzx Unrelated Probe Name",
                         "schema": "Organization", "cik": "123456"}])["C"]
    assert f.disposition == "CLEAR"
    g = _run(nodes_v2, [{"cand_id": "D", "name": "Bare Registry Holdings",
                         "schema": "Organization", "cik": "123456"}])["D"]
    assert g.disposition == "HOLD"          # the name, never the number
    assert g.near_id == "O11"


def test_both_delimiters_parse_on_node_and_candidate(nodes_v2):
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Northmarch Progress LLC",
                         "schema": "Organization", "external_ids": "INN:0043012346"}])["C"]
    assert f.disposition == "LINK"
    assert f.near_id == "O12"
    g = _run(nodes_v2, [{"cand_id": "D", "name": "Zzyzx Unrelated Probe Name",
                         "schema": "Organization", "external_ids": "OGRN=1215000111116"}])["D"]
    assert g.disposition == "REVIEW"
    assert g.near_id == "O12"


def test_an_aggregator_id_cannot_link(nodes_v2):
    # LittleSis carries its own resolution (corroboration): a shared id with an
    # agreeing name is HOLD, with a disagreeing name REVIEW, never LINK.
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Pettibone Construction Group",
                         "schema": "Organization", "external_ids": "littlesis:entity:428"}])["C"]
    assert f.disposition == "HOLD"
    assert f.near_id == "O13"
    assert f.basis.startswith("aggregator_id")
    g = _run(nodes_v2, [{"cand_id": "D", "name": "Zzyzx Unrelated Probe Name",
                         "schema": "Organization", "external_ids": "littlesis:entity:428"}])["D"]
    assert g.disposition == "REVIEW"
    assert "id_name_conflict" in g.basis


def test_a_ticker_is_corroboration_not_a_link(nodes_v2):
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Listed Widgets Inc",
                         "schema": "Organization", "ticker": "lwi"}])["C"]
    assert f.disposition == "HOLD"
    assert f.near_id == "O14"


def test_a_uei_column_links_with_an_agreeing_name(nodes_v2):
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Sam Registrant LLC",
                         "schema": "Organization", "uei": "x7luttest001"}])["C"]
    assert f.disposition == "LINK"
    assert f.near_id == "O15"


def test_a_person_inn_links_inside_its_schema(nodes_v2):
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Ivan Petrov", "schema": "Person",
                         "external_ids": "INN=000100732230"}])["C"]
    assert f.disposition == "LINK"
    assert f.near_id == "P10"


def test_link_capable_anchors_come_from_the_taxonomy():
    from wt.graph import anchor_taxonomy as at
    assert nm.LINKABLE == frozenset(a.key for a in at.ANCHORS if at.can_link(a.family, a.key))
    assert "aggregator" not in nm.LINKABLE and "ticker" not in nm.LINKABLE
    assert {"lei", "cik", "tax", "uei", "inn", "ogrn", "reg_company"} <= nm.LINKABLE


# ---------- names in other scripts and letters ----------
# Before the fold, the tokenizer kept only [a-z0-9]: a Cyrillic candidate had an empty
# core and CLEARed against its own Latin node, and "Kılıç" parsed as k and l. A name the
# check cannot read never CLEARs, and a match that exists only across scripts says so.

@pytest.fixture
def nodes_scripts():
    rows = [
        _n("O21", "Alfa LLC"),
        _n("O22", "Kilic Holding"),
        _n("O23", "Boeing Company"),
        _n("P21", "Ivan Petrov", schema="Person"),
    ]
    return pd.DataFrame(rows, dtype=str)[NM_COLS]


def test_a_cyrillic_candidate_is_held_beside_its_latin_node(nodes_scripts):
    f = _run(nodes_scripts, [{"cand_id": "C", "name": "ТОВ «АЛЬФА»",
                              "schema": "Organization"}])["C"]
    assert f.disposition == "HOLD"
    assert f.near_id == "O21"
    assert f.basis.endswith(";cross_script")


def test_a_cyrillic_person_is_held_beside_the_latin_person(nodes_scripts):
    f = _run(nodes_scripts, [{"cand_id": "C", "name": "Иван Петров", "schema": "Person"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "P21")
    assert "cross_script" in f.basis


def test_an_inn_links_a_cyrillic_name_and_says_the_names_agree_only_across_scripts(nodes_v2):
    f = _run(nodes_v2, [{"cand_id": "C", "name": "Иван Петров", "schema": "Person",
                         "external_ids": "INN=000100732230"}])["C"]
    assert (f.disposition, f.near_id) == ("LINK", "P10")
    assert f.basis.endswith(";cross_script")


def test_a_turkish_candidate_is_held_beside_its_ascii_node(nodes_scripts):
    f = _run(nodes_scripts, [{"cand_id": "C", "name": "Kılıç Holding A.Ş.",
                              "schema": "Organization"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "O22")
    assert "cross_script" not in f.basis           # one script, letters folded


def test_lookalike_letters_are_held_and_named(nodes_scripts):
    f = _run(nodes_scripts, [{"cand_id": "C", "name": "ВОЕING Company",
                              "schema": "Organization"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "O23")
    assert "mixed_script" in f.basis


def test_a_mixed_script_name_with_no_neighbour_is_review_not_clear(nodes_scripts):
    f = _run(nodes_scripts, [{"cand_id": "C", "name": "Wіdgets Unlimited",   # Cyrillic і
                              "schema": "Organization"}])["C"]
    assert f.disposition == "REVIEW"
    assert f.basis == "mixed_script:Wіdgets"


def test_a_name_in_a_script_the_fold_cannot_read_is_review_never_clear(nodes_scripts):
    f = _run(nodes_scripts, [{"cand_id": "C", "name": "ธนาคารกรุงเทพ",      # Thai
                              "schema": "Organization"}])["C"]
    assert f.disposition == "REVIEW"
    assert f.basis == "script_unread:thai"


def test_an_ascii_candidate_is_untouched_by_the_script_rules(nodes_scripts):
    f = _run(nodes_scripts, [{"cand_id": "C", "name": "Wholly Unrelated Widgets",
                              "schema": "Organization"}])["C"]
    assert (f.disposition, f.basis) == ("CLEAR", "")
    g = _run(nodes_scripts, [{"cand_id": "D", "name": "Alfa LLC", "schema": "Organization"}])["D"]
    assert (g.disposition, g.basis) == ("HOLD", "core_match")


def test_a_held_match_says_when_part_of_the_name_went_unread():
    nodes = pd.DataFrame([_n("O31", "Lanternfield Technologies"), _n("O32", "Al Rajhi Bank")],
                         dtype=str)[NM_COLS]
    f = _run(nodes, [{"cand_id": "C", "name": "Lanternfield Technologies 灯原技术",
                      "schema": "Organization"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "O31")
    assert f.basis.endswith(";script_unread:cjk")
    g = _run(nodes, [{"cand_id": "D", "name": "Al Rajhi Bank مصرف الراجحي",
                      "schema": "Organization"}])["D"]
    assert (g.disposition, g.near_id) == ("HOLD", "O32")
    assert g.basis.endswith(";script_lossy:arabic")


# ---------- second pass: Arabic and Hebrew without vowels, native-script tokens ----------

@pytest.fixture
def nodes_world():
    rows = [
        _n("P41", "Mohammed bin Salim", schema="Person"),
        _n("O41", "Lanternfield Technologies Co Ltd", alias="灯原技术有限公司"),
        _n("P42", "Mikheil Saakashvili", schema="Person"),
        _n("P43", "Trustee of the Cham Holding", schema="Person", alias="رامي مخلوف"),
    ]
    return pd.DataFrame(rows, dtype=str)[NM_COLS]


def test_an_arabic_name_is_held_beside_its_romanization_by_skeleton(nodes_world):
    f = _run(nodes_world, [{"cand_id": "C", "name": "محمد بن سليم", "schema": "Person"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "P41")
    assert f.basis.startswith("skeleton_match") and "cross_script" in f.basis


def test_a_latin_candidate_meets_a_node_whose_alias_is_arabic(nodes_world):
    f = _run(nodes_world, [{"cand_id": "C", "name": "Rami Makhlouf", "schema": "Person"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "P43")
    assert f.basis.startswith("skeleton_match")


def test_an_arabic_name_with_no_neighbour_is_review_never_clear(nodes_world):
    f = _run(nodes_world, [{"cand_id": "C", "name": "عبد الرحمن العتيبي", "schema": "Person"}])["C"]
    assert (f.disposition, f.basis) == ("REVIEW", "script_lossy:arabic")


def test_a_chinese_name_meets_the_same_chinese_alias(nodes_world):
    f = _run(nodes_world, [{"cand_id": "C", "name": "灯原技术有限公司",
                            "schema": "Organization"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "O41")
    assert "cross_script" not in f.basis


def test_a_chinese_name_with_no_neighbour_stays_review(nodes_world):
    f = _run(nodes_world, [{"cand_id": "C", "name": "中国石油天然气集团",
                            "schema": "Organization"}])["C"]
    assert (f.disposition, f.basis) == ("REVIEW", "script_unread:cjk")


def test_a_georgian_name_is_held_beside_its_latin_node(nodes_world):
    f = _run(nodes_world, [{"cand_id": "C", "name": "მიხეილ სააკაშვილი",
                            "schema": "Person"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "P42")
    assert "cross_script" in f.basis


def test_a_japanese_word_of_kanji_and_kana_is_not_mixed_script(nodes_world):
    f = _run(nodes_world, [{"cand_id": "C", "name": "トヨタ自動車株式会社",
                            "schema": "Organization"}])["C"]
    assert "mixed_script" not in f.basis


def test_a_skeleton_ignores_a_parenthetical_on_the_node_name():
    # Live canon at d2ec6d2 carries "Mohammed bin Salim (MBZ)": the bracket kept the
    # skeleton apart, and only the acronym bridge found the node.
    nodes = pd.DataFrame([_n("P51", "Rami Makhlouf (businessman)", schema="Person")],
                         dtype=str)[NM_COLS]
    f = _run(nodes, [{"cand_id": "C", "name": "رامي مخلوف", "schema": "Person"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "P51")
    assert f.basis.startswith("skeleton_match")


# ---------- every reading, and identifiers with a check digit ----------
# 1. A spelling can meet a Cyrillic name only through fold.variants (е as ye, ж as j, the
#    Kazakh Latin), so the check reads more than the default fold: both sides carry every
#    reading's core.
# 2. The id index takes no identifier that fails its check digit, so a shared mistyped number
#    does not LINK; the anchor taxonomy drops such a value, and so does the index.

@pytest.fixture
def nodes_readings():
    rows = [
        _n("P31", "Токаев", schema="Person"),
        _n("P32", "Элбэгдорж", schema="Person"),
        _n("P33", "Қасым-Жомарт Тоқаев", schema="Person"),
        _n("P34", "Kasym Tokayev", schema="Person"),
    ]
    return pd.DataFrame(rows, dtype=str)[NM_COLS]


@pytest.mark.parametrize("cand,node", [
    ("Tokayev", "P31"), ("Elbegdorj", "P32"), ("Qasym-Jomart Toqaev", "P33"),
])
def test_a_latin_spelling_that_meets_an_alternate_reading_is_held(nodes_readings, cand, node):
    f = _run(nodes_readings, [{"cand_id": "C", "name": cand, "schema": "Person"}])["C"]
    assert f.disposition == "HOLD", f
    assert f.near_id == node
    assert "cross_script" in f.basis


def test_a_cyrillic_candidate_meets_the_latin_node_through_its_alternate_reading(nodes_readings):
    # the default reading (kasym tokaev) is one token off, a REVIEW; the BGN reading is exact
    f = _run(nodes_readings.iloc[[3]], [{"cand_id": "C", "name": "Касым Токаев",
                                         "schema": "Person"}])["C"]
    assert (f.disposition, f.near_id) == ("HOLD", "P34")


@pytest.mark.parametrize("col,good,bad", [
    ("external_ids", "USCC=914403000000000061", "USCC=914403000000000062"),
    ("external_ids", "JCN=1180301018771", "JCN=1180301018772"),
    ("external_ids", "KR_BRN=1248100998", "KR_BRN=1248100997"),
    ("leiCode", "TEST00ANCHOR00000169", "TEST00ANCHOR00000170"),
])
def test_an_identifier_that_fails_its_check_digit_never_links(col, good, bad):
    for value, linked in ((good, True), (bad, False)):
        nodes = pd.DataFrame([_n("O41", "Lanternfield Technologies", **{col: value})], dtype=str)[NM_COLS]
        f = _run(nodes, [{"cand_id": "C", "name": "Lanternfield Technologies",
                          "schema": "Organization", col: value}])["C"]
        assert (f.disposition == "LINK") == linked, (value, f)


# ---------- the same letters with other word breaks (2026-12-29) ----------
# The scan compares sets of words, so two spellings that split a name differently could share no
# word and pass as CLEAR: Fern Vale against Fernvale, Ali Reza against Alireza, a pinyin given name
# written as one word or two.

def _one(cand, node, schema="Organization", cand_ids=None, **node_ids):
    nodes = pd.DataFrame([_n("N1", node, schema=schema, **node_ids)], dtype=str)[NM_COLS]
    return nm.check_candidates([dict(cand_ids or {}, cand_id="C", name=cand, schema=schema)], nodes)[0]


@pytest.mark.parametrize("cand,node,schema", [
    ("Fern Vale Group", "Fernvale Group", "Organization"),
    ("FernVale, Inc.", "Fern Vale Inc", "Organization"),
    ("De Vale", "DeVale", "Organization"),
    ("\u00d6rnek Yap\u0131 San.", "Ornekyapi San", "Organization"),
    ("Ali Reza Sample", "Alireza Sample", "Person"),
    ("Sample Wei Guo", "SAMPLE WEIGUO", "Person"),
    ("Weiguo Sample", "Sample Wei Guo", "Person"),
    ("Marie De Vale", "Marie DeVale", "Person"),
])
def test_the_same_letters_with_other_word_breaks_are_held_in_both_directions(cand, node, schema):
    for a, b in ((cand, node), (node, cand)):
        f = _one(a, b, schema)
        assert (f.disposition, f.near_id, f.basis) == ("HOLD", "N1", "joined_match"), (a, b)


def test_a_name_the_parser_reads_as_numerals_still_meets_itself():
    # Li and Mi are Roman numerals to the parser, and 482 is a number: no core word was left to compare
    for name, schema in (("Li Mi", "Person"), ("482 LLC", "Organization")):
        f = _one(name, name, schema)
        assert (f.disposition, f.basis) == ("HOLD", "joined_match"), name


def test_a_joined_match_says_what_else_differs():
    f = _one("Fern Vale Fund II LP", "Fernvale Fund III LLC")
    assert f.disposition == "HOLD"
    assert f.basis == "joined_match,legalform_mismatch,sibling_numeral"


def test_other_letters_stay_clear_and_an_exact_core_keeps_its_own_basis():
    assert _one("Fern Vale Group", "Ferndale Group").disposition == "CLEAR"
    assert _one("Fern Vale Group", "Fern Vale Group").basis == "core_match"
    nodes = pd.DataFrame([_n("N1", "Fernvale", schema="Person")], dtype=str)[NM_COLS]
    f = nm.check_candidates([{"cand_id": "C", "name": "Fern Vale", "schema": "Organization"}], nodes)[0]
    assert f.disposition == "CLEAR"                # a person and a firm are never matched on a name


def test_a_registry_number_in_other_digits_reaches_its_node():
    wide = "".join(chr(ord(c) + 0xFEE0) for c in "1180301018771")
    f = _one("Fern Vale", "Fern Vale", cand_ids={"registrationNumber": "JCN:" + wide},
             registrationNumber="JCN:1180301018771")
    assert f.disposition == "LINK"
    f = _one("Quarry Hill", "Fern Vale", cand_ids={"registrationNumber": "JCN:" + wide},
             registrationNumber="JCN:1180301018771")
    assert f.disposition == "REVIEW" and f.basis.startswith("id_name_conflict")

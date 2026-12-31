"""Verifier for wt.graph.anchor_taxonomy.

Frozen fixtures only: tests/fixtures/anchor_taxonomy/ and the golden set
tests/fixtures/eval_golden_pairs.csv. The installed-model check reads the committed
docs/ftm_model_reference.md, never a live followthemoney import. Two hard reds run
ahead of any aggregate (the false merge, the false split); every fixture row is then
asserted to its exact grade.
"""
import csv
import re
from pathlib import Path

import pytest

from wt.graph import anchor_taxonomy as at

ROOT = Path(__file__).resolve().parents[1]
FIX = Path(__file__).parent / "fixtures" / "anchor_taxonomy"
GOLDEN = Path(__file__).parent / "fixtures" / "eval_golden_pairs.csv"
FTM_REF = ROOT / "docs" / "ftm_model_reference.md"

# Every scheme key and identifier column canon held at the brief's probe 4 (HEAD 893707cf,
# re-derived at 2f00ccb). Enumerated here so the test never reads canon.
PROBE4_SCHEMES = [
    "PFID", "FARA", "FEC", "CRD", "CH", "SEC#", "CIK_GP", "CIK_TECHMGMT", "CIK_GROUP",
    "FL-DOC", "CRO", "MANAGED_OFFICE", "MANAGED_OFFICE_KY", "KVK", "RCS_VIA_CSSF", "DIFC", "DFSA",
    "LITTLESIS", "INN", "OGRN", "FL-SOS", "LA-SOS", "ANTALYA_TRADE_REGISTRY",
    "NYSDFS_CHARTER", "SENATE_LDA", "MS-SOS", "ZEFIX", "TX_SOS_FILE", "TX_TAXPAYER",
    "EIN", "COURTLISTENER", "CIK",
]
PROBE4_COLUMNS = [
    "leiCode", "cikCode", "taxNumber", "uniqueEntityId", "wikidataId", "ticker",
    "vatCode", "cageCode", "giiNumber", "isin", "isinCode", "dunsCode",
    "registrationNumber", "external_ids", "key_identifier",
]


# ---------- fixture loading ----------

def _rows(name):
    with (FIX / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _meta(s):
    out = {}
    for part in (s or "").split("|"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _obs(r):
    return at.Obs(prop=r["prop"], value=r["value"], scheme=r["scheme"],
                  tie=r["tie"] or at.CANON_COLUMN, as_of=r["as_of"], meta=_meta(r["meta"]))


def _pairs():
    obs = {}
    for r in _rows("observations.csv"):
        obs.setdefault(r["row_id"], {"A": [], "B": []})[r["side"]].append(_obs(r))
    pairs = []
    for p in _rows("pairs.csv"):
        side = obs[p["row_id"]]
        pairs.append((p, side["A"], side["B"]))
    return pairs


PAIRS = _pairs()


def _grade(p, a, b):
    return at.grade(a, b, family=p["family"])


# ---------- the installed model (the committed reference, never an import) ----------

def _model():
    model, cur = {}, None
    for line in FTM_REF.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (\w+)\s*$", line)
        if m:
            cur = m.group(1)
            model[cur] = {}
            continue
        m = re.match(r"^\| `(\w+)` \| (\w+) \|", line)
        if m and cur:
            model[cur][m.group(1)] = m.group(2)
    return model


def test_every_anchor_names_a_property_the_installed_model_has():
    model = _model()
    missing = [(a.schema, a.prop) for a in at.ANCHORS
               if a.prop and a.prop not in model.get(a.schema, {})]
    assert missing == [], f"anchor properties absent from the installed model: {missing}"


def test_every_number_anchor_is_identifier_typed_in_the_installed_model():
    model = _model()
    wrong = [(a.schema, a.prop, model[a.schema][a.prop]) for a in at.ANCHORS
             if a.kind == "identifier" and a.prop and model[a.schema][a.prop] != "identifier"]
    assert wrong == [], f"number anchors not type identifier: {wrong}"


def test_anchors_without_a_property_are_the_ones_the_model_lacks():
    # an id with no FtM property (an aggregator cluster id, a canon key) is recorded as
    # such, never given an invented property
    without = {a.key for a in at.ANCHORS if not a.prop}
    assert without <= set(at.NO_PROPERTY), without


# ---------- encodings: every scheme and column maps once ----------

def test_every_probe4_scheme_maps_to_one_anchor_or_is_unmapped_with_a_reason():
    for s in PROBE4_SCHEMES:
        mapped, unmapped = s in at.SCHEMES, s in at.UNMAPPED
        assert mapped != unmapped, f"{s}: mapped={mapped} unmapped={unmapped}"
        if unmapped:
            assert at.UNMAPPED[s].strip(), f"{s}: unmapped without a reason"
    for c in PROBE4_COLUMNS:
        assert c in at.COLUMNS or c in at.TOKEN_COLUMNS, c


def test_scheme_targets_are_real_anchor_keys():
    keys = {a.key for a in at.ANCHORS}
    for s, k in at.SCHEMES.items():
        assert k in keys, (s, k)
    for c, k in at.COLUMNS.items():
        assert k in keys, (c, k)


def test_parse_token_accepts_both_separators_and_bare_values():
    assert at.parse_token("CIK=0001393001") == ("CIK", "0001393001")
    assert at.parse_token("CIK:1393001") == ("CIK", "1393001")
    assert at.parse_token("INN=0043012346") == ("INN", "0043012346")
    assert at.parse_token("inn:0043012346") == ("INN", "0043012346")
    assert at.parse_token("littlesis:entity:900") == ("LITTLESIS", "entity:900")
    assert at.parse_token("1393001") == ("", "1393001")
    assert at.parse_token("") == ("", "")


def test_one_identifier_parses_to_one_key_from_each_of_its_encodings():
    groups = {}
    for r in _rows("encodings.csv"):
        key = at.normalize(at.Obs(prop=r["prop"], value=r["value"], scheme=r["scheme"]),
                           family=r["family"])
        assert key is not None, r
        groups.setdefault(r["group"], set()).add(key)
    for g, keys in groups.items():
        assert len(keys) == 1, f"{g}: {keys}"


def test_two_encodings_of_one_identifier_grade_same_at_decisive():
    rows = [r for r in _rows("encodings.csv") if r["group"] == "cik"]
    a = [at.Obs(prop=rows[0]["prop"], value=rows[0]["value"], scheme=rows[0]["scheme"])]
    b = [at.Obs(prop=rows[1]["prop"], value=rows[1]["value"], scheme=rows[1]["scheme"])]
    g = at.grade(a, b, family="LegalEntity")
    assert (g.direction, g.strength) == (at.SAME, at.DECISIVE)


# ---------- the rendered doc is the data module ----------

def test_the_doc_is_a_fresh_render_of_the_module():
    assert at.DOC_PATH.read_text(encoding="utf-8") == at.render(), \
        "docs/ER_Anchor_Taxonomy.md differs from render(); run py -3.13 -m wt.graph.anchor_taxonomy --write"


# ---------- the two hard reds, ahead of any aggregate ----------

def test_hard_red_no_false_merge():
    bad = []
    for p, a, b in PAIRS:
        g = _grade(p, a, b)
        labelled_merge = (p["direction"], p["strength"]) == (at.SAME, "decisive")
        if not labelled_merge and (g.direction, g.strength) == (at.SAME, at.DECISIVE):
            bad.append(p["row_id"])
    assert bad == [], f"false merge: {bad}"


def test_hard_red_no_false_split():
    bad = []
    for p, a, b in PAIRS:
        if p["row_id"] in ("F1", "F4"):
            g = _grade(p, a, b)
            if g.direction == at.DISTINCT:
                bad.append(p["row_id"])
        if p["direction"] == at.CONFLICT:
            g = _grade(p, a, b)
            if g.direction == at.SAME:
                bad.append(p["row_id"] + ":conflict-read-as-same")
    assert bad == [], f"false split: {bad}"


# ---------- exact grade per row ----------

@pytest.mark.parametrize("p,a,b", PAIRS, ids=[p["row_id"] for p, _, _ in PAIRS])
def test_fixture_row_grades_exactly(p, a, b):
    g = _grade(p, a, b)
    assert g.direction == p["direction"], g
    assert at.STRENGTH_NAMES[g.strength] == p["strength"], g
    assert "|".join(sorted(set(g.flags))) == p["flags"], g


@pytest.mark.parametrize("p,a,b", PAIRS, ids=[p["row_id"] for p, _, _ in PAIRS])
def test_grade_is_symmetric_and_deterministic(p, a, b):
    g1, g2, g3 = _grade(p, a, b), _grade(p, b, a), _grade(p, a, b)
    assert (g1.direction, g1.strength) == (g2.direction, g2.strength) == (g3.direction, g3.strength)


# ---------- F8: the golden set, graded from its own columns ----------

def _golden_side(r, s):
    obs = [at.Obs(prop="name", value=r[f"node_{s}_name"])]
    if r[f"node_{s}_lei"]:
        obs.append(at.Obs(prop="leiCode", value=r[f"node_{s}_lei"]))
    if r[f"node_{s}_cik"]:
        obs.append(at.Obs(prop="cikCode", value=r[f"node_{s}_cik"]))
    if r[f"node_{s}_ein"]:
        obs.append(at.Obs(prop="taxNumber", value=r[f"node_{s}_ein"], scheme="EIN"))
    if r[f"node_{s}_jurisdiction"]:
        obs.append(at.Obs(prop="jurisdiction", value=r[f"node_{s}_jurisdiction"]))
    if r[f"node_{s}_legal_form"]:
        obs.append(at.Obs(prop="legalForm", value=r[f"node_{s}_legal_form"]))
    return obs


def test_golden_pairs_never_grade_against_their_label():
    with GOLDEN.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) >= 34
    against = []
    for r in rows:
        g = at.grade(_golden_side(r, "a"), _golden_side(r, "b"), family="LegalEntity")
        if r["ground_truth"] == "DISTINCT" and (g.direction, g.strength) == (at.SAME, at.DECISIVE):
            against.append((r["pair_id"], "DISTINCT graded same/decisive"))
        if r["ground_truth"] == "SAME" and g.direction in (at.DISTINCT, at.CONFLICT):
            against.append((r["pair_id"], f"SAME graded {g.direction}"))
    assert against == []


def test_golden_distinct_pairs_with_two_leis_grade_distinct_at_decisive():
    with GOLDEN.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    both = [r for r in rows if r["node_a_lei"] and r["node_b_lei"]
            and r["node_a_lei"] != r["node_b_lei"]]
    assert len(both) >= 10
    for r in both:
        g = at.grade(_golden_side(r, "a"), _golden_side(r, "b"), family="LegalEntity")
        assert (g.direction, g.strength) == (at.DISTINCT, at.DECISIVE), r["pair_id"]


# ---------- validity, ties, the contract ----------

def test_validity_checks_use_the_schemes_own_check_digit():
    assert at.valid("idnumber", "TR", "90000000100")
    assert not at.valid("idnumber", "TR", "90000000101")
    assert at.valid("lei", "", "TEST00ANCHOR00000169")
    assert not at.valid("lei", "", "TEST00ANCHOR00000170")
    assert at.valid("inn", "", "0043012346") and not at.valid("inn", "", "5043012346")
    assert at.valid("ogrn", "", "1215000111116") and not at.valid("ogrn", "", "1215000111117")
    assert at.valid("cik", "", "1393001") and not at.valid("cik", "", "13A")


def test_tie_ceilings_are_the_ratified_vocabulary():
    assert at.TIES["issuer_lookup"] == at.DECISIVE
    assert at.TIES["printed_every"] == at.DECISIVE
    assert at.TIES["printed_majority"] == at.DECISIVE
    assert at.TIES["printed_minority"] == at.NOTHING
    assert at.TIES["printed_two_names"] == at.NOTHING
    assert at.TIES["printed_once"] == at.CORROBORATION
    assert at.TIES["aggregator"] == at.CORROBORATION
    assert at.TIES["name_search"] == at.LEAD
    assert at.TIES["notes"] == at.NOTHING
    assert at.TIES[at.CANON_COLUMN] == at.DECISIVE
    assert at.MAJORITY_MIN == 2


def test_the_grade_carries_no_merge_decision():
    g = at.grade([at.Obs(prop="leiCode", value="TEST00ANCHOR00000169")],
                 [at.Obs(prop="leiCode", value="TEST00ANCHOR00000169")], family="LegalEntity")
    assert set(g.__dataclass_fields__) == {"direction", "strength", "anchors", "flags"}
    assert g.direction in (at.SAME, at.DISTINCT, at.NONE, at.CONFLICT)


def test_an_unknown_tie_or_family_is_refused():
    with pytest.raises(ValueError):
        at.grade([at.Obs(prop="name", value="x", tie="guess")], [], family="LegalEntity")
    with pytest.raises(ValueError):
        at.grade([], [], family="Widget")


def test_decisive_anchors_per_family_are_the_ratified_set():
    def decisive(fam):
        return {a.key for a in at.anchors_for(fam) if a.agree == at.DECISIVE}
    assert decisive("Person") >= {"idnumber", "inn", "ssn", "tax", "passport"}
    assert decisive("LegalEntity") >= {"lei", "cik", "tax", "inn", "ogrn", "vat", "uei", "reg_company"}
    assert "ticker" not in decisive("LegalEntity")
    assert "aggregator" not in decisive("LegalEntity")
    assert "address" not in decisive("LegalEntity") and "address" not in decisive("Person")
    assert decisive("Airplane") >= {"serial"}
    assert decisive("Security") >= {"isin", "figi"}


# ---------- Chinese, Japanese and Korean registry numbers ----------
# The fold keeps Chinese, Japanese and Korean names as written, so the route across scripts is
# the register's own number. Each carries a check digit; one that fails it is dropped from the
# grade like a bad LEI. Known answers: an invented Unified Social Credit Code that passes its check, Toyota
# Motor's corporate number, Samsung Electronics' business registration number.

@pytest.mark.parametrize("scheme,good,bad", [
    ("USCC", "914403000000000061", "914403000000000062"),
    ("JCN", "1180301018771", "1180301018772"),
    ("KR_BRN", "1248100998", "1248100997"),
])
def test_the_east_asian_registry_numbers_are_checked_by_their_own_check_digit(scheme, good, bad):
    assert at.SCHEMES[scheme] == "reg_company"
    assert at.valid("reg_company", scheme, good) and not at.valid("reg_company", scheme, bad)


def test_a_printed_registry_number_normalizes_before_its_check():
    def key(scheme, value):
        return at.normalize(at.Obs(prop="registrationNumber", value=value, scheme=scheme),
                            family="LegalEntity")
    assert key("KR_BRN", "1248100998") is not None
    assert key("KR_BRN", "124-81-00998") == key("KR_BRN", "1248100998")
    assert key("USCC", "91440300 0000000061") == key("USCC", "914403000000000061")
    a = [at.Obs(prop="registrationNumber", value="914403000000000061", scheme="USCC")]
    b = [at.Obs(prop="registrationNumber", value="914403000000000062", scheme="USCC")]
    g = at.grade(a, b, family="LegalEntity")
    assert g.direction != at.DISTINCT          # a failed check digit never proves two companies
    g = at.grade(a, [at.Obs(prop="registrationNumber", value="9144 0300 0000 0000 61", scheme="USCC")],
                 family="LegalEntity")
    assert (g.direction, g.strength) == (at.SAME, at.DECISIVE)


# ---------- one number in other digits, one day in another calendar (2026-12-29) ----------
# A register prints its numbers in its own digits: full-width in Chinese, Japanese and Korean pages,
# Persian or Arabic in others. Python counts those as digits, so stripping the non-digits left them
# in place, and one number in two sets of digits graded as two companies at decisive.

def _fullwidth(s):
    return "".join(chr(ord(c) + 0xFEE0) for c in s)


def _persian(s):
    return s.translate({ord("0") + i: 0x06F0 + i for i in range(10)})


def _arabic(s):
    return s.translate({ord("0") + i: 0x0660 + i for i in range(10)})


@pytest.mark.parametrize("prop,scheme,number,family", [
    ("registrationNumber", "JCN", "1180301018771", "LegalEntity"),
    ("registrationNumber", "KR_BRN", "1248100998", "LegalEntity"),
    ("registrationNumber", "USCC", "914403000000000061", "LegalEntity"),
    ("registrationNumber", "CH", "00000123", "LegalEntity"),
    ("leiCode", "", "DEMO00GRAPH000012155", "LegalEntity"),
    ("idNumber", "TR", "10000000146", "Person"),
    ("idNumber", "ZZ", "1234567890", "Person"),
])
@pytest.mark.parametrize("other", [_fullwidth, _persian, _arabic, lambda s: "\u200f%s\u200e" % s],
                         ids=["full-width", "persian", "arabic", "direction marks"])
def test_one_number_in_other_digits_is_the_same_number(prop, scheme, number, family, other):
    a, b = [at.Obs(prop, number, scheme)], [at.Obs(prop, other(number), scheme)]
    g = at.grade(a, b, family)
    assert (g.direction, g.strength) == (at.SAME, at.DECISIVE)
    assert at.normalize(b[0], family) == at.normalize(a[0], family)


def test_two_numbers_in_other_digits_are_still_two_numbers():
    g = at.grade([at.Obs("idNumber", "1234567890", "ZZ")], [at.Obs("idNumber", _persian("1234567891"), "ZZ")],
                 "Person")
    assert (g.direction, g.strength) == (at.DISTINCT, at.DECISIVE)


def test_a_printing_in_other_digits_counts_in_the_tie():
    number = "1234567890"
    own = [("Name A", number, "record %d" % i) for i in range(at.MAJORITY_MIN)]
    for form in (str, _persian, _fullwidth):
        assert at.printing_tie(own + [("Name B", form(number), "record x")], "Name A", number) == "printed_majority"
    assert at.printing_tie([("Name A", _persian(number), "record 1"), ("Name A", number, "record 2")],
                           "Name A", number) == "printed_every"


@pytest.mark.parametrize("printed", ["1360-01-01", _persian("1360-01-01"), "1401-05-15", "2524-03-21"],
                         ids=["Solar Hijri", "Solar Hijri in Persian digits", "lunar Hijri", "Buddhist Era"])
def test_a_birth_date_in_another_calendar_is_not_a_second_person(printed):
    # 1 Farvardin 1360 is 21 March 1981: the same day, which used to count as two birth dates
    g = at.grade([at.Obs("birthDate", "1981-03-21")], [at.Obs("birthDate", printed)], "Person")
    assert g.direction == at.NONE and "calendar:birthdate" in g.flags
    assert at.normalize(at.Obs("birthDate", printed), "Person") is None


def test_a_gregorian_date_still_compares_and_so_does_a_hundred_year_bonds_maturity():
    def grade(prop, a, b, family):
        g = at.grade([at.Obs(prop, a)], [at.Obs(prop, b)], family)
        assert not g.flags
        return g.direction
    assert grade("birthDate", "1981-03-21", _persian("1981-03-21"), "Person") == at.SAME
    assert grade("birthDate", "1981-03-21", "1982-03-21", "Person") == at.DISTINCT
    assert grade("maturityDate", "2121-06-30", "2121-06-30", "Security") == at.SAME

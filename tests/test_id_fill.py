"""the national-ID rule (2026-10-02): national ID numbers from public records go into canon.

tools/ftm/fill_id_numbers.py reads a job's key table (one row per printing of a number beside a
name), a ratified name-to-node map, and canon; it writes `idNumber` as SCHEME:value with its
`id_provenance` entry, the tie computed by wt.graph.anchor_taxonomy.printing_tie. Synthetic
numbers only (each passes the Turkish check digit); the canon side is the fixture
run through the migration in memory. Live canon is never read.
"""
import csv
import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "er_followons" / "nodes_v2.csv"

from wt.graph import anchor_taxonomy as at  # noqa
from wt.graph import near_miss as nm  # noqa


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def fill():
    return _load("fill_id_numbers", "tools/ftm/fill_id_numbers.py")


def tckn(prefix9):
    """A valid Turkish national ID from nine leading digits (first digit non-zero)."""
    d = [int(c) for c in prefix9]
    d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    d11 = (sum(d) + d10) % 10
    return prefix9 + str(d10) + str(d11)


A, B, C, D = tckn("123456789"), tckn("234567891"), tckn("345678912"), tckn("456789123")
A_OFF = A[:-3] + str((int(A[-3]) + 1) % 10) + A[-2:]  # one digit off A, check digits not recomputed


@pytest.fixture(scope="module")
def canon():
    mig = _load("migrate_er_followons", "tools/ftm/migrate_er_followons.py")
    with open(FIX, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    new, _ = mig.migrate(rows)
    hdr = new[0]
    blank = dict.fromkeys(hdr, "")
    extra = []
    for nid, name in (("P99010", "Ayse Synthetic"), ("P99011", "Mehmet Synthetic"),
                      ("P99012", "Ali Synthetic"), ("P99013", "Zeynep Synthetic")):
        extra.append([{**blank, "id": nid, "name": name, "schema": "Person", "status": "active",
                       "tier": "tentative", "notes": "[TEST 2026-10-02: src=S1]"}[h] for h in hdr])
    return new + extra


def _set(rows, nid, col, val):
    rows = [list(r) for r in rows]
    i = [r[0] for r in rows].index(nid)
    rows[i][rows[0].index(col)] = val
    return rows


KEYS = [  # name, record, number
    ("Ayse Synthetic", "2011.7834.1", A), ("Ayse Synthetic", "2012.8001.4", A),
    ("Mehmet Synthetic", "2011.7834.1", B), ("Mehmet Synthetic", "2012.8001.4", B),
    ("Mehmet Synthetic", "2013.8374.2", B), ("Ali Synthetic", "2011.7834.1", B),
    ("Ali Synthetic", "2010.7700.9", C),
    ("Zeynep Synthetic", "2009.7600.1", D),
    ("Not In Canon", "2009.7600.1", tckn("567891234")),
]
MAP = [  # name, node_id, scheme, src
    ("Ayse Synthetic", "P99010", "TR", "S90736"), ("Mehmet Synthetic", "P99011", "TR", ""),
    ("Ali Synthetic", "P99012", "TR", ""), ("Zeynep Synthetic", "P99013", "TR", ""),
]


# --- the tie from printings ------------------------------------------------------

def _pr(keys):
    return [(n, num, rec) for n, rec, num in keys]


def test_tie_every_majority_minority_once_two_names():
    p = _pr(KEYS)
    assert at.printing_tie(p, "Ayse Synthetic", A) == "printed_every"
    assert at.printing_tie(p, "Mehmet Synthetic", B) == "printed_majority"
    assert at.printing_tie(p, "Ali Synthetic", B) == "printed_minority"
    assert at.printing_tie(p, "Ali Synthetic", C) == "printed_once"
    split = _pr([("X", "r1", A), ("Y", "r2", A)])
    assert at.printing_tie(split, "X", A) == "printed_two_names"
    assert at.printing_tie(p, "Nobody", A) is None


def test_same_record_twice_counts_once():
    p = _pr([("X", "r1", A), ("X", "r1", A)])
    assert at.printing_tie(p, "X", A) == "printed_once"


# --- the fill --------------------------------------------------------------------

@pytest.fixture(scope="module")
def run(fill, canon):
    return fill.plan(canon, KEYS, MAP, job="SAMPLE-FILL", date="2026-10-02")


def _cell(rows, nid, col):
    hdr = rows[0]
    return [r for r in rows[1:] if r[0] == nid][0][hdr.index(col)]


def test_fill_writes_scheme_value_and_provenance(run):
    new, report = run
    assert _cell(new, "P99010", "idNumber") == "TR:" + A
    assert _cell(new, "P99010", "id_provenance") == (
        "idNumber:TR:%s tie=printed_every job=SAMPLE-FILL date=2026-10-02 src=S90736" % A)
    assert _cell(new, "P99011", "idNumber") == "TR:" + B
    assert "tie=printed_majority" in _cell(new, "P99011", "id_provenance")


def test_minority_printing_never_fills_but_the_persons_own_number_does(run):
    new, report = run
    assert _cell(new, "P99012", "idNumber") == "TR:" + C
    assert "tie=printed_once" in _cell(new, "P99012", "id_provenance")


def test_provenance_round_trips_and_caps_the_grade(run):
    new, _ = run
    hdr = new[0]
    row = dict(zip(hdr, [r for r in new[1:] if r[0] == "P99012"][0]))
    obs = [o for o in at.row_observations(row) if o.prop == "idNumber"]
    assert len(obs) == 1 and obs[0].tie == "printed_once" and obs[0].scheme == "TR"
    assert nm._node_id_tokens(row, "Person") == {"IDNUMBER:TR:" + C}


def test_report_lists_names_not_in_the_map(run):
    _, report = run
    rows = {r["name"]: r for r in report}
    assert rows["Not In Canon"]["decision"] == "NOT_IN_MAP"
    assert rows["Ayse Synthetic"]["decision"] == "FILL"
    assert "number" not in rows["Ayse Synthetic"]  # the report never repeats a number


def test_only_the_two_cells_change(fill, canon, run):
    new, _ = run
    assert fill.gates(canon, new) == []
    hdr = canon[0]
    for a, b in zip(canon[1:], new[1:]):
        for i, col in enumerate(hdr):
            if a[i] != b[i]:
                assert col in ("idNumber", "id_provenance") and a[0] in ("P99010", "P99011", "P99012",
                                                                         "P99013")


def test_rerun_is_a_no_op(fill, run):
    new, _ = run
    again, report = fill.plan(new, KEYS, MAP, job="SAMPLE-FILL", date="2026-10-02")
    assert again == new
    assert {r["decision"] for r in report if r["name"] in dict((m[0], 1) for m in MAP)} == {"PRESENT"}


def test_check_digit_failure_holds(fill, canon):
    keys = [("Zeynep Synthetic", "r1", A_OFF), ("Zeynep Synthetic", "r2", A_OFF)]
    new, report = fill.plan(canon, keys, MAP, job="J", date="2026-10-02")
    assert _cell(new, "P99013", "idNumber") == ""
    assert [r for r in report if r["name"] == "Zeynep Synthetic"][0]["decision"] == "HOLD_CHECK_DIGIT"


def test_two_numbers_for_one_name_hold(fill, canon):
    keys = [("Zeynep Synthetic", "r1", A), ("Zeynep Synthetic", "r2", A),
            ("Zeynep Synthetic", "r3", D), ("Zeynep Synthetic", "r4", D)]
    new, report = fill.plan(canon, keys, MAP, job="J", date="2026-10-02")
    assert _cell(new, "P99013", "idNumber") == ""
    assert [r for r in report if r["name"] == "Zeynep Synthetic"][0]["decision"] == "HOLD_TWO_NUMBERS"


def test_a_different_number_already_in_canon_holds(fill, canon):
    pre = _set(canon, "P99010", "idNumber", "TR:" + D)
    new, report = fill.plan(pre, KEYS, MAP, job="J", date="2026-10-02")
    assert _cell(new, "P99010", "idNumber") == "TR:" + D
    assert [r for r in report if r["name"] == "Ayse Synthetic"][0]["decision"] == "HOLD_CANON_DIFFERS"


def test_map_to_a_non_person_refuses(fill, canon):
    with pytest.raises(SystemExit, match="not a Person"):
        fill.plan(canon, KEYS, [("Ayse Synthetic", "O99001", "TR", "")], job="J", date="2026-10-02")


def test_map_to_a_missing_node_refuses(fill, canon):
    with pytest.raises(SystemExit, match="not in canon"):
        fill.plan(canon, KEYS, [("Ayse Synthetic", "P99999", "TR", "")], job="J", date="2026-10-02")


# --- --column innCode -----------------------------
# A Russian person's INN is 12 digits with two check digits; the value goes into `innCode` bare. The tie is the
# one the key table records per printing (`tie` column): an INN on the EGRUL row of a canon company that names the
# person is registry_mirror_dated; one found by searching the name is name_search, a lead that never fills.

def inn12(prefix10):
    """A valid 12-digit Russian personal INN from ten leading digits."""
    d = [int(c) for c in prefix10]
    w1 = (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
    n11 = (sum(a * b for a, b in zip(w1, d)) % 11) % 10
    w2 = (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
    n12 = (sum(a * b for a, b in zip(w2, d + [n11])) % 11) % 10
    return prefix10 + str(n11) + str(n12)


I1, I2 = inn12("7701234567"), inn12("5009876543")
I1_OFF = I1[:-1] + str((int(I1[-1]) + 1) % 10)
ORG10 = "772012345" + str((sum(a * int(b) for a, b in zip((2, 4, 10, 3, 5, 9, 4, 6, 8), "772012345")) % 11) % 10)
RU_MAP = [("Ivan Synthetic", "P99010", "RU", "S90700"), ("Olga Synthetic", "P99011", "RU", "")]


def test_inn_helper_values_pass_the_check():
    assert at.valid("inn", "", I1) and at.valid("inn", "", I2) and at.valid("inn", "", ORG10)
    assert not at.valid("inn", "", I1_OFF)


def test_inn_registry_mirror_fills_bare_value_with_provenance(fill, canon):
    keys = [("Ivan Synthetic", "egrul:O1", I1, "registry_mirror_dated")]
    new, report = fill.plan(canon, keys, RU_MAP, job="J", date="2026-10-02", column="innCode")
    assert _cell(new, "P99010", "innCode") == I1
    assert _cell(new, "P99010", "idNumber") == ""
    assert _cell(new, "P99010", "id_provenance") == (
        "innCode:%s tie=registry_mirror_dated job=J date=2026-10-02 src=S90700" % I1)
    assert [r for r in report if r["name"] == "Ivan Synthetic"][0]["decision"] == "FILL"
    assert fill.gates(canon, new, column="innCode") == []


def test_inn_name_search_never_fills(fill, canon):
    keys = [("Ivan Synthetic", "aleph:q1", I1, "name_search"), ("Ivan Synthetic", "os:q2", I1, "name_search")]
    new, report = fill.plan(canon, keys, RU_MAP, job="J", date="2026-10-02", column="innCode")
    assert _cell(new, "P99010", "innCode") == ""
    assert [r for r in report if r["name"] == "Ivan Synthetic"][0]["decision"] == "NO_QUALIFYING_PRINTING"


def test_inn_strongest_recorded_tie_wins(fill, canon):
    keys = [("Ivan Synthetic", "aleph:q1", I1, "name_search"), ("Ivan Synthetic", "egrul:O1", I1, "registry_mirror_dated")]
    new, report = fill.plan(canon, keys, RU_MAP, job="J", date="2026-10-02", column="innCode")
    assert "tie=registry_mirror_dated" in _cell(new, "P99010", "id_provenance")


def test_inn_two_numbers_hold(fill, canon):
    keys = [("Ivan Synthetic", "egrul:O1", I1, "registry_mirror_dated"),
            ("Ivan Synthetic", "egrul:O2", I2, "registry_mirror_dated")]
    new, report = fill.plan(canon, keys, RU_MAP, job="J", date="2026-10-02", column="innCode")
    assert _cell(new, "P99010", "innCode") == ""
    assert [r for r in report if r["name"] == "Ivan Synthetic"][0]["decision"] == "HOLD_TWO_NUMBERS"


def test_inn_beside_another_name_holds(fill, canon):
    keys = [("Ivan Synthetic", "egrul:O1", I1, "registry_mirror_dated"),
            ("Olga Synthetic", "egrul:O3", I1, "registry_mirror_dated")]
    new, report = fill.plan(canon, keys, RU_MAP, job="J", date="2026-10-02", column="innCode")
    assert _cell(new, "P99010", "innCode") == "" and _cell(new, "P99011", "innCode") == ""
    assert {r["decision"] for r in report if r["name"] in ("Ivan Synthetic", "Olga Synthetic")} == {"HOLD_TWO_NAMES"}


def test_inn_check_digit_failure_and_org_inn_hold(fill, canon):
    for bad in (I1_OFF, ORG10):
        keys = [("Ivan Synthetic", "egrul:O1", bad, "registry_mirror_dated")]
        new, report = fill.plan(canon, keys, RU_MAP, job="J", date="2026-10-02", column="innCode")
        assert _cell(new, "P99010", "innCode") == ""
        assert [r for r in report if r["name"] == "Ivan Synthetic"][0]["decision"] == "HOLD_CHECK_DIGIT"


def test_inn_present_and_canon_differs(fill, canon):
    keys = [("Ivan Synthetic", "egrul:O1", I1, "registry_mirror_dated")]
    same = _set(canon, "P99010", "innCode", I1)
    _, report = fill.plan(same, keys, RU_MAP, job="J", date="2026-10-02", column="innCode")
    assert [r for r in report if r["name"] == "Ivan Synthetic"][0]["decision"] == "PRESENT"
    other = _set(canon, "P99010", "innCode", I2)
    new, report = fill.plan(other, keys, RU_MAP, job="J", date="2026-10-02", column="innCode")
    assert _cell(new, "P99010", "innCode") == I2
    assert [r for r in report if r["name"] == "Ivan Synthetic"][0]["decision"] == "HOLD_CANON_DIFFERS"


def test_inn_gates_catch_an_idnumber_change(fill, canon):
    keys = [("Ivan Synthetic", "egrul:O1", I1, "registry_mirror_dated")]
    new, _ = fill.plan(canon, keys, RU_MAP, job="J", date="2026-10-02", column="innCode")
    tampered = _set(new, "P99010", "idNumber", "TR:" + A)
    assert any("column idNumber changed" in e for e in fill.gates(canon, tampered, column="innCode"))


def test_a_run_reads_only_its_columns_map_rows(fill, canon):
    keys = [("Ivan Synthetic", "egrul:O1", I1, "registry_mirror_dated")]
    both = MAP[:2] + [("Ivan Synthetic", "P99012", "RU", "")]
    _, report = fill.plan(canon, keys, both, job="J", date="2026-10-02", column="innCode")
    named = {r["name"]: r["decision"] for r in report}
    assert named["Ivan Synthetic"] == "FILL"
    assert "Ayse Synthetic" not in named and "Mehmet Synthetic" not in named
    _, report = fill.plan(canon, KEYS, both, job="J", date="2026-10-02")
    assert "Ivan Synthetic" not in {r["name"] for r in report}


# --- --regrade: a PRESENT value whose full-corpus tie is stronger than the one recorded ------------------------

OLD_ONCE = "idNumber:TR:%s tie=printed_once job=OLD date=2026-10-01 src=S90736" % A


def test_regrade_appends_a_stronger_tie(fill, canon):
    pre = _set(_set(canon, "P99010", "idNumber", "TR:" + A), "P99010", "id_provenance", OLD_ONCE)
    new, report = fill.plan(pre, KEYS, MAP, job="J", date="2026-10-02", regrade=True)
    assert _cell(new, "P99010", "idNumber") == "TR:" + A
    assert _cell(new, "P99010", "id_provenance") == (
        OLD_ONCE + "; idNumber:TR:%s tie=printed_every job=J date=2026-10-02 src=S90736" % A)
    assert at.parse_provenance(_cell(new, "P99010", "id_provenance"))[("idNumber", "TR:" + A)].tie == "printed_every"
    assert [r for r in report if r["name"] == "Ayse Synthetic"][0]["decision"] == "REGRADE"
    assert fill.gates(pre, new) == []


def test_regrade_never_weakens(fill, canon):
    strong = "idNumber:TR:%s tie=printed_every job=OLD date=2026-10-01" % B
    pre = _set(_set(canon, "P99011", "idNumber", "TR:" + B), "P99011", "id_provenance", strong)
    new, report = fill.plan(pre, KEYS, MAP, job="J", date="2026-10-02", regrade=True)
    assert _cell(new, "P99011", "id_provenance") == strong
    assert [r for r in report if r["name"] == "Mehmet Synthetic"][0]["decision"] == "HOLD_REGRADE_WEAKER"


def test_regrade_off_leaves_a_present_value_alone(fill, canon):
    pre = _set(_set(canon, "P99010", "idNumber", "TR:" + A), "P99010", "id_provenance", OLD_ONCE)
    new, report = fill.plan(pre, KEYS, MAP, job="J", date="2026-10-02")
    assert _cell(new, "P99010", "id_provenance") == OLD_ONCE
    assert [r for r in report if r["name"] == "Ayse Synthetic"][0]["decision"] == "PRESENT"


def test_gates_refuse_a_regrade_that_changes_the_value(fill, canon):
    pre = _set(_set(canon, "P99010", "idNumber", "TR:" + A), "P99010", "id_provenance", OLD_ONCE)
    new, _ = fill.plan(pre, KEYS, MAP, job="J", date="2026-10-02", regrade=True)
    tampered = _set(new, "P99010", "idNumber", "TR:" + D)
    assert fill.gates(pre, tampered) != []


def test_column_other_than_the_two_refuses(fill, canon):
    with pytest.raises(SystemExit, match="column"):
        fill.plan(canon, KEYS, MAP, job="J", date="2026-10-02", column="ogrnCode")


def test_read_keys_reads_an_optional_tie_column(fill, tmp_path):
    p = tmp_path / "keys.csv"
    p.write_text("name,record,id_number,source,tie\nIvan Synthetic,egrul:O1,%s,aleph,registry_mirror_dated\n" % I1,
                 encoding="utf-8")
    assert fill.read_keys(p) == [("Ivan Synthetic", "egrul:O1", I1, "registry_mirror_dated")]
    q = tmp_path / "keys_tr.csv"
    q.write_text("name,record,id_number\nAyse Synthetic,r1,%s\n" % A, encoding="utf-8")
    assert fill.read_keys(q) == [("Ayse Synthetic", "r1", A)]


def test_read_keys_refuses_an_unknown_tie(fill, tmp_path):
    p = tmp_path / "keys.csv"
    p.write_text("name,record,id_number,tie\nIvan Synthetic,egrul:O1,%s,hunch\n" % I1, encoding="utf-8")
    with pytest.raises(SystemExit, match="tie"):
        fill.read_keys(p)


def test_an_unattributed_printing_counts_against_the_tie(fill, canon, tmp_path):
    keys = [("Zeynep Synthetic", "r1", D), ("Zeynep Synthetic", "r2", D), ("", "r3", D)]
    assert at.printing_tie([(n, num, rec) for n, rec, num in keys], "Zeynep Synthetic", D) == "printed_majority"
    p = tmp_path / "keys.csv"
    p.write_text("name,record,id_number\nZeynep Synthetic,r1,%s\n,r3,%s\n" % (D, D), encoding="utf-8")
    rows = fill.read_keys(p)
    assert ("", "r3", D) in rows
    new, report = fill.plan(canon, rows, MAP, job="J", date="2026-10-02")
    assert "" not in {r["name"] for r in report}
    assert [r for r in report if r["name"] == "Zeynep Synthetic"][0]["decision"] == "NO_QUALIFYING_PRINTING"


def test_a_number_printed_in_persian_digits_is_one_number_and_enters_canon_in_ascii(fill, canon, tmp_path):
    persian = A.translate({ord("0") + i: 0x06F0 + i for i in range(10)})
    path = tmp_path / "keys.csv"
    path.write_text("name,record,id_number\nAyse Synthetic,2011.7834.1,%s\nAyse Synthetic,2012.8001.4,%s\n"
                    % (A, persian), encoding="utf-8")
    keys = fill.read_keys(str(path))
    assert {k[2] for k in keys} == {A}
    new, report = fill.plan(canon, keys, [("Ayse Synthetic", "P99010", "TR", "S1")], "TEST", "2026-12-29")
    assert [r["decision"] for r in report] == ["FILL"]
    row = next(r for r in new if r[0] == "P99010")
    assert row[new[0].index("idNumber")] == "TR:" + A

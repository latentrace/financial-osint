"""An AWARDED_TO edge whose notes name one federal award exports as Contract plus ContractAward. Anything else keeps its UnknownLink. Fixture: tests/fixtures/ftm_contract_award/, invented. No canon."""
import csv
import json
import re
from pathlib import Path

import pytest

from wt.dossier.loader import CanonSource, Subgraph, _read
from wt.ftm_export import model_spec, validate
from wt.ftm_export.project import project_subgraph, route

ROOT = Path(__file__).resolve().parents[1]
FIX = Path(__file__).parent / "fixtures" / "ftm_contract_award"
C1 = "wt-award-CONT.AWD.INV0001.9901.INVIDV1.9901"
C2 = "wt-award-CONT.AWD.INV0002.9901.INVIDV1.9901"


@pytest.fixture(scope="module")
def sg():
    src = CanonSource.from_dir(FIX)
    nodes = {n["id"]: n for n in _read(src.nodes)}
    return Subgraph(anchor="O99301", subject=nodes["O99301"], nodes=nodes, deals={},
                    documents={x["id"]: x for x in _read(src.documents)},
                    core_edges=_read(src.edges), leaf_edges=_read(src.edges_leaf))


@pytest.fixture(scope="module")
def export(sg):
    return project_subgraph(sg, {}, True)


def _ents(export):
    return {e["id"]: e for e in export.entities}


def _audit(export, edge_id):
    return {a["edge_id"]: a for a in export.audit}[edge_id]


def test_a_gated_award_is_a_contract_and_its_award(export):
    award = _ents(export)["wt-E99301"]
    assert award["schema"] == "ContractAward"
    assert award["properties"] == {
        "contract": [C1], "supplier": ["wt-O99302"], "date": ["2026-01-05"], "endDate": ["2027-01-04"],
        "status": ["active"], "role": ["contract_recipient"], "proof": ["wt-S99301"]}
    contract = _ents(export)[C1]
    assert contract["schema"] == "Contract"
    assert contract["properties"] == {
        "name": ["INV0001"], "authority": ["wt-O99301"], "contractDate": ["2026-01-05"],
        "classification": ["PSC AA00", "NAICS 999999"],
        "sourceUrl": ["https://www.usaspending.gov/award/CONT_AWD_INV0001_9901_INVIDV1_9901"]}


def test_one_contract_per_award_id(export):
    assert [e["id"] for e in export.entities if e["schema"] == "Contract"] == [C1, C2]
    assert _ents(export)["wt-E99311"]["properties"]["contract"] == [C1]
    assert export.stats["contracts_materialized"] == 2


def test_every_reference_survives_the_installed_models_own_cleaning(export):
    """followthemoney 4.9.2 accepts an entity id of letters, digits, dots and hyphens (EntityType.REGEX_RAW) and drops
    any other reference when a tool imports the file, so an underscore would cut the award from its contract."""
    ok = re.compile(r"^[0-9a-zA-Z]([0-9a-zA-Z.\-]*[0-9a-zA-Z])?$")
    for e in export.entities:
        refs = [v for p in ("contract", "supplier", "authority") for v in e["properties"].get(p, [])]
        assert all(ok.match(i) for i in [e["id"], *refs]), e


def test_a_withheld_value_appears_nowhere_on_the_two_entities(export):
    pair = [_ents(export)[C2], _ents(export)["wt-E99302"]]
    assert "8642" not in json.dumps(pair) and "amount" not in json.dumps(pair)
    assert "AWARD_VALUE_WITHHELD" in _audit(export, "E99302")["flags"].split(";")


def test_an_obligation_is_never_the_award_amount(export):
    pair = [_ents(export)[C1], _ents(export)["wt-E99301"]]
    assert "750" not in json.dumps(pair) and "amount" not in json.dumps(pair)
    flags = _audit(export, "E99301")["flags"].split(";")
    assert "AWARD_OBLIGATION_NOT_AMOUNT" in flags and "AWARD_VALUE_WITHHELD" not in flags


@pytest.mark.parametrize("edge_id,why", [
    ("E99303", "a contest placing"), ("E99304", "CONTRACTED_WITH is not routed"), ("E99305", "two PIIDs"),
    ("E99308", "the address names another award"), ("E99309", "two award addresses"), ("E99310", "no address")])
def test_anything_else_keeps_its_unknownlink(export, edge_id, why):
    e = _ents(export)["wt-" + edge_id]
    verb = _audit(export, edge_id)["verb"]
    assert e["schema"] == "UnknownLink" and e["properties"]["role"] == [verb], why


@pytest.mark.parametrize("edge_id,term", [("E99306", "ContractAward:supplier"), ("E99307", "Contract:authority")])
def test_an_endpoint_outside_the_range_emits_no_orphan_contract(export, edge_id, term):
    assert _ents(export)["wt-" + edge_id]["schema"] == "UnknownLink"
    assert "RANGE_TO_UNKNOWNLINK:" + term in _audit(export, edge_id)["flags"]
    assert not any("INV0006" in i or "INV0007" in i for i in _ents(export))


def test_parity_counts_the_contract_as_materialized_and_not_as_a_canon_node(sg, export):
    rows = validate.build_parity(sg, export).rows
    assert rows["canon_nodes"] == 6 and rows["ftm_nodes"] == 6 + export.stats["contracts_materialized"]
    assert rows["edge_reconcile_ok"] and rows["org_reconcile_ok"]


def test_the_verb_alone_never_opens_the_route():
    assert route("AWARDED_TO", "PublicBody", "Company") == "UnknownLink"
    assert route("AWARDED_TO", "PublicBody", "Company", role="contract_recipient") == "UnknownLink"


def test_the_vocabulary_names_both_routes_and_the_gate():
    with open(ROOT / "inputs/vocab/relationship_canonical.csv", encoding="utf-8", newline="") as f:
        rows = {r["pref_label"]: r for r in csv.DictReader(f)}
    assert rows["AWARDED_TO"]["ftm_edge"] == "ContractAward|UnknownLink"
    assert "piid=" in rows["AWARDED_TO"]["scope_note"] and "CONT_AWD_" in rows["AWARDED_TO"]["scope_note"]
    assert rows["CONTRACTED_WITH"]["ftm_edge"] == "UnknownLink"


def test_every_new_term_is_gated_and_in_the_reference():
    props, cur = {}, None
    for line in (ROOT / "docs/ftm_model_reference.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (\w+)$", line)
        cur = props.setdefault(m.group(1), set()) if m else cur
        m = re.match(r"^\| `(\w+)` \|", line)
        if m and cur is not None:
            cur.add(m.group(1))
    with open(ROOT / "inputs/crosswalks/usaspending_ocds_ftm.csv", encoding="utf-8", newline="") as f:
        table = {t for r in csv.DictReader(f) for t in r["ftm"].split(";") if ":" in t}
    for term in table | {"Contract:sourceUrl"}:
        schema, prop = term.split(":")
        assert prop in props[schema] and (schema, prop) in model_spec.GATE_PROPS, term
    assert model_spec.ENDPOINT_RANGES[("Contract", "authority")] == "LegalEntity"

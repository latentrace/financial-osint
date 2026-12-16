"""One USAspending award-detail record mapped to OCDS 1.1.5 field names and codes and to FollowTheMoney properties.

The table is inputs/crosswalks/usaspending_ocds_ftm.csv and the reading text docs/Procurement_Crosswalk.md. The first
fixture is the example record printed in the USAspending API's published contract, trimmed to the fields used; the
others are invented.
"""
import csv
import hashlib
import json
import re
from pathlib import Path

import pytest

from wt.sources.usa import usa_ocds
from wt.sources.usa.usa_client import BASE, UsaClient

ROOT = Path(__file__).resolve().parents[1]
FIX = Path(__file__).parent / "fixtures" / "usa_ocds"
OCDS = ROOT / "inputs" / "codelists" / "ocds" / "1.1.5"
TABLE = ROOT / "inputs" / "crosswalks" / "usaspending_ocds_ftm.csv"
REFERENCE = ROOT / "docs" / "ftm_model_reference.md"
EXAMPLE = json.loads((FIX / "award_detail_example.json").read_text(encoding="utf-8"))
INVENTED = json.loads((FIX / "invented_awards.json").read_text(encoding="utf-8"))


def _rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _codes(name):
    return {r["Code"] for r in _rows(OCDS / (name + ".csv"))}


# --- the stored files ------------------------------------------------------------------------
def test_the_stored_files_are_the_bytes_the_source_table_names():
    rows = _rows(OCDS / "SOURCES.csv")
    assert {r["file"] for r in rows} == {p.name for p in OCDS.iterdir()} - {"SOURCES.csv"}
    for r in rows:
        assert hashlib.sha256((OCDS / r["file"]).read_bytes()).hexdigest() == r["sha256"], r["file"]
        assert r["licence"] == "Apache-2.0" and r["address"].endswith(r["file"]) and "/1__1__5/" in r["address"]


# --- the table -------------------------------------------------------------------------------
def _schema_has(path):
    """Walk an OCDS path through the release schema, following arrays and local references."""
    schema = json.loads((OCDS / "release-schema.json").read_text(encoding="utf-8"))

    def settle(node):
        while True:
            if "$ref" in node:
                node = schema["definitions"][node["$ref"].rsplit("/", 1)[-1]]
            elif "items" in node and "properties" not in node:
                node = node["items"]
            else:
                return node

    node = schema
    for part in path.split("/"):
        node = settle(node)
        if part not in node.get("properties", {}):
            return False
        node = node["properties"][part]
    return True


def _ftm_props():
    out, cur = {}, None
    for line in REFERENCE.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (\w+)$", line)
        if m:
            cur = out.setdefault(m.group(1), set())
        m = re.match(r"^\| `(\w+)` \|", line)
        if m and cur is not None:
            cur.add(m.group(1))
    return out


def test_every_path_property_and_code_in_the_table_exists():
    ftm, method = _ftm_props(), _codes("method")
    rows = _rows(TABLE)
    assert {r["kind"] for r in rows} == {"field", "code"}
    for r in rows:
        for path in filter(None, r["ocds_path"].split(";")):
            assert _schema_has(path), path
        for term in filter(None, r["ftm"].split(";")):
            if term != "id":
                schema, prop = term.split(":")
                assert prop in ftm[schema], term
        assert r["ocds_code"] == "" or r["ocds_code"] in method, r
        assert r["rule"], r
        if not r["ftm"]:
            assert "stays in the mapped record" in r["rule"], r


def test_the_path_check_refuses_a_path_that_is_not_in_the_schema():
    assert _schema_has("awards/items/classification") and not _schema_has("awards/extentCompeted")


def test_the_code_rows_and_the_module_are_one_table():
    rows = {r["usaspending_code"]: r["ocds_code"] for r in _rows(TABLE) if r["kind"] == "code"}
    assert rows.pop("(blank or unknown)") == ""
    assert rows.pop("F") == ""
    assert rows == usa_ocds.METHOD_BY_EXTENT


def test_every_source_field_in_the_table_is_on_the_published_example():
    for r in _rows(TABLE):
        node = EXAMPLE
        for part in r["usaspending"].split("."):
            assert part in node, r["usaspending"]
            node = node[part]


# --- one record -----------------------------------------------------------------------------
def test_the_published_example_maps_whole():
    m = usa_ocds.map_award(EXAMPLE)
    assert m["ocds"] == {
        "awards/id": "CONT_AWD_H907_9700_SPE2DX16D1500_9700",
        "contracts/id": "H907",
        "tender/procuringEntity": {"name": "Defense Logistics Agency", "id": "97AS"},
        "awards/suppliers": [{"name": "MCKESSON CORPORATION", "uei": "JTAPCFM4NSL4"}],
        "tender/procurementMethod": "open",
        "tender/procurementMethodDetails": "FULL AND OPEN COMPETITION",
        "tender/numberOfTenderers": 4,
        "awards/date": "2016-06-24",
        "contracts/dateSigned": "2016-06-24",
        "contracts/period": {"startDate": "2016-06-24", "endDate": "2016-06-27"},
        "contracts/value": {"amount": "61241.34", "currency": "USD"},
        "awards/items/classification": [{"scheme": "PSC", "id": "6505"}, {"scheme": "NAICS", "id": "325411"}],
    }
    assert m["ftm"]["Contract"] == {
        "name": ["H907"], "method": ["open", "FULL AND OPEN COMPETITION"], "contractDate": ["2016-06-24"],
        "classification": ["PSC 6505", "NAICS 325411"]}
    assert m["ftm"]["ContractAward"] == {
        "date": ["2016-06-24"], "startDate": ["2016-06-24"], "endDate": ["2016-06-27"],
        "amount": ["61241.34"], "currency": ["USD"]}
    assert m["kept"] == {"total_obligation": "61241.34", "extent_competed": "A"}


def test_the_mapped_names_are_all_in_the_table():
    rows = [r for r in _rows(TABLE) if r["kind"] == "field"]
    paths = {p for r in rows for p in r["ocds_path"].split(";")}
    terms = {t for r in rows for t in r["ftm"].split(";")}
    for rec in [EXAMPLE, *INVENTED.values()]:
        m = usa_ocds.map_award(rec)
        assert set(m["ocds"]) <= paths
        assert {"%s:%s" % (s, p) for s, props in m["ftm"].items() for p in props} <= terms


def test_the_mapping_never_claims_to_be_ocds_data_and_never_uses_the_eu_vocabulary():
    text = json.dumps([usa_ocds.map_award(r) for r in [EXAMPLE, *INVENTED.values()]])
    assert "ocid" not in text and "cpvCode" not in text


@pytest.mark.parametrize("key,code", [("D", "selective"), ("NDO", "direct"), ("F", None), ("blank", None),
                                      ("unknown", None)])
def test_a_code_is_mapped_only_where_its_definition_says_so(key, code):
    m = usa_ocds.map_award(INVENTED[key])
    assert m["ocds"].get("tender/procurementMethod") == code
    details = INVENTED[key]["latest_transaction_contract_data"]["extent_competed_description"]
    assert m["ocds"].get("tender/procurementMethodDetails") == details
    assert m["ftm"]["Contract"].get("method", [])[:1] == [x for x in (code, details) if x][:1]


def test_the_rationale_rides_the_method_as_the_existing_mapping_places_it():
    m = usa_ocds.map_award(INVENTED["NDO"])
    assert m["ocds"]["tender/procurementMethodRationale"] == "ONLY ONE SOURCE"
    assert m["ftm"]["Contract"]["method"] == ["direct", "NON-COMPETITIVE DELIVERY ORDER", "ONLY ONE SOURCE"]


def test_the_buyer_is_named_only_when_another_agency_pays():
    assert "buyer" not in usa_ocds.map_award(EXAMPLE)["ocds"]
    assert usa_ocds.map_award(INVENTED["D"])["ocds"]["buyer"] == {"name": "Invented Budget Office", "id": "9902"}


def test_a_withheld_value_is_not_emitted_and_obligations_are_never_the_amount():
    m = usa_ocds.map_award(INVENTED["D"], value_withheld=True)
    assert "contracts/value" not in m["ocds"]
    assert "amount" not in m["ftm"]["ContractAward"] and "currency" not in m["ftm"]["ContractAward"]
    open_ = usa_ocds.map_award(INVENTED["D"])
    assert open_["ftm"]["ContractAward"]["amount"] == ["90000.0"] and open_["kept"]["total_obligation"] == "500.0"


def test_a_record_with_no_award_id_is_refused():
    with pytest.raises(ValueError):
        usa_ocds.map_award({"piid": "H907"})


# --- the single bid -------------------------------------------------------------------------
def test_one_offer_on_a_competed_contract_is_a_single_bid():
    got = usa_ocds.single_bid(usa_ocds.map_award(INVENTED["D"]))
    assert got.answer is True


def test_an_uncompeted_contract_and_a_contested_one_are_not():
    assert usa_ocds.single_bid(usa_ocds.map_award(INVENTED["NDO"])).answer is False
    assert usa_ocds.single_bid(usa_ocds.map_award(EXAMPLE)).answer is False


@pytest.mark.parametrize("key,offers,word", [("blank", "1", "method"), ("F", "1", "method"), ("D", None, "offers"),
                                             ("D", "several", "offers"), ("D", "0", "offers")])
def test_a_missing_method_or_count_gives_no_answer_and_says_why(key, offers, word):
    rec = json.loads(json.dumps(INVENTED[key]))
    rec["latest_transaction_contract_data"]["number_of_offers_received"] = offers
    got = usa_ocds.single_bid(usa_ocds.map_award(rec))
    assert got.answer is None and word in got.reason


# --- the client -----------------------------------------------------------------------------
class _Response:
    status_code = 200

    def json(self):
        return EXAMPLE


class _Session:
    def __init__(self):
        self.headers, self.urls = {}, []

    def get(self, url, **_kw):
        self.urls.append(url)
        return _Response()


def test_the_client_reads_one_award_by_its_generated_id():
    s = _Session()
    got = UsaClient(min_interval=0, session=s).award_detail("CONT_AWD_H907_9700_SPE2DX16D1500_9700")
    assert got == EXAMPLE
    assert s.urls == [BASE + "/api/v2/awards/CONT_AWD_H907_9700_SPE2DX16D1500_9700/"]


@pytest.mark.parametrize("bad", ["", "H907", "../recipient", "CONT_AWD_X/../y", None])
def test_the_client_refuses_an_id_that_is_not_a_generated_award_id(bad):
    s = _Session()
    with pytest.raises(ValueError):
        UsaClient(min_interval=0, session=s).award_detail(bad)
    assert s.urls == []

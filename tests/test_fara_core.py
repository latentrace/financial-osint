"""TDD for the FARA retrieval core (network-free, pure):
  - registrant name gate: match our node names to FARA registrant rows, reusing
    the LP/LLC/role/numeral trap logic; never match the wrong firm.
  - column auto-map: resilient to the moved/transitioning bulk schema (match by
    normalized header substrings, not fixed positions).
  - extract: filter the bulk foreign-principal rows to our matched registrants.

One test (test_discover_real_graph_surfaces_fara_firms_not_domestic_noise) is a
LIVE-GRAPH CANARY (@pytest.mark.live_graph): it reads live nodes/edges to check
discovery against the real graph. A post-dedup breakage usually means the graph
moved (an expected O-id folded), not a code regression. Exclude with:
pytest -m "not live_graph".
"""
from wt import paths
import pytest
from wt.sources.fara.fara_resolver import FaraRegistrant, match_registrant
from wt.sources.fara.fara_parse import automap_columns, extract_for_registrants


def _r(num, name, addr="1 Example St", status="Active"):
    return FaraRegistrant(reg_number=num, name=name, address=addr, status=status,
                          reg_date="2017-03-01", term_date="")


# ---- registrant gate ----
def test_firm_matches_capitalized_fara_name_with_suffix():
    m = match_registrant("Example Partners",
                         [_r("90432", "EXAMPLE PARTNERS LLP")])
    assert m.status == "matched" and m.reg_number == "90432"


def test_does_not_match_a_different_firm():
    m = match_registrant("Sample Group",
                         [_r("90437", "SAMPLE & ASSOCIATES INC")])  # different core
    assert m.status == "no_match"


def test_group_is_distinguishing_not_generic():
    m = match_registrant("Placeholder Group",
                         [_r("90433", "THE PLACEHOLDER GROUP, INC.")])
    assert m.status == "matched" and m.reg_number == "90433"


def test_two_registrants_same_name_is_ambiguous():
    m = match_registrant("Example Partners",
                         [_r("90432", "EXAMPLE PARTNERS LLP"),
                          _r("90439", "EXAMPLE PARTNERS LLP")])
    assert m.status == "ambiguous"
    assert set(m.candidate_regs) == {"90432", "90439"}


# ---- column auto-map (schema-resilient) ----
def test_automap_handles_varied_headers():
    headers = ["Registration_Number", "Registrant Name", "Foreign Principal",
               "FP_Country/Location", "Address_1", "Registration Date",
               "Termination_Date", "Fees"]
    m = automap_columns(headers)
    assert m["reg_number"] == "Registration_Number"
    assert m["foreign_principal"] == "Foreign Principal"
    assert m["country"] == "FP_Country/Location"
    assert m["fees"] == "Fees"


def test_automap_missing_optional_field_is_none():
    m = automap_columns(["Registration_Number", "Registrant Name"])
    assert m["reg_number"] == "Registration_Number"
    assert m.get("fees") is None


# ---- extract ----
def test_extract_filters_to_matched_registrants_only():
    fp_rows = [
        {"Registration_Number": "90432", "Foreign Principal": "EMBASSY OF EXAMPLE",
         "Country": "EXAMPLE", "Fees": "222000"},
        {"Registration_Number": "90440", "Foreign Principal": "SOMEONE ELSE",
         "Country": "ELSEWHERE", "Fees": "5000"},
    ]
    colmap = {"reg_number": "Registration_Number",
              "foreign_principal": "Foreign Principal",
              "country": "Country", "fees": "Fees"}
    out = extract_for_registrants(fp_rows, colmap, {"90432": "O90386"})
    assert len(out) == 1
    assert out[0]["org_id"] == "O90386"
    assert out[0]["foreign_principal"] == "EMBASSY OF EXAMPLE"
    assert out[0]["fp_country"] == "EXAMPLE"


# ---- runtime target discovery ----
import pandas as pd
from wt.sources.fara.fara_parse import discover_targets
from wt.sources.fara.fara_client import _items


def _nodes():
    return pd.DataFrame([
        {"id": "P90308", "name": "John Doe", "schema": "Person", "person_role": "lobbyist"},
        {"id": "P90293", "name": "Richard Roe", "schema": "Person", "person_role": "revolving_door"},
        {"id": "P90114", "name": "Jan Doe", "schema": "Person", "person_role": "gov_official;revolving_door"},
        {"id": "O90386", "name": "Example Partners", "schema": "Organization", "person_role": ""},
        {"id": "O90028", "name": "Example State Fund", "schema": "Organization", "person_role": "",
         "classification": "foreign_gov_entity"},
        {"id": "O90426", "name": "Example Crisis Watch", "schema": "Event", "person_role": ""},
    ])


def _edges():
    return pd.DataFrame([{"source": "O90386", "target": "O90028",
                          "relationship_canonical": "LOBBIED_FOR"}])


def test_discover_includes_lobbyist_edge_source_and_allowlist():
    t = dict(discover_targets(_nodes(), _edges(), allowlist={"P90114"}))
    assert "P90308" in t and "O90386" in t and "P90114" in t      # lobbyist, edge-src, allowlist


def test_discover_excludes_bare_revolving_door_and_non_agent_nodes():
    t = dict(discover_targets(_nodes(), _edges(), allowlist={"P90114"}))
    assert "P90293" not in t        # revolving_door only -> excluded
    assert "O90028" not in t        # foreign principal, not an agent
    assert "O90426" not in t        # Event schema dropped


def test_extra_ids_extend_the_set():
    t = dict(discover_targets(_nodes(), _edges(), allowlist={"P90114"}, extra_ids={"P90293"}))
    assert "P90293" in t


def test_client_items_tolerates_shapes():
    assert _items([{"a": 1}]) == ([{"a": 1}], None)
    rows, nxt = _items({"items": [{"a": 1}], "links": [{"rel": "next", "href": "/p2"}]})
    assert rows == [{"a": 1}] and nxt == "/p2"
    assert _items({"data": [{"b": 2}]})[0] == [{"b": 2}]


# ---- short-form person matching ----
from wt.sources.fara.fara_resolver import ShortForm, match_person


def _sf(name, reg, principal="EMBASSY OF ELSEWHERE", primary="EXAMPLE PARTNERS LLP"):
    return ShortForm(name=name, reg_number=reg, primary_registrant=primary,
                     foreign_principal=principal)


def test_short_form_catches_a_first_name_abbrev():
    m = match_person("Jan Doe", [_sf("Doe, Jane Q", "90432")])
    assert m.status == "matched"
    assert m.reg_number == "90432"
    assert m.foreign_principal == "EMBASSY OF ELSEWHERE"


def test_short_form_handles_hyphenated_surname():
    m = match_person("Jane Roe-Doe", [_sf("Roe-Doe, Jane", "90441")])
    assert m.status == "matched"


def test_short_form_rejects_wrong_given_name_same_surname():
    m = match_person("Jan Doe", [_sf("Doe, Robert", "90439")])
    assert m.status == "no_match"


def test_short_form_prefix_and_exact_given_names():
    assert match_person("Jon Roe", [_sf("Roe, Jonathan", "90442")]).status == "matched"
    assert match_person("John Doe", [_sf("Doe, John", "90443")]).status == "matched"


def test_short_form_ambiguous_two_matches():
    m = match_person("Jan Doe", [_sf("Doe, Jane", "90444"), _sf("Doe, Jan", "90445")])
    assert m.status == "ambiguous" and set(m.candidate_regs) == {"90444", "90445"}


@pytest.mark.live_graph
def test_discover_real_graph_surfaces_fara_firms_not_domestic_noise():
    n = pd.read_csv(str(paths.NODES), dtype=str).fillna("")
    e = pd.read_csv(str(paths.EDGES), dtype=str).fillna("")
    t = dict(discover_targets(n, e, {"P90114", "P90314"}))
    for oid in ["O90385", "O90386", "O90396", "O90397", "O90398", "O90403", "O90404"]:  # FARA firms
        assert oid in t, f"missed FARA registrant firm {oid}"
    for oid in ["O90507", "O90510", "O90511"]:   # domestic lobbying only, not FARA
        assert oid not in t, f"domestic-lobbying noise leaked in: {oid}"


def test_short_form_nickname_resolves_bill_to_william():
    m = match_person("Bill Roe", [_sf("Roe, William", "90434")])
    assert m.status == "matched" and m.reg_number == "90434"


def test_short_form_nickname_does_not_overmatch_unrelated():
    # different person, shared surname, unrelated names must still reject
    m = match_person("Bill Roe", [_sf("Roe, Lawrence", "90444")])
    assert m.status == "no_match"

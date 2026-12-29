"""Contract tests for wt.sources.sanctions on the frozen fixture cache under
tests/fixtures/sanctions/ (no egress, no live canon). The files are synthetic and
shaped from prior knowledge of the OFAC legacy format and the CSL header; the kickoff probe
verifies the live shape and a departure is a SchemaMismatch STOP, pinned here."""
import csv
import pathlib

import pytest

from wt.sources._base.rawcache import SchemaMismatch, cache_fetch
from wt.sources.sanctions import run_sanctions as rs
from wt.sources.sanctions import sanctions_parse as sp
from wt.sources.sanctions.sanctions_client import OFAC_BASE, OFAC_SLS_BASE, SanctionsClient

FIX = pathlib.Path(__file__).parent / "fixtures" / "sanctions"
RAW = FIX / "raw"


def _client():
    return SanctionsClient(fetch=cache_fetch(RAW), min_interval=0, sleep=lambda s: None)


def test_urls_are_pinned_and_the_sls_base_is_the_default():
    # The keyboard probe of 2026-09-30: the SLS served all six OFAC files; the treasury.gov
    # legacy base served the SDN set and returned 404 for cons_prim.csv.
    s = SanctionsClient()
    assert s.ofac_url("sdn", 1) == OFAC_SLS_BASE + "/ADD.CSV"
    assert s.ofac_url("cons", 0).endswith("/exports/CONS_PRIM.CSV")
    assert s.csl_url.startswith("https://data.trade.gov/")
    c = SanctionsClient(ofac_base=OFAC_BASE)
    assert c.ofac_url("sdn", 0) == "https://www.treasury.gov/ofac/downloads/sdn.csv"
    assert c.ofac_url("cons", 2) == "https://www.treasury.gov/ofac/downloads/cons_alt.csv"


def test_the_live_eof_trailer_is_skipped_and_nothing_else_is():
    files = _client().ofac_list("sdn")
    assert all(f.endswith("\n\x1a") for f in files)   # the fixture carries the live shape
    assert len(sp.parse_ofac(*files, list_name="sdn")) == 4
    with pytest.raises(SchemaMismatch, match="1 fields, expected 12"):
        sp.parse_ofac(files[0][:-1] + "X", "", "")      # any other one-field row still STOPs


def test_norm_strips_legal_forms_and_punctuation():
    assert sp.norm("Fixture Trading Company, LLC") == "fixture trading"
    assert sp.norm("DOE, Jonathan") == "doe jonathan" == sp.norm("Jonathan Doe")
    assert sp.core_tokens("The IRGC") == frozenset({"irgc"})


def test_parse_ofac_joins_aliases_addresses_and_programs():
    e = sp.parse_ofac(*_client().ofac_list("sdn"), list_name="sdn")
    assert set(e) == {"10001", "10002", "10003", "10004"}
    assert e["10001"]["programs"] == ["IRGC", "SDGT", "NPWMD"]
    assert e["10001"]["aliases"] == [{"type": "a.k.a.", "name": "IRGC"}]
    assert e["10001"]["addresses"][0]["country"] == "Iran"
    assert e["10003"]["sdn_type"] == "individual" and e["10003"]["title"] == "Director"
    assert e["10004"]["vessel"]["vess_owner"] == "FIXTURE TRADING COMPANY LLC"
    assert e["10002"]["sdn_type"] == "unknown"          # "-0-" type on an entity row


def test_ofac_shape_departures_are_stops():
    bad = (FIX / "bad_sdn.csv").read_text(encoding="utf-8")
    with pytest.raises(SchemaMismatch, match="fields, expected 12"):
        sp.parse_ofac(bad, "", "")
    prim = _client().ofac_list("sdn")[0]
    with pytest.raises(SchemaMismatch, match="no rows"):
        sp.parse_ofac(prim, "", "")
    with pytest.raises(SchemaMismatch, match="no primary row"):
        sp.parse_ofac(prim, '99999,1,"x","y","z","-0-"\r\n', '10001,1,"a.k.a.","X","-0-"\r\n')


def test_parse_csl_requires_the_header_columns():
    entries = sp.parse_csl(_client().csl())
    assert [e["name"] for e in entries] == ["FIXTURE ELECTRONICS CO.", "FIXTURE TRADING COMPANY LLC"]
    assert entries[0]["source"].startswith("Entity List") and entries[0]["sdn_type"] == "entity"
    assert entries[0]["aliases"][1]["name"] == "FIXTURE ELEC"
    assert entries[1]["entity_number"] == "10002"        # the OFAC ent_num rides in the CSL
    with pytest.raises(SchemaMismatch, match="header lacks"):
        sp.parse_csl("id,label\n1,x\n")


def test_screen_classes_exact_alias_tokens_and_none():
    e = sp.parse_ofac(*_client().ofac_list("sdn"), list_name="sdn")
    idx = sp.build_index(e)
    rows = sp.screen([("O1", "Fixture Trading Company"), ("P1", "Jon Doe"),
                      ("Q", "Islamic Revolutionary Guard"), ("N", "Unrelated Widgets Inc")], idx)
    by = {(r["label"], r["match"]): r for r in rows}
    assert by[("O1", "exact")]["entry"] == "ofac:sdn:10002"
    assert by[("P1", "alias")]["matched_name"] == "DOE, Jonathan"
    assert by[("Q", "tokens")]["programs"] == "IRGC;SDGT;NPWMD"
    assert by[("N", "none")]["entry"] == ""
    # a single-token query never token-matches (namesake trap): only exact or alias
    assert [r["match"] for r in sp.screen([("x", "Fixture")], idx)] == ["none"]


def test_resolve_demo_holds_the_lists_and_stages_the_screen(tmp_path):
    assert rs.main(["--resolve-demo", "--outdir", str(tmp_path)]) == 0
    out = tmp_path / "resolve_demo"
    assert (out / "sdn.csv").exists() and (out / "consolidated.csv").exists()
    with open(out / "screen_results.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    matches = {(r["label"], r["list"], r["match"]) for r in rows}
    assert ("O1", "sdn", "exact") in matches and ("O1", "csl", "exact") in matches
    assert ("O4", "cons", "alias") in matches
    assert ("O2", "csl", "exact") in matches            # "Co." is a legal form, stripped
    assert ("P1", "sdn", "exact") in matches            # "DOE, Jonathan" against "Jonathan Doe"
    assert ("O3", "", "none") in matches
    assert len([r for r in rows if r["label"] == "O1"]) == 2       # one row per list hit, no 'none'
    listing_files = list(out.glob("listing_*.csv"))
    assert len(listing_files) == 1
    with open(listing_files[0], newline="", encoding="utf-8") as f:
        listing = list(csv.DictReader(f))
    assert len(listing) == 7 and all(r["sha256"] for r in listing)
    with open(out / "search_log.csv", newline="", encoding="utf-8") as f:
        log = list(csv.DictReader(f))
    assert {r["verdict"] for r in log} == {"ok", "empty"}
    assert (out / "counts.json").exists() and (out / "RUN_DIGEST.md").exists()


def test_probe_finds_the_known_answer_and_a_miss_is_exit_2(tmp_path):
    assert rs.main(["--probe", "--from-raw", str(RAW)]) == 0
    assert rs.main(["--probe", "--from-raw", str(RAW), "--probe-name", "NOBODY HERE"]) == 2


def test_ofac_base_flag_switches_the_urls_the_driver_requests():
    # The fixture cache holds the default (SLS) URLs, so the legacy flag asks for a URL the
    # cache does not hold: a STOP naming the legacy path, never an empty list.
    with pytest.raises(RuntimeError, match="treasury.gov/ofac/downloads/sdn.csv"):
        rs.main(["--probe", "--from-raw", str(RAW), "--ofac-base", "legacy"])


def _entry(ent, name, aliases=()):
    return {"list": "sdn", "ent_num": ent, "name": name, "aliases": [{"name": a} for a in aliases],
            "sdn_type": "individual", "programs": ["UKRAINE-EO13660"], "source": "OFAC"}


def test_the_screen_matches_on_every_reading_of_a_native_script_name():
    # one key cannot hold both the per-word and the whole-name Ukrainian reading,
    # so the screen indexes and queries every reading (names.norm_keys).
    idx = sp.build_index({"1": _entry("1", "Олег Іванович"),
                          "2": _entry("2", "Газпром Нефть і"),
                          "3": _entry("3", "Токаев")})
    by = {(r["label"], r["match"]): r for r in sp.screen(
        [("U", "Oleh Ivanovych"), ("S", "Gazprom Neft"), ("T", "Tokayev")], idx)}
    assert by[("U", "exact")]["entry"] == "ofac:sdn:1"
    assert by[("S", "tokens")]["entry"] == "ofac:sdn:2"     # a stray і does not re-read Газпром
    assert by[("T", "exact")]["entry"] == "ofac:sdn:3"
    rows = sp.screen([("U", "Oleh Ivanovych")], idx)
    assert len(rows) == 1                                    # one entry, reported once


@pytest.mark.parametrize("query,listed", [
    ("Ali Reza Sample", "SAMPLE, Alireza"),
    ("Alireza Sample", "SAMPLE, Ali Reza"),
    ("Wei Guo Sample", "SAMPLE, Weiguo"),
    ("Fern Vale Shipping", "FERNVALE SHIPPING CO"),
])
def test_the_screen_finds_a_name_whose_word_breaks_differ(query, listed):
    # the keys compare whole words, so each of these answered `none` before 2026-12-29
    rows = sp.screen([("Q", query)], sp.build_index({"1": _entry("1", listed), "2": _entry("2", "DOE, Jane")}))
    assert [(r["match"], r["entry"]) for r in rows] == [("joined", "ofac:sdn:1")]
    rows = sp.screen([("Q", query)], sp.build_index({"1": _entry("1", "DOE, Jane", [listed])}))
    assert [r["match"] for r in rows] == ["joined"]                 # an alias counts as the name does


def test_a_joined_match_hides_no_other_lead():
    idx = sp.build_index({"1": _entry("1", "SAMPLE, Ali Reza"), "2": _entry("2", "SAMPLE, Alireza"),
                          "3": _entry("3", "SAMPLE, Alireza Hossein")})
    got = {(r["match"], r["entry"]) for r in sp.screen([("Q", "Ali Reza Sample")], idx)}
    assert got == {("exact", "ofac:sdn:1"), ("joined", "ofac:sdn:2")}
    got = {(r["match"], r["entry"]) for r in sp.screen([("Q", "Alireza Sample")], sp.build_index(
        {"1": _entry("1", "SAMPLE, Ali Reza"), "3": _entry("3", "SAMPLE, Alireza Hossein")}))}
    assert got == {("joined", "ofac:sdn:1"), ("tokens", "ofac:sdn:3")}

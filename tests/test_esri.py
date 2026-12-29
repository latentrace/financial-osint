"""Contract tests for wt.sources.esri: the pinned ArcGIS client, the owner screen and
the driver, on the synthetic fixture under tests/fixtures/esri/ (no egress, no live canon)."""
import csv
import importlib.util
import json
import pathlib

import pytest

from wt.sources._base.rawcache import fixture_fetch
from wt.sources.esri import esri_parse as ep
from wt.sources.esri import run_esri as rx
from wt.sources.esri.esri_client import (CapExceeded, CountMismatch, EsriClient, PinBreach, info_url,
                                         query_url)

FIX = pathlib.Path(__file__).parent / "fixtures" / "esri"
_spec = importlib.util.spec_from_file_location("esri_fixture_build", FIX / "_build.py")
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)
URL = rx.DEMO_LAYER["url"]
HOST = "gis.example.org"


def _client(mapping):
    data = {k: json.dumps(v) for k, v in mapping.items()}
    return EsriClient({HOST}, fetch=fixture_fetch(data), min_interval=0, sleep=lambda s: None)


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------- parse ----------

def test_layer_metadata_summarizes_with_the_custodians_edit_stamp():
    s = ep.summarize(build.INFO)
    assert s["object_id_field"] == "OBJECTID" and s["max_record_count"] == 2
    assert s["last_edit"] == "2026-09-07"
    with pytest.raises(ep.SchemaMismatch):
        ep.summarize({"name": "x"})
    with pytest.raises(ep.EsriError):
        ep.summarize({"error": {"code": 498, "message": "Invalid token"}})


def test_coded_values_and_dates_decode_and_an_unlabelled_code_is_kept_and_named():
    book = ep.codebook(build.INFO)
    row, unmapped = ep.decode(build.RECORDS[1]["attributes"], build.INFO, book)
    assert row["USE_CODE"] == "Commercial" and row["SALE_DATE"] == "2024-01-01" and not unmapped
    row, unmapped = ep.decode(build.RECORDS[6]["attributes"], build.INFO, book)
    assert row["USE_CODE"] == "9" and unmapped == [("USE_CODE", "9")]


def test_query_tokens_are_letters_and_digits_only():
    assert ep.query_tokens("Juniper Ridge Holdings LLC") == ["holdings", "juniper", "ridge"]
    toks = ep.query_tokens("O'Dowd'; DROP TABLE parcels-- Holdings")
    assert all(t.isalnum() for t in toks) and "o" not in toks
    assert ep.query_tokens("Yılmaz İnşaat Holdings") == ["holdings", "insaat", "yilmaz"]


def test_the_owner_where_carries_no_quote_but_its_delimiters():
    toks = ep.query_tokens("O'Dowd'; DROP TABLE parcels-- Holdings")
    where = ep.owner_where(["OWNER_NAME1", "OWNER_NAME2"], toks)
    assert where.count("'") == 2 * 2 * len(toks)
    assert ";" not in where and "--" not in where
    with pytest.raises(ValueError):
        ep.owner_where(["OWNER; DROP"], ["abc"])
    with pytest.raises(ValueError):
        ep.owner_where(["OWNER"], ["a'b"])


def test_classify_keeps_the_name_and_drops_a_substring_hit():
    assert ep.classify("Juniper Ridge Holdings LLC", ["JUNIPER RIDGE HOLDINGS LLC"]) == "exact"
    assert ep.classify("Juniper Ridge Holdings LLC", ["JUNIPER RIDGE HOLDINGS II LLC"]) == "tokens"
    assert ep.classify("Juniper Ridge Holdings LLC", ["SMYTHE JOHN", "JUNIPER RIDGE HOLDINGS LLC"]) == "exact"
    assert ep.classify("Juniper Ridge Holdings LLC", ["JUNIPERS RIDGE HOLDINGS INC"]) is None


def test_classify_keeps_a_name_whose_word_breaks_differ():
    # LIKE '%FERN%' AND LIKE '%VALE%' returns FERNVALE, and the whole-word keys then dropped it
    assert ep.classify("Fern Vale Shipping LLC", ["FERNVALE SHIPPING LLC"]) == "joined"
    assert ep.classify("Fern Vale Shipping LLC", ["FERNVALE SHIPPING LLC", "FERN VALE SHIPPING LLC"]) == "exact"
    assert ep.classify("Fern Vale Shipping LLC", ["FERNVALE SHIPPING OF OHIO LLC"]) is None


def test_the_draft_entry_suggests_fields_and_leaves_the_probe_to_a_person():
    draft = ep.suggest_entry(URL, ep.summarize(build.INFO))
    assert draft["owner_fields"] == ["OWNER_NAME1", "OWNER_NAME2"]
    assert draft["parcel_field"] == "PARCEL_ID" and draft["situs_fields"] == ["SITUS_ADDR"]
    assert draft["probe"] == {"where": "", "field": "", "contains": ""}
    assert rx.entry_problems(draft)


# ---------- client ----------

def test_a_request_off_the_pinned_hosts_is_a_pin_breach():
    c = _client(build.demo_responses())
    with pytest.raises(PinBreach):
        c.info("https://evil.example.com/arcgis/rest/services/X/MapServer/0")
    with pytest.raises(PinBreach):
        c.info(URL.replace("https://", "http://"))


def test_records_reconcile_and_batch_by_the_layer_limit():
    c = _client(build.demo_responses())
    where = ep.owner_where(rx.DEMO_LAYER["owner_fields"], ep.query_tokens("Juniper Ridge Holdings LLC"))
    n, ids, feats = c.records(URL, where, "OBJECTID", 2)
    assert n == 4 and ids == [1, 2, 4, 6] and len(feats) == 4
    feature_calls = [k for k, _ in c.calls if "objectIds=" in k]
    assert len(feature_calls) == 2


def test_a_short_page_is_a_count_stop():
    m = build.demo_responses()
    k, _ = build._features([4, 6])
    m[k] = {"features": [build.RECORDS[4]]}
    where = ep.owner_where(rx.DEMO_LAYER["owner_fields"], ep.query_tokens("Juniper Ridge Holdings LLC"))
    with pytest.raises(CountMismatch):
        _client(m).records(URL, where, "OBJECTID", 2)


def test_a_count_that_disagrees_with_the_ids_is_a_count_stop():
    m = build.demo_responses()
    where = ep.owner_where(rx.DEMO_LAYER["owner_fields"], ep.query_tokens("Juniper Ridge Holdings LLC"))
    m[query_url(URL, {"where": where, "returnCountOnly": "true", "f": "json"})] = {"count": 5}
    with pytest.raises(CountMismatch):
        _client(m).records(URL, where, "OBJECTID", 2)


def test_a_capped_id_list_is_a_stop():
    m = {query_url(URL, {"where": "1=1", "returnIdsOnly": "true", "f": "json"}):
         {"objectIdFieldName": "OBJECTID", "objectIds": [1], "exceededTransferLimit": True}}
    with pytest.raises(CapExceeded):
        _client(m).ids(URL, "1=1")


def test_a_failing_batch_is_halved_down_to_single_records():
    m = build.demo_responses()
    k, _ = build._features([1, 2])
    m[k] = {"error": {"code": 500, "message": "Query failed"}}
    for i in (1, 2, 4, 6):        # the halved size holds for the rest of the run, as in ezesri
        k, v = build._features([i])
        m[k] = v
    where = ep.owner_where(rx.DEMO_LAYER["owner_fields"], ep.query_tokens("Juniper Ridge Holdings LLC"))
    n, ids, feats = _client(m).records(URL, where, "OBJECTID", 2)
    assert sorted(f["attributes"]["OBJECTID"] for f in feats) == [1, 2, 4, 6]


# ---------- driver ----------

def test_resolve_demo_screens_owners_and_keeps_layer_text_out_of_the_digest(tmp_path):
    assert rx.main(["--resolve-demo", "--outdir", str(tmp_path)]) == 0
    out = tmp_path / "resolve_demo"
    hits = _read(out / "hits.csv")
    kept = {(h["label"], h["object_id"], h["match"]) for h in hits if h["match"] in ("exact", "tokens")}
    assert kept == {("demo-1", "1", "exact"), ("demo-1", "2", "tokens"), ("demo-1", "6", "exact")}
    assert {h["label"]: h["match"] for h in hits if h["label"] == "demo-2"} == {"demo-2": "held"}
    assert all("objectIds=" in h["record_url"] and "f=html" in h["record_url"] for h in hits if h["record_url"])
    recs = {r["_object_id"]: r for r in _read(out / "records.csv")}
    assert recs["1"]["USE_CODE"] == "Commercial" and recs["1"]["SALE_DATE"] == "2024-01-01"
    assert "4" not in recs
    digest = (out / "RUN_DIGEST.md").read_text(encoding="utf-8")
    assert "JUNIPER" not in digest.upper() and "IGNORE PREVIOUS" not in digest.upper()
    assert any(r["source"] == "esri" for r in _read(out / "search_log.csv"))
    assert list(out.glob("listing_*.csv"))


def test_a_name_the_layer_caps_is_recorded_and_the_screen_goes_on():
    m = build.demo_responses()
    toks = ep.query_tokens("Wide Spread Common Name")
    where = ep.owner_where(rx.DEMO_LAYER["owner_fields"], toks)
    m[query_url(URL, {"where": where, "returnCountOnly": "true", "f": "json"})] = {"count": 5000}
    m[query_url(URL, {"where": where, "returnIdsOnly": "true", "f": "json"})] = {
        "objectIdFieldName": "OBJECTID", "objectIds": [1], "exceededTransferLimit": True}
    names = [("wide", "Wide Spread Common Name"), ("demo-1", "Juniper Ridge Holdings LLC")]
    hits, records, notes = rx.screen(_client(m), dict(rx.DEMO_LAYER), names)
    assert {h["label"]: h["match"] for h in hits if h["label"] == "wide"} == {"wide": "capped"}
    assert any(h["label"] == "demo-1" and h["match"] == "exact" for h in hits)


def test_inspect_drafts_an_entry_and_refuses_a_url_that_is_not_a_layer(tmp_path):
    rc = rx.main(["--inspect", URL, "--from-raw", str(FIX / "raw"), "--outdir", str(tmp_path)])
    assert rc == 0
    draft = json.loads(next(tmp_path.glob("inspect/*/entry.draft.json")).read_text(encoding="utf-8"))
    assert draft["owner_fields"] == ["OWNER_NAME1", "OWNER_NAME2"] and draft["last_edit_at_read"] == "2026-09-07"
    assert rx.main(["--inspect", "https://gis.example.org/arcgis/rest/services/Parcels/MapServer",
                    "--outdir", str(tmp_path)]) == 2
    assert rx.main(["--inspect", URL.replace("https", "http"), "--outdir", str(tmp_path)]) == 2


def _registry(tmp_path, **probe):
    entry = dict(rx.DEMO_LAYER)
    entry.pop("id")
    entry["probe"] = dict(entry["probe"], **probe)
    path = tmp_path / "layers.json"
    path.write_text(json.dumps({"layers": {"demo-parcels": entry}}), encoding="utf-8")
    return path


def test_the_probe_hits_on_the_held_record_and_a_miss_is_a_stop(tmp_path):
    reg = _registry(tmp_path)
    args = ["--layer", "demo-parcels", "--probe", "--registry", str(reg), "--from-raw", str(FIX / "raw"),
            "--outdir", str(tmp_path)]
    assert rx.main(args) == 0
    reg = _registry(tmp_path, contains="NOT THERE")
    assert rx.main(args) == 2


def test_an_unpinned_layer_and_an_entry_without_a_probe_are_refused(tmp_path):
    reg = _registry(tmp_path)
    assert rx.main(["--layer", "other", "--probe", "--registry", str(reg)]) == 2
    bad = tmp_path / "bad.json"
    entry = dict(rx.DEMO_LAYER, probe={"where": "", "field": "", "contains": ""})
    bad.write_text(json.dumps({"layers": {"x": entry}}), encoding="utf-8")
    assert rx.main(["--list-layers", "--registry", str(bad)]) == 2


def test_every_shipped_registry_entry_is_complete_and_lists(capsys):
    layers = rx.load_registry()
    assert layers, "the shipped registry pins at least one layer"
    for lid, entry in layers.items():
        assert not rx.entry_problems(entry), lid
        assert entry["catalogue"] == "ASSET-12" and entry.get("read")
    assert rx.main(["--list-layers"]) == 0
    out = capsys.readouterr().out
    assert all(lid in out for lid in layers)


def test_an_empty_registry_says_so(tmp_path, capsys):
    empty = tmp_path / "layers.json"
    empty.write_text(json.dumps({"layers": {}}), encoding="utf-8")
    assert rx.main(["--list-layers", "--registry", str(empty)]) == 0
    assert "no layer pinned yet" in capsys.readouterr().out

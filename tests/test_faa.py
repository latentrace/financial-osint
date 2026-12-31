"""Contract tests for wt.sources.faa on the frozen fixture ZIP under tests/fixtures/faa/
(no egress, no live canon). The ZIP is synthetic and shaped from prior knowledge of the
releasable database layout; the kickoff probe verifies the live shape and a departure is a
SchemaMismatch STOP, pinned here."""
import csv
import importlib.util
import io
import pathlib
import zipfile

import pytest

from wt.sources._base.rawcache import SchemaMismatch, cache_fetch
from wt.sources.faa import faa_parse as fp
from wt.sources.faa import run_faa as rf
from wt.sources.faa.faa_client import FAAClient

FIX = pathlib.Path(__file__).parent / "fixtures" / "faa"
RAW = FIX / "raw"


def _builder():
    spec = importlib.util.spec_from_file_location("faa_build", FIX / "_build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _records():
    c = FAAClient(fetch=cache_fetch(RAW), min_interval=0, sleep=lambda s: None)
    return fp.parse_registry(fp.read_members(c.registry_zip()))


def test_parse_reads_the_padded_files_and_joins_the_model_reference():
    recs = _records()
    assert [r["n_number"] for r in recs] == ["N11", "N123AB", "N456CD", "N789EF"]
    r = recs[0]
    assert r["name"] == "FEDERAL AVIATION ADMINISTRATION" and r["registrant_type"] == "Government"
    assert r["manufacturer"] == "GULFSTREAM AEROSPACE" and r["model"] == "GVI (G650ER)"
    assert r["last_action_date"] == "2025-01-01" and r["expiration_date"] == "2032-06-30"
    assert r["mode_s_hex"] == "A00001" and r["serial_number"] == "6490"
    assert recs[2]["other_names"] == "FIXTURE HOLDINGS LP"


def test_vehicle_hints_mark_llc_trustee_and_manager_registrants():
    recs = {r["n_number"]: r for r in _records()}
    assert recs["N123AB"]["vehicle_hint"] == "llc"
    assert recs["N456CD"]["vehicle_hint"] == "trustee"
    assert recs["N789EF"]["vehicle_hint"] == "" and recs["N11"]["vehicle_hint"] == ""
    assert fp.vehicle_hint("ACME LEASING CORP", "3") == "manager"


def test_shape_departures_are_stops():
    b = _builder()
    with pytest.raises(SchemaMismatch, match="not a ZIP"):
        fp.read_members(b"nope")
    with pytest.raises(SchemaMismatch, match="lacks MASTER.txt"):
        fp.read_members(b.build_zip(master=None))
    bad_master = "N-NUMBER,NAME,\r\n1,X,\r\n"
    with pytest.raises(SchemaMismatch, match="header lacks"):
        fp.parse_registry(fp.read_members(b.build_zip(master=bad_master)))
    with pytest.raises(SchemaMismatch, match="no rows"):
        fp.parse_registry(fp.read_members(b.build_zip(master=b.MASTER_HEADER + "\r\n")))
    # The live ZIP of 2026-09-30 held MASTER, RESERVED, DEREG and DOCINDEX only.
    with pytest.raises(SchemaMismatch, match="lacks ACFTREF.txt"):
        fp.read_members(b.build_zip(acftref=None))


def test_members_are_read_as_utf8_with_the_live_bom_and_other_bytes_stop():
    b = _builder()
    with zipfile.ZipFile(io.BytesIO(b.build_zip())) as zf:
        assert zf.read("MASTER.txt").startswith(b"\xef\xbb\xbf")      # the live shape
    assert fp.read_members(b.build_zip())["master"].startswith("N-NUMBER,")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("MASTER.txt", b"N-NUMBER,NAME,\r\n1,CAF\xc9,\r\n")   # latin-1, not UTF-8
        zf.writestr("ACFTREF.txt", b"CODE,MFR,MODEL,\r\n")
    with pytest.raises(SchemaMismatch, match="not UTF-8"):
        fp.read_members(buf.getvalue())


def test_lookup_normalizes_the_n_prefix_and_reports_a_miss_as_none():
    out = fp.lookup(_records(), ["123ab", "N456CD", "N999ZZ"])
    assert [(k, r["name"] if r else None) for k, r in out] == [
        ("N123AB", "FIXTURE AVIATION LLC"), ("N456CD", "TVPX AIRCRAFT SOLUTIONS INC TRUSTEE"),
        ("N999ZZ", None)]


def test_owner_screen_hits_registrant_and_other_names_and_holds_single_tokens():
    recs = _records()
    rows = fp.screen_owners([("O1", "Fixture Aviation LLC"), ("O2", "Fixture Holdings"),
                             ("P1", "Jonathan Doe"), ("N", "Unrelated Widgets Inc"),
                             ("S", "Fixture")], recs)
    by = {(r["label"], r["match"]): r for r in rows}
    assert by[("O1", "exact")]["n_number"] == "N123AB"
    assert by[("O2", "exact")]["n_number"] == "N456CD"        # via OTHER NAMES(1)
    assert by[("P1", "exact")]["n_number"] == "N789EF"        # "DOE JONATHAN" order-insensitive
    assert ("N", "none") in by and ("S", "none") in by


def test_resolve_demo_holds_the_zip_and_stages_lookups_and_the_screen(tmp_path):
    assert rf.main(["--resolve-demo", "--outdir", str(tmp_path)]) == 0
    out = tmp_path / "resolve_demo"
    assert list(out.glob("ReleasableAircraft_*.zip")) and list(out.glob("listing_*.csv"))
    with open(out / "lookups.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [(r["query"], r["match"]) for r in rows] == [("N11", "record"), ("N999ZZ", "none")]
    with open(out / "owner_screen.csv", newline="", encoding="utf-8") as f:
        screen = list(csv.DictReader(f))
    assert {r["match"] for r in screen} == {"exact", "none"}
    with open(out / "search_log.csv", newline="", encoding="utf-8") as f:
        log = list(csv.DictReader(f))
    assert [r["verdict"] for r in log][:2] == ["ok", "empty"]
    assert (out / "counts.json").exists() and (out / "RUN_DIGEST.md").exists()


def test_probe_over_a_held_zip_hits_and_misses(tmp_path):
    b = _builder()
    z = tmp_path / "held.zip"
    z.write_bytes(b.build_zip())
    assert rf.main(["--probe", "--zip", str(z)]) == 0
    assert rf.main(["--probe", "--zip", str(z), "--probe-n", "N123AB"]) == 2


def test_owner_screen_matches_on_every_reading_of_a_native_script_name():
    rec = dict(_records()[0], name="ТОВ «Альфа Авіа»", other_names="", n_number="N555UA")
    rows = fp.screen_owners([("A", "Alfa Avia"), ("B", "Alfa Avia LLC")], [rec])
    by = {(r["label"], r["match"]): r for r in rows}
    assert by[("A", "exact")]["n_number"] == "N555UA"
    assert by[("B", "exact")]["n_number"] == "N555UA"


def test_owner_screen_finds_a_name_whose_word_breaks_differ():
    rec = dict(_records()[0], name="FERNVALE AVIATION LLC", other_names="ALIREZA SAMPLE", n_number="N556UA")
    rows = fp.screen_owners([("A", "Fern Vale Aviation LLC"), ("B", "Ali Reza Sample"), ("C", "Ferndale Aviation")],
                            [rec])
    assert [(r["label"], r["match"]) for r in rows] == [("A", "joined"), ("B", "joined"), ("C", "none")]
    assert rows[0]["n_number"] == "N556UA"

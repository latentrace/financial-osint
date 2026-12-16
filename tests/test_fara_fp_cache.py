"""A FARA job (2026-09-10): the whole-set foreign-principal cache mode.

Frozen synthetic sessions only: zero network, zero sleeps (min_interval=0).
Covers the flaky-404 path the live endpoint is known for (alternating 404/200),
a 404 that persists past every try (an EMPTY file with tries recorded, never a
missing file), resumability (a second pass makes zero calls), the errors
ledger on a transport exhaust, and the flat CSV built from the cache."""
import csv
import json

import pytest
import requests

from wt.sources.fara import fara_client
from wt.sources.fara.run_fara_fp_cache import (
    build_csv, cache_all, load_registrants, run_probe)


class _Resp:
    def __init__(self, status, payload=None):
        self.status_code = status
        self._payload = payload
        self.headers = {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            err = requests.HTTPError(f"{self.status_code}")
            err.response = self
            raise err


class _Sess:
    """Scripted per-URL responses: {reg: [status, ...]} popped in order;
    a 200 serves the ORDS envelope for that registrant."""

    def __init__(self, script, rows):
        self.headers = {}
        self.script = {k: list(v) for k, v in script.items()}
        self.rows = rows
        self.calls = []

    def get(self, url, timeout=None, **kw):
        reg = url.rsplit("/", 1)[-1]
        self.calls.append(reg)
        status = self.script[reg].pop(0)
        if status == 200:
            return _Resp(200, {"FP": {"ROW": self.rows.get(reg, [])}})
        return _Resp(status, {"Success": False})


def _client(sess):
    """Frozen transport with pacing AND the 429/503 Retry-After backoff silenced
    (the injectable BaseClient sleep), so the 503-storm tests take no wall clock."""
    c = fara_client.FaraClient(min_interval=0, session=sess)
    c._sleep = lambda d: None
    return c


def _fp(reg, name, country):
    return {"REG_NUMBER": reg, "FP_NAME": name, "COUNTRY_NAME": country}


ROWS = {"90432": [_fp("90432", "REPUBLIC OF EXAMPLE, MINISTRY OF TRADE", "EXAMPLE"),
                 _fp("90432", "ACME HOLDINGS PLC", "UNITED KINGDOM")],
        "90431": [_fp("90431", "GOVERNMENT OF ELSEWHERE", "ELSEWHERE")]}


def _regs_file(tmp_path, regs):
    p = tmp_path / "registrants_active.json"
    p.write_text(json.dumps([{"Registration_Number": int(r), "Name": n}
                             for r, n in regs]), encoding="utf-8")
    return p


def test_load_registrants_reads_the_served_list(tmp_path):
    p = _regs_file(tmp_path, [("90432", "Example Partners"), ("90431", "Sample Advisors")])
    regs = load_registrants(p)
    assert regs == [("90432", "Example Partners"), ("90431", "Sample Advisors")]


def test_cache_records_rows_tries_and_persisting_404_as_empty_file(tmp_path):
    # 90432: 404, 404, 200 (the live flake); 90431: 200 first try;
    # 90439: 404 on every one of the eight tries -> empty list, tries 8, file present.
    sess = _Sess({"90432": [404, 404, 200], "90431": [200], "90439": [404] * 8}, ROWS)
    client = _client(sess)
    regs = [("90432", "Example Partners"), ("90431", "Sample Advisors"), ("90439", "Ghost LLC")]
    outdir = tmp_path / "fp_cache"
    summary = cache_all(regs, outdir, client=client)

    assert summary["cached"] == 3 and summary["errors"] == 0
    b = json.loads((outdir / "90432.json").read_text(encoding="utf-8"))
    assert b["reg_number"] == "90432" and b["registrant_name"] == "Example Partners"
    assert [r["FP_NAME"] for r in b["rows"]] == [
        "REPUBLIC OF EXAMPLE, MINISTRY OF TRADE", "ACME HOLDINGS PLC"]
    assert b["tries"] == 3 and b["statuses"] == [404, 404, 200]
    assert b["fetched_at"].endswith("Z")
    a = json.loads((outdir / "90431.json").read_text(encoding="utf-8"))
    assert a["tries"] == 1 and len(a["rows"]) == 1
    g = json.loads((outdir / "90439.json").read_text(encoding="utf-8"))
    assert g["rows"] == [] and g["tries"] == 8 and g["statuses"] == [404] * 8
    assert not (outdir / "errors.jsonl").exists()


def test_cache_resumes_without_refetching(tmp_path):
    sess = _Sess({"90432": [200], "90431": [200]}, ROWS)
    client = _client(sess)
    regs = [("90432", "Example Partners"), ("90431", "Sample Advisors")]
    outdir = tmp_path / "fp_cache"
    cache_all(regs, outdir, client=client)
    assert sess.calls == ["90432", "90431"]
    # second pass: every file present -> zero HTTP calls, all counted as skipped
    summary = cache_all(regs, outdir, client=client)
    assert sess.calls == ["90432", "90431"]
    assert summary["skipped"] == 2 and summary["cached"] == 0


def test_cache_truncated_file_is_refetched(tmp_path):
    sess = _Sess({"90432": [200]}, ROWS)
    client = _client(sess)
    outdir = tmp_path / "fp_cache"
    outdir.mkdir()
    (outdir / "90432.json").write_text('{"reg_number": "90432", "rows": [', encoding="utf-8")
    summary = cache_all([("90432", "Example Partners")], outdir, client=client)
    assert summary["cached"] == 1 and sess.calls == ["90432"]
    assert json.loads((outdir / "90432.json").read_text(encoding="utf-8"))["tries"] == 1


def test_transport_exhaust_goes_to_errors_ledger_not_a_file(tmp_path):
    # a 503 storm past the client's 5 tries raises from the frozen transport
    # (HTTPError on the last try; RuntimeError on a non-error exhaust); the mode
    # records it and leaves NO cache file so a resume retries exactly that registrant
    sess = _Sess({"90432": [503] * 5, "90431": [200]}, ROWS)
    client = _client(sess)
    regs = [("90432", "Example Partners"), ("90431", "Sample Advisors")]
    outdir = tmp_path / "fp_cache"
    summary = cache_all(regs, outdir, client=client, max_consecutive_errors=3)
    assert summary["errors"] == 1 and summary["cached"] == 1
    assert not (outdir / "90432.json").exists() and (outdir / "90431.json").exists()
    ledger = [json.loads(l) for l in
              (outdir / "errors.jsonl").read_text(encoding="utf-8").splitlines()]
    assert ledger[0]["reg_number"] == "90432" and "HTTPError: 503" in ledger[0]["error"]


def test_consecutive_errors_stop_the_loop(tmp_path):
    sess = _Sess({"1": [503] * 5, "2": [503] * 5, "3": [200]}, ROWS)
    client = _client(sess)
    regs = [("1", "A"), ("2", "B"), ("3", "C")]
    summary = cache_all(regs, tmp_path / "fp_cache", client=client,
                        max_consecutive_errors=2)
    assert summary["stopped"] is True and summary["errors"] == 2
    assert "3" not in sess.calls              # the loop stopped before the third


def test_build_csv_flattens_the_cache(tmp_path):
    sess = _Sess({"90432": [200], "90431": [200], "90439": [404] * 8}, ROWS)
    client = _client(sess)
    regs = [("90432", "Example Partners"), ("90431", "Sample Advisors"), ("90439", "Ghost LLC")]
    outdir = tmp_path / "fp_cache"
    cache_all(regs, outdir, client=client)
    out = tmp_path / "fp_active_all.csv"
    n = build_csv(outdir, regs, out)
    with open(out, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert n == 3 and len(rows) == 3
    assert rows[0] == {"reg_number": "90431", "registrant_name": "Sample Advisors",
                       "foreign_principal": "GOVERNMENT OF ELSEWHERE", "country": "ELSEWHERE"}
    assert {r["reg_number"] for r in rows} == {"90431", "90432"}   # 90439 empty: no row


def test_probe_returns_rows_and_prints_ascii(tmp_path, capsys):
    sess = _Sess({"90432": [404, 200]}, ROWS)
    client = _client(sess)
    rows = run_probe(client, "90432")
    assert len(rows) == 2 and rows[0]["COUNTRY_NAME"] == "EXAMPLE"
    out = capsys.readouterr().out
    assert "90432" in out and "tries=2" in out and out.isascii()


def test_module_main_is_wired_but_needs_both_flags():
    from wt.sources.fara import run_fara_fp_cache
    with pytest.raises(SystemExit):
        run_fara_fp_cache.main(["--fp-cache", "x"])       # --regs-from is required

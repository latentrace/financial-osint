"""The held-capture check and the capture register (wt/dossier/web_capture.py).

Every WACZ here is built in tmp_path from the format's own layout. The summary is shaped from
Scoop's ``summary()`` as its source reads at 1a5c5178, not from a run.
"""
import csv
import hashlib
import json
import zipfile
from datetime import datetime, timezone

import pytest

from tools import web_capture as cli
from wt.dossier import cdp_capture as cdp
from wt.dossier import web_capture as wc

URL = "https://www.example.com/"
TOKEN = "sk-signing-token-PLANTED"
ADDRESS = "203.0.113.77"
# Planted Windows home path, split at the colon: an export check cannot tell it from a real one.
LOCAL = "C:" "\\Users\\someone\\captures"
STATES = ["INIT", "SETUP", "CAPTURE", "COMPLETE", "PARTIAL", "FAILED", "RECONSTRUCTED"]
NOW = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)


def _sha(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def make_wacz(path, *, state=3, capture_ip=None, extras_key="extras", tamper=None, drop=None,
              digest=True, extra_member=None, warc=True, url=URL, recorder=None):
    members = {
        "indexes/index.cdx": b"com,example)/ 20261209120000 {}\n",
        "pages/pages.jsonl": (json.dumps({"format": "json-pages-1.0", "id": "pages"}) + "\n"
                              + json.dumps({"id": "1", "url": url, "ts": "2026-12-09T12:00:00Z"})
                              + "\n").encode("utf-8"),
    }
    if warc:
        members["archive/data.warc.gz"] = b"WARC/1.1 not a real record, only bytes to hash\n" * 40
    resources = [{"name": n.rsplit("/", 1)[-1], "path": n, "hash": _sha(b), "bytes": len(b)}
                 for n, b in sorted(members.items())]
    own = {"state": state, "states": STATES,
           "provenanceInfo": {"captureIp": capture_ip, "osName": "Windows"} if capture_ip else None}
    if recorder is not None:
        own["recorder"] = recorder
    package = {"profile": "data-package", "wacz_version": "1.1.1", "software": "test-writer 0.0",
               "created": "2026-12-09T12:00:01Z", "mainPageUrl": url,
               "mainPageDate": "2026-12-09T12:00:00Z", "resources": resources}
    if extras_key:
        package[extras_key] = own
    else:
        package.update(own)
    package_bytes = json.dumps(package).encode("utf-8")
    if tamper:
        members[tamper] = members[tamper] + b"x"
    if drop:
        del members[drop]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(name, data)
        zf.writestr(wc.PACKAGE, package_bytes)
        if digest:
            zf.writestr(wc.DIGEST, json.dumps({"path": wc.PACKAGE, "hash": _sha(package_bytes)}))
        if extra_member:
            zf.writestr(extra_member, b"added later")
    return path


def scoop_summary(state=3, url=URL):
    return {
        "state": state, "states": STATES, "targetUrl": url, "targetUrlResolved": url,
        "targetUrlIsWebPage": True, "targetUrlContentType": "text/html; charset=UTF-8",
        "startedAt": "2026-12-09T12:00:00.000Z",
        "options": {"signingToken": TOKEN, "signingUrl": "https://signer.invalid/sign",
                    "ytDlpPath": LOCAL + "\\yt-dlp.exe", "provenanceSummary": True},
        "exchangeUrls": [url, url + "style.css", url + "favicon.ico"],
        "attachments": {"screenshot": "screenshot.png", "provenanceSummary": "provenance-summary.html"},
        "provenanceInfo": {"captureIp": ADDRESS, "osName": "Windows", "options": {"x": LOCAL}},
        "pageInfo": {"title": "Example Domain"},
        "steps": [{"name": "intercepter", "path": LOCAL}],
    }


# --- verify ---------------------------------------------------------------------------------

def test_a_whole_package_verifies(tmp_path):
    rep = wc.verify(make_wacz(tmp_path / "a.wacz"))
    assert rep.ok and not rep.warnings
    assert (rep.resources, rep.warcs, rep.pages) == (3, 1, [(URL, "2026-12-09T12:00:00Z")])
    assert rep.state == "COMPLETE" and rep.wacz_version == "1.1.1"
    assert rep.sha256 == hashlib.sha256((tmp_path / "a.wacz").read_bytes()).hexdigest()


def test_a_changed_member_is_named(tmp_path):
    rep = wc.verify(make_wacz(tmp_path / "a.wacz", tamper="archive/data.warc.gz"))
    assert not rep.ok
    assert "hash differs: archive/data.warc.gz" in rep.problems
    assert "size differs: archive/data.warc.gz" in rep.problems


def test_a_missing_member_is_named(tmp_path):
    rep = wc.verify(make_wacz(tmp_path / "a.wacz", drop="indexes/index.cdx"))
    assert rep.problems == ["listed but missing: indexes/index.cdx"]


def test_a_package_file_edited_after_the_digest_fails(tmp_path):
    src = make_wacz(tmp_path / "a.wacz")
    out = tmp_path / "b.wacz"
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(out, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == wc.PACKAGE:
                data = data.replace(b"test-writer 0.0", b"test-writer 9.9")
            zout.writestr(item.filename, data)
    rep = wc.verify(out)
    assert rep.problems == ["%s does not match %s" % (wc.DIGEST, wc.PACKAGE)]


def test_a_package_with_no_warc_holds_no_capture(tmp_path):
    rep = wc.verify(make_wacz(tmp_path / "a.wacz", warc=False))
    assert any("no WARC" in p for p in rep.problems)


def test_an_unlisted_member_and_a_missing_digest_are_notes_not_failures(tmp_path):
    rep = wc.verify(make_wacz(tmp_path / "a.wacz", digest=False, extra_member="raw/late.bin"))
    assert rep.ok
    assert any("raw/late.bin" in w for w in rep.warnings)
    assert any(wc.DIGEST in w for w in rep.warnings)


@pytest.mark.parametrize("content", [b"", b"plain text, not a zip"])
def test_a_file_that_is_not_a_zip_is_refused_without_raising(tmp_path, content):
    p = tmp_path / "a.wacz"
    p.write_bytes(content)
    assert not wc.verify(p).ok
    assert wc.verify(tmp_path / "absent.wacz").problems == ["no such file"]


def test_a_zip_with_no_package_file_is_not_a_wacz(tmp_path):
    p = tmp_path / "a.wacz"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("archive/data.warc.gz", b"bytes")
    assert any(wc.PACKAGE in x for x in wc.verify(p).problems)


@pytest.mark.parametrize("extras_key", ["extras", ""])
def test_the_capture_address_is_reported_as_present_and_never_printed(tmp_path, capsys, extras_key):
    p = make_wacz(tmp_path / "a.wacz", capture_ip=ADDRESS, extras_key=extras_key)
    assert wc.verify(p).capture_ip_in_package is True
    assert cli.main(["verify", str(p)]) == 0
    out = capsys.readouterr().out
    assert "capture address in the package: YES" in out and ADDRESS not in out
    assert wc.verify(make_wacz(tmp_path / "b.wacz", capture_ip="UNKNOWN")).capture_ip_in_package is False


# --- the summary allow-list -----------------------------------------------------------------

def test_the_summary_is_read_through_the_allow_list_only():
    cells = wc.summary_subset(scoop_summary())
    assert cells == {"state": "COMPLETE", "url": URL, "resolved_url": URL,
                     "content_type": "text/html; charset=UTF-8",
                     "started_at": "2026-12-09T12:00:00.000Z", "exchanges": "3",
                     "attachments": "provenanceSummary;screenshot"}
    assert not {"options", "provenanceInfo", "pageInfo", "steps"} & set(wc.SUMMARY_KEYS)


def test_no_planted_secret_reaches_the_row_or_the_register(tmp_path):
    p = make_wacz(tmp_path / "a.wacz", capture_ip=ADDRESS)
    row = wc.capture_row(p, "X1-14", summary=scoop_summary(), note="first  capture", now=NOW)
    reg = wc.write_capture(row, tmp_path / "captures.csv")
    text = reg.read_text(encoding="utf-8")
    for planted in (TOKEN, ADDRESS, LOCAL, "signer.invalid", "Windows"):
        assert planted not in text
    assert row["capture_ip_in_package"] == "yes" and row["note"] == "first capture"
    assert row["verified_at"] == "2026-12-09T12:00:00Z" and row["wacz_file"] == "a.wacz"
    assert list(row) == wc.CAPTURE_COLS


def test_state_names():
    assert wc.state_name(4, STATES) == "PARTIAL"
    assert wc.state_name("COMPLETE", None) == "COMPLETE"
    assert wc.state_name(99, STATES) == "" and wc.state_name(True, STATES) == ""


# --- record ---------------------------------------------------------------------------------

def test_a_failed_capture_is_refused(tmp_path):
    p = make_wacz(tmp_path / "a.wacz")
    with pytest.raises(wc.CaptureError, match="FAILED"):
        wc.capture_row(p, "X1-14", summary=scoop_summary(state=5))
    with pytest.raises(wc.CaptureError, match="FAILED"):
        wc.capture_row(make_wacz(tmp_path / "b.wacz", state=5), "X1-14")


def test_a_partial_capture_is_recorded_as_partial(tmp_path):
    row = wc.capture_row(make_wacz(tmp_path / "a.wacz", state=4), "X1-14", summary=scoop_summary(state=4))
    assert row["state"] == "PARTIAL"


def test_a_broken_package_is_refused(tmp_path):
    with pytest.raises(wc.CaptureError, match="not whole"):
        wc.capture_row(make_wacz(tmp_path / "a.wacz", tamper="archive/data.warc.gz"), "X1-14")


def test_a_summary_for_another_page_is_refused(tmp_path):
    p = make_wacz(tmp_path / "a.wacz")
    with pytest.raises(wc.CaptureError, match="another|do not include"):
        wc.capture_row(p, "X1-14", summary=scoop_summary(url="https://other.example.org/page"))


def test_a_trailing_slash_or_a_redirect_still_matches(tmp_path):
    p = make_wacz(tmp_path / "a.wacz", url="https://www.example.com")
    assert wc.capture_row(p, "X1-14", summary=scoop_summary())["url"] == URL
    moved = scoop_summary(url="http://example.com/old")
    moved["targetUrlResolved"] = URL
    assert wc.capture_row(make_wacz(tmp_path / "b.wacz"), "X1-14", summary=moved)["resolved_url"] == URL


def test_a_capture_needs_a_source_id(tmp_path):
    with pytest.raises(wc.CaptureError, match="source id"):
        wc.capture_row(make_wacz(tmp_path / "a.wacz"), "  ")


def test_a_package_from_another_tool_is_recorded_without_a_summary(tmp_path):
    row = wc.capture_row(make_wacz(tmp_path / "a.wacz", extras_key=None, state=None), "X1-14", now=NOW)
    assert (row["url"], row["state"], row["exchanges"]) == (URL, "", "")
    assert row["started_at"] == "2026-12-09T12:00:00Z"


def test_the_register_replaces_the_same_capture_and_keeps_a_second_one(tmp_path):
    reg = tmp_path / "captures.csv"
    a = make_wacz(tmp_path / "a.wacz")
    wc.write_capture(wc.capture_row(a, "X1-14", note="one"), reg)
    wc.write_capture(wc.capture_row(a, "X1-14", note="two"), reg)
    wc.write_capture(wc.capture_row(make_wacz(tmp_path / "b.wacz", state=4), "X1-14"), reg)
    rows = wc.load_captures(reg)
    assert [(r["wacz_file"], r["note"]) for r in rows] == [("a.wacz", "two"), ("b.wacz", "")]
    with open(reg, encoding="utf-8", newline="") as fh:
        assert next(csv.reader(fh)) == wc.CAPTURE_COLS


# --- recheck and the command line -----------------------------------------------------------

def test_recheck_says_same_changed_missing(tmp_path, capsys):
    reg = tmp_path / "captures.csv"
    for name in ("a.wacz", "b.wacz", "c.wacz"):
        assert cli.main(["record", str(make_wacz(tmp_path / name, url=URL + name)),
                         "--source-id", name[0]]) == 0
    assert cli.main(["recheck", "--register", str(reg)]) == 0
    make_wacz(tmp_path / "b.wacz", url=URL + "changed")
    (tmp_path / "c.wacz").unlink()
    capsys.readouterr()
    assert cli.main(["recheck", "--register", str(reg)]) == 1
    out = capsys.readouterr().out
    assert [line.split()[0] for line in out.splitlines()[:3]] == ["same", "changed", "missing"]
    assert "3 rows, 2 not the same" in out


def test_the_command_line_refuses_and_reports(tmp_path, capsys):
    bad = make_wacz(tmp_path / "bad.wacz", tamper="archive/data.warc.gz")
    assert cli.main(["verify", str(bad)]) == 1
    assert "NOT WHOLE" in capsys.readouterr().out
    assert cli.main(["record", str(bad), "--source-id", "X1"]) == 1
    assert "REFUSED" in capsys.readouterr().out
    assert not (tmp_path / "captures.csv").exists()
    good = make_wacz(tmp_path / "good.wacz", capture_ip=ADDRESS)
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps(scoop_summary()), encoding="utf-8")
    assert cli.main(["record", str(good), "--source-id", "X1", "--summary", str(summary)]) == 0
    out = capsys.readouterr().out
    assert "RECORDED  X1" in out and "does not go to a partner" in out
    assert TOKEN not in out and ADDRESS not in out
    assert cli.main(["record", str(good), "--source-id", "X1", "--summary", str(tmp_path / "no.json")]) == 1
    assert cli.main(["recheck", "--register", str(tmp_path / "none.csv")]) == 2


# --- untrusted cells and sizes (a package's text comes from the page it captured) -------------

def test_cells_a_spreadsheet_would_run_are_neutralised_in_the_register(tmp_path):
    summary = scoop_summary()
    summary["targetUrlContentType"] = "=HYPERLINK(\"http://x.invalid\",\"y\")"
    row = wc.capture_row(make_wacz(tmp_path / "a.wacz"), "+X1", summary=summary, note="@SUM(1)")
    reg = wc.write_capture(row, tmp_path / "captures.csv")
    with open(reg, encoding="utf-8", newline="") as fh:
        saved = next(csv.DictReader(fh))
    assert saved["content_type"].startswith("'=") and saved["note"] == "'@SUM(1)"
    assert saved["source_id"] == "'+X1" and saved["url"] == URL


def test_recheck_finds_a_file_whose_name_was_neutralised(tmp_path):
    reg = tmp_path / "captures.csv"
    wc.write_capture(wc.capture_row(make_wacz(tmp_path / "-a.wacz"), "X1"), reg)
    assert [o for _, o in wc.recheck(reg)] == ["same"]


@pytest.mark.parametrize("bad", ["file:///etc/passwd", "javascript:alert(1)", ""])
def test_a_page_that_is_not_http_is_refused(tmp_path, bad):
    with pytest.raises(wc.CaptureError, match="http"):
        wc.capture_row(make_wacz(tmp_path / "a.wacz", url=bad), "X1")
    moved = scoop_summary()
    moved["targetUrlResolved"] = "chrome-error://chromewebdata/"
    with pytest.raises(wc.CaptureError, match="http"):
        wc.capture_row(make_wacz(tmp_path / "b.wacz"), "X1", summary=moved)


def test_an_oversized_page_list_is_not_read(tmp_path, monkeypatch):
    monkeypatch.setattr(wc, "_PAGES_CAP", 64)
    rep = wc.verify(make_wacz(tmp_path / "a.wacz"))
    assert rep.ok and rep.pages == []
    assert any("larger than" in w for w in rep.warnings)


def test_the_page_list_stops_at_its_row_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(wc, "_PAGES_MAX", 1)
    p = tmp_path / "a.wacz"
    lines = "".join(json.dumps({"url": URL + str(i), "ts": ""}) + "\n" for i in range(5)).encode()
    members = {"archive/data.warc.gz": b"bytes", "pages/pages.jsonl": lines}
    package = json.dumps({"wacz_version": "1.1.1", "resources": [
        {"path": n, "hash": _sha(b), "bytes": len(b)} for n, b in members.items()]}).encode()
    with zipfile.ZipFile(p, "w") as zf:
        for n, b in members.items():
            zf.writestr(n, b)
        zf.writestr(wc.PACKAGE, package)
    rep = wc.verify(p)
    assert rep.ok and len(rep.pages) == 1
    assert any("more pages" in w or "stopped" in w for w in rep.warnings)


# --- a package from the recorder in wt.dossier.cdp_capture, and the capture command's refusals -------------------

RECORDER = {"name": "cdp_capture.py 1.0", "resolvedUrl": URL + "home", "contentType": "text/html; charset=UTF-8",
         "exchanges": 7}


def test_a_recorder_package_fills_three_cells_from_its_own_fields(tmp_path):
    row = wc.capture_row(make_wacz(tmp_path / "a.wacz", state="COMPLETE", recorder=RECORDER), "X1", now=NOW)
    assert (row["state"], row["resolved_url"], row["content_type"], row["exchanges"]) == (
        "COMPLETE", URL + "home", "text/html; charset=UTF-8", "7")


def test_recorder_fields_of_the_wrong_kind_are_left_blank(tmp_path):
    odd = {"resolvedUrl": 5, "contentType": ["text/html"], "exchanges": True}
    row = wc.capture_row(make_wacz(tmp_path / "a.wacz", state="COMPLETE", recorder=odd), "X1", now=NOW)
    assert (row["resolved_url"], row["content_type"], row["exchanges"]) == ("", "", "")
    rep = wc.verify(make_wacz(tmp_path / "b.wacz", recorder="not an object"))
    assert rep.ok and (rep.resolved_url, rep.content_type, rep.exchanges) == ("", "", "")


def test_a_summary_still_comes_before_the_package_fields(tmp_path):
    row = wc.capture_row(make_wacz(tmp_path / "a.wacz", recorder=RECORDER), "X1", summary=scoop_summary(), now=NOW)
    assert (row["resolved_url"], row["exchanges"]) == (URL, "3")


def test_a_resolved_address_in_the_package_that_is_not_http_is_refused(tmp_path):
    error_page = dict(RECORDER, resolvedUrl="chrome-error://chromewebdata/")
    with pytest.raises(wc.CaptureError, match="http"):
        wc.capture_row(make_wacz(tmp_path / "a.wacz", state="COMPLETE", recorder=error_page), "X1")


def _never_launch(*args, **kwargs):
    raise AssertionError("Chrome was launched")


def _resolves_to(ip):
    return lambda host, port, *args, **kwargs: [(2, 1, 6, "", (ip, port or 0))]


@pytest.mark.parametrize("url", ["file:///tmp/page.html", "ftp://example.com/x", "javascript:alert(1)", "https://"])
def test_capture_takes_http_and_https_only(url, monkeypatch, capsys):
    monkeypatch.setattr(cdp.subprocess, "Popen", _never_launch)
    assert cli.main(["capture", url, "--source-id", "X1"]) == 2
    assert "http" in capsys.readouterr().out


def test_capture_needs_a_source_id_it_can_name_a_folder_after(monkeypatch, capsys):
    monkeypatch.setattr(cdp.subprocess, "Popen", _never_launch)
    assert cli.main(["capture", URL, "--source-id", "../.."]) == 2
    assert "source id" in capsys.readouterr().out


def test_capture_refuses_a_target_with_a_private_address(monkeypatch, capsys):
    monkeypatch.setattr(cdp.socket, "getaddrinfo", _resolves_to("10.0.0.5"))
    monkeypatch.setattr(cdp.subprocess, "Popen", _never_launch)
    assert cli.main(["capture", "https://intranet.example/", "--source-id", "X1"]) == 1
    out = capsys.readouterr().out
    assert "REFUSED" in out and "private" in out and "10.0.0.5" not in out


def test_capture_says_so_when_chrome_is_missing_and_refuses_edge(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cdp.socket, "getaddrinfo", _resolves_to("93.184.215.14"))
    monkeypatch.setattr(cdp.subprocess, "Popen", _never_launch)
    monkeypatch.setenv("LT_CHROME", str(tmp_path / "chrome.exe"))
    assert cli.main(["capture", URL, "--source-id", "X1"]) == 1
    out = capsys.readouterr().out
    assert "no Chrome" in out and str(tmp_path) not in out
    edge = tmp_path / "msedge.exe"
    edge.write_bytes(b"")
    monkeypatch.setenv("LT_CHROME", str(edge))
    assert cli.main(["capture", URL, "--source-id", "X1"]) == 1
    assert "Edge" in capsys.readouterr().out

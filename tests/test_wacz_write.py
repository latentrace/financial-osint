"""The WARC and WACZ writer (wt/dossier/wacz_write.py).

A record folder is built in tmp_path through ``cdp_capture.write_record``, so the writer reads
what the recorder writes. The package is then checked by ``wt.dossier.web_capture.verify``, and every index
line is read back by its offset as a replay tool reads it.

``fixtures/web_capture/house_capture/`` is the record folder of the live probe of
https://www.example.com/ on 2026-12-15, with its screenshot and PDF replaced
by small stand-ins and the CDN's edge location cut from the ``cf-ray`` headers.
"""
import getpass
import gzip
import json
import zipfile
from pathlib import Path

import pytest

from wt.dossier import cdp_capture as cc
from wt.dossier import wacz_write as ww
from wt.dossier import web_capture as wc

URL = "https://www.example.com/"
DOC = b"<!doctype html><html><head><title>Example Domain</title></head><body><p>Example</p></body></html>"
JS = b"void 0;\n"
PNG = b"\x89PNG\r\n\x1a\nstand-in"
PDF = b"%PDF-1.7 stand-in"
AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
         "Chrome/159.0.0.0 Safari/537.36")


def exchange(url, status, body, headers, kind, text="", method="GET", post=b""):
    return {"url": url, "method": method, "request_headers": {"User-Agent": AGENT, "Accept": "*/*"},
            "post_data": post, "status": status, "status_text": text,
            "response_headers": [{"name": n, "value": v} for n, v in headers], "resource_type": kind,
            "main_frame": kind == "Document", "date": "2026-12-15T22:07:23.500Z", "body": body}


def record(tmp_path, exchanges=None, **over):
    cap = cc.Capture(url=URL, started_at="2026-12-15T22:07:23.419Z", finished_at="2026-12-15T22:07:26.512Z",
                     seconds=3.1, state="COMPLETE", resolved_url=URL, title="Example Domain",
                     content_type="text/html", browser="HeadlessChrome/159.0.8154.59", user_agent=AGENT,
                     protocol="1.3", screenshot=PNG, dom=DOC.decode("ascii"), pdf=PDF, certificates=[b"DER-1"],
                     security={"protocol": "TLS 1.3", "subjectName": "example.com"},
                     steps=[{"name": "navigate", "outcome": "completed", "ms": 512}])
    cap.exchanges = exchanges if exchanges is not None else [
        exchange("http://www.example.com/", 301, b"", [("Location", URL)], "Document", text="Moved Permanently"),
        exchange(URL, 200, DOC, [("content-type", "text/html"), ("content-encoding", "br"),
                                 ("content-length", "61")], "Document"),
        exchange(URL + "s.js", 200, JS, [("content-type", "text/javascript")], "Script"),
    ]
    for key, value in over.items():
        setattr(cap, key, value)
    return cc.write_record(cap, tmp_path / "record")


def pack(tmp_path, **kw):
    return ww.pack(record(tmp_path, **kw), tmp_path / "out.wacz")


def records(wacz):
    """Every WARC record of the package: (headers, block), in file order."""
    with zipfile.ZipFile(wacz) as zf:
        raw = gzip.decompress(zf.read("archive/data.warc.gz"))
    out = []
    while raw:
        head, _, rest = raw.partition(b"\r\n\r\n")
        lines = head.decode("utf-8").split("\r\n")
        assert lines[0] == "WARC/1.1"
        fields = dict(line.split(": ", 1) for line in lines[1:])
        n = int(fields["Content-Length"])
        out.append((fields, rest[:n]))
        assert rest[n:n + 4] == b"\r\n\r\n"
        raw = rest[n + 4:]
    return out


def response_for(wacz, url):
    for fields, block in records(wacz):
        if fields["WARC-Type"] == "response" and fields["WARC-Target-URI"] == url:
            head, _, body = block.partition(b"\r\n\r\n")
            return fields, head.decode("latin-1").split("\r\n"), body
    raise AssertionError("no response for %s" % url)


# --- the package as wt.dossier.web_capture.verify reads it----------------------------------------

def test_a_packed_record_verifies_whole_with_its_state_as_a_name(tmp_path):
    rep = wc.verify(pack(tmp_path))
    assert rep.ok, rep.problems
    assert (rep.wacz_version, rep.state, rep.warcs, rep.capture_ip_in_package) == ("1.1.1", "COMPLETE", 1, False)
    assert rep.pages == [(URL, "2026-12-15T22:07:23.419Z")]
    assert rep.warnings == []


def test_every_index_line_reads_back_by_its_offset_with_its_digest(tmp_path):
    rows = ww.read_back(pack(tmp_path))
    assert [(r["type"], r["status"], r["url"]) for r in rows] == sorted(
        [("response", "301", "http://www.example.com/"), ("response", "200", URL),
         ("response", "200", URL + "s.js"), ("resource", "200", "urn:screenshot:" + URL),
         ("resource", "200", "urn:dom-snapshot:" + URL), ("resource", "200", "urn:pdf-snapshot:" + URL),
         ("resource", "200", "urn:certificate-chain:" + URL)], key=lambda r: ww.surt(r[2]))
    assert all(r["ok"] for r in rows), rows


def test_a_record_changed_after_packing_fails_to_read_back(tmp_path):
    wacz = pack(tmp_path)
    with zipfile.ZipFile(wacz) as zf:
        members = {n: zf.read(n) for n in zf.namelist()}
    line = members["indexes/index.cdx"].decode("utf-8").splitlines()[0]
    key, ts, blob = line.split(" ", 2)
    idx = json.loads(blob)
    idx["digest"] = "sha256:" + "0" * 64
    members["indexes/index.cdx"] = members["indexes/index.cdx"].replace(
        blob.encode("utf-8"), json.dumps(idx, separators=(",", ":")).encode("utf-8"))
    with zipfile.ZipFile(wacz, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    assert [r["ok"] for r in ww.read_back(wacz)].count(False) == 1


def test_the_index_is_sorted_cdxj_with_the_fields_a_replay_tool_reads(tmp_path):
    with zipfile.ZipFile(pack(tmp_path)) as zf:
        lines = zf.read("indexes/index.cdx").decode("utf-8").splitlines()
    assert lines == sorted(lines) and len(lines) == 7
    for line in lines:
        key, ts, blob = line.split(" ", 2)
        assert len(ts) == 14 and ts.isdigit()
        assert set(json.loads(blob)) == {"url", "mime", "status", "digest", "length", "offset", "filename"}
    assert any(line.startswith("com,example)/ 20261215220723 ") for line in lines)


@pytest.mark.parametrize("url,key", [
    ("https://www.example.com/", "com,example)/"),
    ("https://www.Example.com/A/B?z=1&a=2#frag", "com,example)/a/b?a=2&z=1"),
    ("http://example.com:8080/x", "com,example:8080)/x"),
    ("https://example.com:443/", "com,example)/"),
    ("http://example.com:443/", "com,example:443)/"),
    ("https://example.com", "com,example)/"),
    ("urn:screenshot:https://www.example.com/", "urn:screenshot:https://www.example.com/"),
])
def test_surt(url, key):
    assert ww.surt(url) == key


# --- the WARC records ------------------------------------------------------------------------

def test_the_encoding_and_length_headers_move_and_the_body_is_as_chrome_gave_it(tmp_path):
    fields, head, body = response_for(pack(tmp_path), URL)
    assert head[0] == "HTTP/1.1 200 OK"
    assert "X-Archive-Orig-Content-Encoding: br" in head
    assert "X-Archive-Orig-Content-Length: 61" in head
    assert not any(h.lower().startswith(("content-encoding:", "transfer-encoding:")) for h in head)
    assert [h for h in head if h.lower().startswith("content-length:")] == ["Content-Length: %d" % len(DOC)]
    assert body == DOC and body.startswith(b"<!doctype html>")
    assert fields["Content-Type"] == "application/http; msgtype=response"
    assert fields["WARC-Payload-Digest"] == ww.sha256(DOC)


def test_a_body_that_is_still_gzip_keeps_its_gzip_header(tmp_path):
    gz = gzip.compress(b"inner")
    ex = [exchange(URL, 200, gz, [("content-type", "application/gzip"), ("content-encoding", "gzip")], "Document"),
          exchange(URL + "b", 200, gz, [("content-encoding", "br")], "Other")]
    wacz = pack(tmp_path, exchanges=ex)
    assert "content-encoding: gzip" in response_for(wacz, URL)[1]
    assert "X-Archive-Orig-Content-Encoding: br" in response_for(wacz, URL + "b")[1]


def test_a_status_with_no_reason_takes_the_http_phrase(tmp_path):
    ex = [exchange(URL, 200, DOC, [], "Document"), exchange(URL + "gone", 404, b"no", [], "Other"),
          exchange(URL + "odd", 599, b"?", [], "Other")]
    wacz = pack(tmp_path, exchanges=ex)
    assert response_for(wacz, URL + "gone")[1][0] == "HTTP/1.1 404 Not Found"
    assert response_for(wacz, URL + "odd")[1][0] == "HTTP/1.1 599 "


def test_the_request_record_points_at_its_response_and_carries_its_host(tmp_path):
    ex = [exchange(URL, 200, DOC, [], "Document"),
          exchange(URL + "api?q=1", 200, b"{}", [], "XHR", method="POST", post=b"a=1")]
    recs = records(pack(tmp_path, exchanges=ex))
    ids = {f["WARC-Target-URI"]: f["WARC-Record-ID"] for f, _ in recs if f["WARC-Type"] == "response"}
    reqs = [(f, b) for f, b in recs if f["WARC-Type"] == "request"]
    assert len(reqs) == 2
    for fields, block in reqs:
        assert fields["WARC-Concurrent-To"] == ids[fields["WARC-Target-URI"]]
        assert fields["Content-Type"] == "application/http; msgtype=request"
    post = next(b for f, b in reqs if f["WARC-Target-URI"] == URL + "api?q=1")
    head, _, body = post.partition(b"\r\n\r\n")
    assert head.split(b"\r\n")[:2] == [b"POST /api?q=1 HTTP/1.1", b"Host: www.example.com"]
    assert body == b"a=1"


def test_warcinfo_names_the_recorder_the_format_the_browser_and_the_agent(tmp_path):
    fields, block = records(pack(tmp_path))[0]
    assert fields["WARC-Type"] == "warcinfo" and fields["Content-Type"] == "application/warc-fields"
    info = dict(line.split(": ", 1) for line in block.decode("utf-8").strip().split("\r\n"))
    assert info == {"software": "cdp_capture.py 1.0 + wacz_write.py 1.0", "format": "WARC File Format 1.1",
                    "browser": "HeadlessChrome/159.0.8154.59", "http-header-user-agent": AGENT}


def test_every_record_has_its_block_digest_and_no_address(tmp_path):
    wacz = pack(tmp_path)
    for fields, block in records(wacz):
        assert fields["WARC-Block-Digest"] == ww.sha256(block)
        assert "WARC-IP-Address" not in fields
    with zipfile.ZipFile(wacz) as zf:
        assert all(i.compress_type == zipfile.ZIP_STORED for i in zf.infolist())


def test_a_header_cannot_add_a_line(tmp_path):
    ex = [exchange(URL, 200, DOC, [("x-test", "a\r\nSet-Cookie: planted=1")], "Document")]
    head = response_for(pack(tmp_path, exchanges=ex), URL)[1]
    assert not any(h.lower().startswith("set-cookie") for h in head)


# --- the package file -----------------------------------------------------------------------

def test_the_package_file_carries_the_state_as_a_name_and_the_recorder(tmp_path):
    with zipfile.ZipFile(pack(tmp_path)) as zf:
        package = json.loads(zf.read("datapackage.json"))
        pages = zf.read("pages/pages.jsonl").decode("utf-8").splitlines()
    assert package["wacz_version"] == "1.1.1" and package["mainPageUrl"] == URL
    assert package["mainPageDate"] == "2026-12-15T22:07:23.419Z" and package["title"] == "Example Domain"
    assert package["extras"]["state"] == "COMPLETE"
    rec = package["extras"]["recorder"]
    assert {"browser", "userAgent", "protocolVersion", "viewport", "seconds", "exchanges", "resolvedUrl",
            "contentType", "steps", "warnings", "security"} <= set(rec)
    assert (rec["exchanges"], rec["resolvedUrl"], rec["contentType"]) == (3, URL, "text/html")
    assert "provenanceInfo" not in package["extras"]
    assert json.loads(pages[0]) == {"format": "json-pages-1.0", "id": "pages", "title": "All Pages"}
    assert {k: v for k, v in json.loads(pages[1]).items() if k != "id"} == {
        "url": URL, "title": "Example Domain", "ts": "2026-12-15T22:07:23.419Z"}


def test_a_personal_path_planted_in_the_page_is_found(tmp_path):
    clean = pack(tmp_path)
    assert ww.personal_hits(clean, ["C:" "\\Users\\someone", "/home/someone"]) == []
    planted = ww.pack(record(tmp_path, dom="<p>C:" "\\Users\\Someone\\Desktop</p>"), tmp_path / "planted.wacz")
    assert ww.personal_hits(planted, ["C:" "\\Users\\someone"]) == ["archive/data.warc.gz"]


# --- the live probe's record, frozen ---------------------------------------------------------

FIXTURE = Path(__file__).parent / "fixtures" / "web_capture" / "house_capture"


def test_the_probe_record_packs_whole_and_every_line_reads_back(tmp_path):
    wacz = ww.pack(FIXTURE, tmp_path / "probe.wacz")
    rep = wc.verify(wacz)
    assert rep.ok and rep.state == "COMPLETE" and not rep.capture_ip_in_package, rep.problems
    rows = ww.read_back(wacz)
    assert len(rows) == 6 and all(r["ok"] for r in rows), rows
    assert sorted(r["url"] for r in rows if r["type"] == "response") == [URL, URL + "s.js"]
    row = wc.capture_row(wacz, "PROBE")
    assert (row["resolved_url"], row["content_type"], row["exchanges"]) == (URL, "text/html; charset=utf-8", "2")


def test_the_probe_document_moves_its_brotli_header_and_keeps_the_body_chrome_gave(tmp_path):
    fields, head, body = response_for(ww.pack(FIXTURE, tmp_path / "probe.wacz"), URL)
    assert "X-Archive-Orig-Content-Encoding: br" in head
    assert not any(h.lower().startswith("content-encoding:") for h in head)
    assert body.startswith(b"<!doctype html>") and len(body) == 577


def test_no_field_of_the_probe_package_holds_an_address_a_user_name_or_a_home_path(tmp_path):
    wacz = ww.pack(FIXTURE, tmp_path / "probe.wacz")
    with zipfile.ZipFile(wacz) as zf:
        texts = {name: zf.read(name) for name in zf.namelist()}
    texts[ww.WARC_PATH] = gzip.decompress(texts[ww.WARC_PATH])
    blob = b"\n".join(texts.values()).lower()
    for marker in (b"warc-ip-address", b"remoteipaddress", b"captureip", b"provenanceinfo",
                   b"c:" b"\\users", b"c:" b"\\\\users", b"c:" b"/users", b"/home/", b"appdata"):
        assert marker not in blob, marker
    user = getpass.getuser().lower()
    home = str(Path.home())
    needles = [home, home.replace("\\", "/"), "\\users\\" + user, "/users/" + user, "/home/" + user]
    assert ww.personal_hits(wacz, needles) == []
    assert ww.personal_hits(wacz, ["documentation examples"]) == [ww.WARC_PATH]   # the search reads the WARC


def test_a_posix_home_matches_whole_path_parts_with_its_case(tmp_path):
    probe = ww.pack(FIXTURE, tmp_path / "probe.wacz")   # its PDF stand-in holds "/Root 1 0 R"
    assert ww.personal_hits(probe, ["/root"]) == []
    near = ww.pack(record(tmp_path, dom="<a href='https://example.com/root/x'>/Root</a>"), tmp_path / "near.wacz")
    assert ww.personal_hits(near, ["/root"]) == []
    planted = ww.pack(record(tmp_path, dom="<p>/root/.ssh/id</p>"), tmp_path / "planted.wacz")
    assert ww.personal_hits(planted, ["/root"]) == [ww.WARC_PATH]

"""Pack a recorded web capture into a WACZ, with the Python standard library only.

``cdp_capture.write_record`` writes a folder; ``pack`` turns it into one WACZ 1.1.1 file that
``wt.dossier.web_capture.verify`` reads:

  * ``archive/data.warc.gz``: WARC/1.1, each record its own gzip member, so the index can point
    at each by offset. A ``warcinfo`` record names the recorder, the format, the browser build
    and the user agent, and no address. Each exchange is a ``response`` record (its payload
    digest the SHA-256 of the body) and a ``request`` record tied to it by
    ``WARC-Concurrent-To``. The screenshot, DOM, PDF and certificate chain are ``resource``
    records under ``urn:<kind>:<url>``.
  * The response head. Chrome hands over bodies already decoded, so ``Content-Length``,
    ``Transfer-Encoding``, and ``Content-Encoding`` unless the body is still gzip, move to
    ``X-Archive-Orig-<Name>``, and a ``Content-Length`` of the recorded body is added. Left in
    place, ``Content-Encoding: br`` above plain HTML makes a replay tool decode it a second
    time. A status with no reason phrase (HTTP/2) takes the phrase from
    ``http.HTTPStatus``. Header lines are Latin-1, one line each.
  * ``indexes/index.cdx``: sorted CDXJ lines for the responses and resources.
  * ``pages/pages.jsonl``: the header line, then the one page.
  * ``datapackage.json``: every member with its SHA-256 and size, the state as a name, and the
    recorder's fields under ``extras``; then ``datapackage-digest.json``, the package file's hash.
  * The zip stores every member without compression.

``read_back`` reads every index line back by its offset, as a replay tool does, and checks the
record's address and digests. ``personal_hits`` says which members hold any of the strings it is
given (the machine's user name or home path), searching the WARC after unzipping it.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
import re
import uuid
import zipfile
from datetime import datetime, timezone
from http import HTTPStatus
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlsplit

from wt.dossier.cdp_capture import RECORD_FILES

WRITER = "wacz_write.py 1.0"
WARC_NAME = "data.warc.gz"
WARC_PATH = "archive/" + WARC_NAME
INDEX_PATH = "indexes/index.cdx"
PAGES_PATH = "pages/pages.jsonl"
PACKAGE = "datapackage.json"
DIGEST = "datapackage-digest.json"
WACZ_VERSION = "1.1.1"
_MOVED = ("content-length", "transfer-encoding")
_RESOURCES = (("screenshot", "screenshot", "image/png"),
              ("dom", "dom-snapshot", "text/html; charset=utf-8"),
              ("pdf", "pdf-snapshot", "application/pdf"),
              ("certificates", "certificate-chain", "application/x-pem-file"))


def sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _line(text) -> str:
    """A header name or value on one line: control characters become spaces."""
    return "".join(" " if ord(c) < 32 or ord(c) == 127 else c for c in str(text))


def _canonical(name: str) -> str:
    return "-".join(part[:1].upper() + part[1:].lower() for part in name.split("-"))


def _ts14(iso: str) -> str:
    moment = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    return moment.astimezone(timezone.utc).strftime("%Y%m%d%H%M%S")


def surt(url: str) -> str:
    """The index key: the host's labels reversed with a leading ``www.`` dropped, a port that is
    not the scheme's default, then ``)`` and the lower-cased path and sorted query. A ``urn:``
    stays as it is."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return url
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    try:
        port = parts.port
    except ValueError:
        port = None
    default = 80 if parts.scheme == "http" else 443
    key = ",".join(reversed(host.split("."))) + (":%d" % port if port not in (None, default) else "")
    key += ")" + (parts.path or "/").lower()
    if parts.query:
        key += "?" + "&".join(sorted(parts.query.lower().split("&")))
    return key


def warc_record(wtype: str, uri: str, date: str, block: bytes, content_type: str,
                extra: Iterable[Tuple[str, str]] = ()) -> Tuple[str, bytes]:
    """(record id, the record as one gzip member)."""
    rid = "<urn:uuid:%s>" % uuid.uuid4()
    head = [("WARC-Type", wtype), ("WARC-Record-ID", rid), ("WARC-Date", date)]
    if uri:
        head.append(("WARC-Target-URI", uri))
    head += list(extra)
    head += [("Content-Type", content_type), ("WARC-Block-Digest", sha256(block)),
             ("Content-Length", str(len(block)))]
    raw = (b"WARC/1.1\r\n" + b"".join(("%s: %s\r\n" % (k, _line(v))).encode("utf-8") for k, v in head)
           + b"\r\n" + block + b"\r\n\r\n")
    return rid, gzip.compress(raw, mtime=0)


def response_head(ex: dict, body: bytes) -> bytes:
    status = int(ex["status"])
    phrase = _line(ex.get("status_text") or "").strip()
    if not phrase:
        try:
            phrase = HTTPStatus(status).phrase
        except ValueError:
            phrase = ""
    lines = ["HTTP/1.1 %d %s" % (status, phrase)]
    still_gzip = body[:2] == b"\x1f\x8b"
    for header in ex.get("response_headers") or []:
        name = _line(header.get("name", "")).replace(":", "").strip()
        if not name:
            continue
        low = name.lower()
        for value in str(header.get("value", "")).split("\n"):
            value = _line(value).strip()
            keep_gzip = low == "content-encoding" and still_gzip and value.lower() in ("gzip", "x-gzip")
            if low in _MOVED or (low == "content-encoding" and not keep_gzip):
                lines.append("X-Archive-Orig-%s: %s" % (_canonical(name), value))
            else:
                lines.append("%s: %s" % (name, value))
    lines.append("Content-Length: %d" % len(body))
    return ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1", "replace") + body


def request_head(ex: dict) -> bytes:
    parts = urlsplit(ex["url"])
    target = (parts.path or "/") + ("?" + parts.query if parts.query else "")
    lines = ["%s %s HTTP/1.1" % (_line(ex.get("method") or "GET"), _line(target))]
    headers = ex.get("request_headers") or {}
    if not any(str(k).lower() == "host" for k in headers):
        lines.append("Host: %s" % _line(parts.netloc.rpartition("@")[2]))
    lines += ["%s: %s" % (_line(k).replace(":", ""), _line(v)) for k, v in headers.items()]
    return ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1", "replace") + (ex.get("post_data") or b"")


def load_record(folder) -> Tuple[dict, List[dict]]:
    """The capture's fields and its exchanges, bodies decoded from base64."""
    folder = Path(folder)
    meta = json.loads((folder / RECORD_FILES["capture"]).read_bytes().decode("utf-8"))
    if not isinstance(meta, dict) or not meta.get("url"):
        raise ValueError("%s names no page" % RECORD_FILES["capture"])
    exchanges = []
    path = folder / RECORD_FILES["exchanges"]
    if path.is_file():
        for line in path.read_bytes().decode("utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            row["body"] = base64.b64decode(row.pop("body_b64", "") or "")
            row["post_data"] = base64.b64decode(row.pop("post_data_b64", "") or "")
            exchanges.append(row)
    return meta, exchanges


def _mime(headers) -> str:
    for header in headers or []:
        if str(header.get("name", "")).lower() == "content-type":
            return str(header.get("value", "")).split(";")[0].strip().lower()
    return ""


def pack(record_dir, out, *, created: Optional[datetime] = None) -> Path:
    """Write the WACZ for one record folder and return its path."""
    folder, out = Path(record_dir), Path(out)
    meta, exchanges = load_record(folder)
    software = "%s + %s" % (meta.get("recorder") or "an unnamed recorder", WRITER)
    warc, index = bytearray(), []

    def add(record: bytes, entry: Optional[dict] = None) -> None:
        if entry is not None:
            key, ts = entry.pop("_key"), entry.pop("_ts")
            entry.update(length=str(len(record)), offset=str(len(warc)), filename=WARC_NAME)
            index.append("%s %s %s" % (key, ts, json.dumps(entry, separators=(",", ":"))))
        warc.extend(record)

    fields = (("software", software), ("format", "WARC File Format 1.1"),
              ("browser", meta.get("browser", "")), ("http-header-user-agent", meta.get("user_agent", "")))
    block = "".join("%s: %s\r\n" % (k, _line(v)) for k, v in fields).encode("utf-8")
    add(warc_record("warcinfo", "", meta["started_at"], block, "application/warc-fields",
                    [("WARC-Filename", WARC_NAME)])[1])
    for ex in exchanges:
        body = ex["body"]
        digest = sha256(body)
        response_id, response = warc_record("response", ex["url"], ex["date"], response_head(ex, body),
                                            "application/http; msgtype=response",
                                            [("WARC-Payload-Digest", digest)])
        add(response, {"_key": surt(ex["url"]), "_ts": _ts14(ex["date"]), "url": ex["url"],
                       "mime": _mime(ex.get("response_headers")), "status": str(ex["status"]),
                       "digest": digest})
        add(warc_record("request", ex["url"], ex["date"], request_head(ex),
                        "application/http; msgtype=request", [("WARC-Concurrent-To", response_id)])[1])
    for key, kind, content_type in _RESOURCES:
        path = folder / RECORD_FILES[key]
        if not path.is_file():
            continue
        data = path.read_bytes()
        uri = "urn:%s:%s" % (kind, meta["url"])
        add(warc_record("resource", uri, meta["finished_at"], data, content_type,
                        [("WARC-Payload-Digest", sha256(data))])[1],
            {"_key": uri, "_ts": _ts14(meta["finished_at"]), "url": uri,
             "mime": content_type.split(";")[0], "status": "200", "digest": sha256(data)})

    pages = [{"format": "json-pages-1.0", "id": "pages", "title": "All Pages"},
             {"id": uuid.uuid4().hex, "url": meta["url"], "title": meta.get("title") or meta["url"],
              "ts": meta["started_at"]}]
    members = {WARC_PATH: bytes(warc),
               INDEX_PATH: ("\n".join(sorted(index)) + "\n").encode("utf-8"),
               PAGES_PATH: ("\n".join(json.dumps(p) for p in pages) + "\n").encode("utf-8")}
    created = (created or datetime.now(timezone.utc)).astimezone(timezone.utc)
    recorder = {"name": meta.get("recorder", ""), "browser": meta.get("browser", ""),
                "userAgent": meta.get("user_agent", ""), "protocolVersion": meta.get("protocol", ""),
                "viewport": meta.get("viewport", {}), "seconds": meta.get("seconds", 0),
                "exchanges": len(exchanges), "resolvedUrl": meta.get("resolved_url", ""),
                "contentType": meta.get("content_type", ""), "steps": meta.get("steps", []),
                "warnings": meta.get("warnings", []), "security": meta.get("security", {})}
    package = {"profile": "data-package", "wacz_version": WACZ_VERSION,
               "title": meta.get("title") or meta["url"], "software": software,
               "created": created.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (created.microsecond // 1000),
               "mainPageUrl": meta["url"], "mainPageDate": meta["started_at"],
               "resources": [{"name": Path(name).name, "path": name, "hash": sha256(data), "bytes": len(data)}
                             for name, data in members.items()],
               "extras": {"state": meta.get("state", ""), "recorder": recorder}}
    package_bytes = json.dumps(package, indent=2).encode("utf-8")
    members[PACKAGE] = package_bytes
    members[DIGEST] = json.dumps({"path": PACKAGE, "hash": sha256(package_bytes)}).encode("utf-8")
    stamp = datetime.fromisoformat(str(meta.get("finished_at") or meta["started_at"]).replace("Z", "+00:00"))
    stamp = stamp.astimezone(timezone.utc).timetuple()[:6]
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as zf:
        for name, data in members.items():
            info = zipfile.ZipInfo(name, date_time=stamp)
            info.compress_type = zipfile.ZIP_STORED
            zf.writestr(info, data)
    return out


def _parse_record(raw: bytes) -> Tuple[Dict[str, str], bytes]:
    head, _, rest = raw.partition(b"\r\n\r\n")
    lines = head.decode("utf-8").split("\r\n")
    if lines[0] != "WARC/1.1":
        raise ValueError("not a WARC/1.1 record")
    fields = dict(line.split(": ", 1) for line in lines[1:])
    return fields, rest[:int(fields["Content-Length"])]


def read_back(wacz) -> List[dict]:
    """Each index line read back by its offset: whether the record there is whole and is the one
    the line names, by address and digest."""
    rows = []
    with zipfile.ZipFile(wacz) as zf:
        lines = zf.read(INDEX_PATH).decode("utf-8").splitlines()
        for line in lines:
            if not line.strip():
                continue
            row = {"ok": False, "type": "", "status": "", "url": "", "problem": ""}
            try:
                _key, _ts, blob = line.split(" ", 2)
                entry = json.loads(blob)
                row.update(status=str(entry.get("status", "")), url=str(entry.get("url", "")))
                with zf.open("archive/" + str(entry["filename"])) as fh:
                    fh.seek(int(entry["offset"]))
                    raw = gzip.decompress(fh.read(int(entry["length"])))
                fields, block = _parse_record(raw)
            except (KeyError, ValueError, OSError, EOFError, zipfile.BadZipFile) as exc:
                row["problem"] = "the record could not be read: %s" % exc
                rows.append(row)
                continue
            row["type"] = fields.get("WARC-Type", "")
            payload = block.partition(b"\r\n\r\n")[2] if row["type"] == "response" else block
            problems = []
            if fields.get("WARC-Target-URI") != entry.get("url"):
                problems.append("the record is for another address")
            if sha256(block) != fields.get("WARC-Block-Digest"):
                problems.append("the block digest differs")
            if sha256(payload) != entry.get("digest") or fields.get("WARC-Payload-Digest") != entry.get("digest"):
                problems.append("the payload digest differs")
            row.update(ok=not problems, problem="; ".join(problems))
            rows.append(row)
    return rows


_PATH_CHAR = rb"A-Za-z0-9._~-"


def _needle(text: str):
    """A needle matched only as whole path parts: nothing that could continue a name on either
    side. A POSIX path keeps its case, so ``/root`` is not the PDF name ``/Root``; a Windows path
    or a bare name ignores case, as Windows does."""
    flags = 0 if text.startswith("/") else re.IGNORECASE
    return re.compile(rb"(?<![" + _PATH_CHAR + rb"])" + re.escape(text.encode("utf-8"))
                      + rb"(?![" + _PATH_CHAR + rb"])", flags)


def personal_hits(wacz, needles: Iterable[str]) -> List[str]:
    """The members holding any of ``needles`` as whole path parts, the WARC searched after
    unzipping. The needles themselves are never printed or written by this module."""
    wanted = [_needle(n) for n in needles if n]
    hits = []
    with zipfile.ZipFile(wacz) as zf:
        for name in zf.namelist():
            data = zf.read(name)
            if name.endswith(".gz"):
                try:
                    data = gzip.decompress(data)
                except (OSError, EOFError):
                    pass
            if any(w.search(data) for w in wanted):
                hits.append(name)
    return hits

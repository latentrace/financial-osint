"""Check a held web capture (a WACZ file) and record it, keeping nothing that names the machine.

A page a finding cites is kept as a WACZ, a copy that can be shown unchanged later where a link
alone could break or change: a zip holding the WARC of what the browser was served, a page list,
and a ``datapackage.json`` that names every member with its size and hash. This toolkit makes
one with ``wt.dossier.cdp_capture`` and ``wt.dossier.wacz_write``. This module checks and
records a WACZ from that recorder or from any other tool. It runs no browser
and no outside program:

  * ``verify`` reads a WACZ from any tool and says whether it is whole: every member the package
    lists is present at its stated size and hash, the digest file matches the package file, and
    the package holds a WARC. A copy that passed once can be shown unchanged later by running it
    again (the Berkeley Protocol's test of authenticity, paras 157 to 160).
  * ``record`` writes one row to the capture register from the verified package and, when a
    capture tool wrote one, from an allow-list of its JSON summary. With no summary, the fields
    the recorder in ``wt.dossier.cdp_capture`` writes into the package (``extras.recorder``) give the resolved address, the
    content type and the number of exchanges.

Another tool's summary may hold far more than the row needs: Scoop, for one, returns its whole
options object there, with the
signing token when one is set, local paths, and under ``provenanceInfo`` the capturing address
and operating system. A summary is therefore read through ``SUMMARY_KEYS`` and never copied, and
the row says only whether the package itself carries a capture address
(``capture_ip_in_package``), so a person knows before the file is shared.

A package's text (page URLs, titles, the tool's name) comes from the captured page and from
whoever made the file, so it is untrusted: the page list is read up to a size and a row limit,
a page that is not http or https is refused, and every register cell is written in a form a
spreadsheet will not run as a formula.

The standard library and one helper, ``wt.sources.ckan.ckan_parse.neutralise_cell``.
Members are hashed in chunks and never extracted to disk.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from wt.sources.ckan.ckan_parse import neutralise_cell

CAPTURE_COLS = ["source_id", "url", "resolved_url", "content_type", "started_at", "state",
                "wacz_file", "wacz_sha256", "wacz_bytes", "wacz_version", "software",
                "resources", "warcs", "pages", "exchanges", "attachments", "signed",
                "capture_ip_in_package", "verified_at", "note"]

# The only keys ever read from a capture tool's summary. ``options``, ``provenanceInfo``,
# ``pageInfo`` and ``steps`` are not on it and are never opened.
SUMMARY_KEYS = ("state", "states", "targetUrl", "targetUrlResolved", "targetUrlContentType",
                "startedAt", "exchangeUrls", "attachments")
USABLE_STATES = ("COMPLETE", "PARTIAL")

PACKAGE = "datapackage.json"
DIGEST = "datapackage-digest.json"
PAGES = "pages/pages.jsonl"
_CHUNK = 1 << 20
_JSON_CAP = 64 << 20          # a package file past this is not read into memory
_ALGOS = ("sha256", "md5")    # the two the WACZ format allows
_PAGES_CAP = 8 << 20         # a page list past this is not read
_PAGES_MAX = 5000            # and no more rows than this are kept
_WEB = ("http://", "https://")


class CaptureError(Exception):
    """The capture cannot be recorded; the message says why."""


@dataclass
class Report:
    path: str
    sha256: str = ""
    bytes: int = 0
    wacz_version: str = ""
    software: str = ""
    created: str = ""
    main_page_url: str = ""
    main_page_date: str = ""
    resources: int = 0
    warcs: int = 0
    pages: List[Tuple[str, str]] = field(default_factory=list)
    signed: bool = False
    state: str = ""
    capture_ip_in_package: bool = False
    resolved_url: str = ""         # the recorder's own fields, blank for another tool's package
    content_type: str = ""
    exchanges: str = ""
    problems: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def file_sha256(path: Path) -> Tuple[str, int]:
    h, n = hashlib.sha256(), 0
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(_CHUNK), b""):
            h.update(block)
            n += len(block)
    return h.hexdigest(), n


def _member_hash(zf: zipfile.ZipFile, name: str, algo: str) -> Tuple[str, int]:
    h, n = hashlib.new(algo), 0
    with zf.open(name) as fh:
        for block in iter(lambda: fh.read(_CHUNK), b""):
            h.update(block)
            n += len(block)
    return h.hexdigest(), n


def _split_hash(value) -> Tuple[str, str]:
    """('sha256', hex) from 'sha256:<hex>'; ('', '') when the cell is not in that form."""
    algo, sep, digest = str(value or "").partition(":")
    algo = algo.strip().lower()
    if not sep or algo not in _ALGOS or not digest.strip():
        return "", ""
    return algo, digest.strip().lower()


def _read_json(zf: zipfile.ZipFile, name: str):
    if zf.getinfo(name).file_size > _JSON_CAP:
        raise ValueError("larger than the %d MB this reads" % (_JSON_CAP >> 20))
    return json.loads(zf.read(name).decode("utf-8"))


def _extras(package: dict) -> dict:
    """Where a capture tool's own fields sit: under ``extras``, or at the top level."""
    extras = package.get("extras")
    return extras if isinstance(extras, dict) else package


def state_name(state, states) -> str:
    """Scoop writes the state as an index into its list of names; other tools may write a name.
    The recorder in ``wt.dossier.cdp_capture`` writes the name."""
    if isinstance(state, bool):
        return ""
    if isinstance(state, int) and isinstance(states, list) and 0 <= state < len(states):
        return str(states[state])
    return state if isinstance(state, str) else ""


def _has_capture_ip(extras: dict) -> bool:
    info = extras.get("provenanceInfo")
    if not isinstance(info, dict):
        return False
    ip = info.get("captureIp")
    return isinstance(ip, str) and bool(ip.strip()) and ip.strip().upper() != "UNKNOWN"


def _recorder_fields(extras: dict, rep: Report) -> None:
    """The three register cells the recorder in ``wt.dossier.cdp_capture`` writes into the package. A field of the
    wrong kind is left blank; the text is the captured page's, so it is checked again where it
    is used."""
    recorder = extras.get("recorder")
    if not isinstance(recorder, dict):
        return
    for key, attr in (("resolvedUrl", "resolved_url"), ("contentType", "content_type")):
        value = recorder.get(key)
        if isinstance(value, str):
            setattr(rep, attr, value[:2000])
    count = recorder.get("exchanges")
    if isinstance(count, int) and not isinstance(count, bool) and count >= 0:
        rep.exchanges = str(count)


def _pages(zf: zipfile.ZipFile, rep: Report) -> None:
    """The package's page list. Its text comes from the captured page, so it is read as a
    stream, up to a size and a row limit, and a list past either is a note."""
    try:
        size = zf.getinfo(PAGES).file_size
    except KeyError:
        rep.warnings.append("no readable %s" % PAGES)
        return
    if size > _PAGES_CAP:
        rep.warnings.append("%s is larger than the %d MB this reads, so no page is listed"
                            % (PAGES, _PAGES_CAP >> 20))
        return
    with zf.open(PAGES) as raw:
        for n, line in enumerate(io.TextIOWrapper(raw, encoding="utf-8", errors="replace"), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                rep.warnings.append("%s line %d is not JSON" % (PAGES, n))
                if len(rep.warnings) > 20:
                    return
                continue
            if isinstance(row, dict) and row.get("url"):
                if len(rep.pages) >= _PAGES_MAX:
                    rep.warnings.append("the page list stopped at %d rows; the package holds more pages"
                                        % _PAGES_MAX)
                    return
                rep.pages.append((str(row["url"]), str(row.get("ts", ""))))


def verify(path) -> Report:
    """Read a WACZ and report whether it is whole. Never raises for a bad file: the problems
    are in the report."""
    path = Path(path)
    rep = Report(path=str(path))
    if not path.is_file():
        rep.problems.append("no such file")
        return rep
    rep.sha256, rep.bytes = file_sha256(path)
    if not zipfile.is_zipfile(path):
        rep.problems.append("not a zip file, so not a WACZ")
        return rep
    try:
        with zipfile.ZipFile(path) as zf:
            _verify_open(zf, rep)
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
        rep.problems.append("the zip could not be read: %s" % exc)
    return rep


def _verify_open(zf: zipfile.ZipFile, rep: Report) -> None:
    members = {i.filename: i for i in zf.infolist() if not i.is_dir()}
    for name in members:
        if name.startswith(("/", "\\")) or ".." in name.replace("\\", "/").split("/"):
            rep.problems.append("member with an unsafe path: %s" % name)
    if PACKAGE not in members:
        rep.problems.append("no %s, so nothing states what the package holds" % PACKAGE)
        return
    try:
        package = _read_json(zf, PACKAGE)
    except (ValueError, UnicodeDecodeError) as exc:
        rep.problems.append("%s is not readable JSON: %s" % (PACKAGE, exc))
        return
    if not isinstance(package, dict):
        rep.problems.append("%s is not a JSON object" % PACKAGE)
        return
    rep.wacz_version = str(package.get("wacz_version", ""))
    rep.software = str(package.get("software", ""))
    rep.created = str(package.get("created", ""))
    rep.main_page_url = str(package.get("mainPageUrl", "") or "")
    rep.main_page_date = str(package.get("mainPageDate", "") or "")
    extras = _extras(package)
    rep.state = state_name(extras.get("state"), extras.get("states"))
    rep.capture_ip_in_package = _has_capture_ip(extras)
    _recorder_fields(extras, rep)

    resources = package.get("resources")
    if not isinstance(resources, list) or not resources:
        rep.problems.append("%s lists no resources" % PACKAGE)
        resources = []
    listed = set()
    for res in resources:
        name = str(res.get("path", "")) if isinstance(res, dict) else ""
        if not name:
            rep.problems.append("a resource has no path")
            continue
        listed.add(name)
        if name not in members:
            rep.problems.append("listed but missing: %s" % name)
            continue
        algo, want = _split_hash(res.get("hash"))
        if not algo:
            rep.problems.append("no usable hash for %s" % name)
            continue
        got, size = _member_hash(zf, name, algo)
        if got != want:
            rep.problems.append("hash differs: %s" % name)
        if isinstance(res.get("bytes"), int) and res["bytes"] != size:
            rep.problems.append("size differs: %s" % name)
    rep.resources = len(listed)
    for name in sorted(set(members) - listed - {PACKAGE, DIGEST}):
        rep.warnings.append("in the zip but not listed, so no hash covers it: %s" % name)
    rep.warcs = sum(1 for n in listed if n.startswith("archive/")
                    and n.lower().endswith((".warc", ".warc.gz")))
    if not rep.warcs:
        rep.problems.append("no WARC under archive/, so the package holds no capture")

    if DIGEST in members:
        try:
            digest = _read_json(zf, DIGEST)
        except (ValueError, UnicodeDecodeError):
            digest = None
        if not isinstance(digest, dict):
            rep.problems.append("%s is not readable JSON" % DIGEST)
        else:
            algo, want = _split_hash(digest.get("hash"))
            if not algo:
                rep.problems.append("%s carries no usable hash" % DIGEST)
            elif _member_hash(zf, PACKAGE, algo)[0] != want:
                rep.problems.append("%s does not match %s" % (DIGEST, PACKAGE))
            rep.signed = isinstance(digest.get("signedData"), dict) and bool(digest["signedData"])
    else:
        rep.warnings.append("no %s, so nothing fixes the package file itself" % DIGEST)
    _pages(zf, rep)


def summary_subset(summary) -> Dict[str, str]:
    """The allow-listed cells of a capture tool's summary. Reads SUMMARY_KEYS and nothing else."""
    if not isinstance(summary, dict):
        raise CaptureError("the summary is not a JSON object")
    kept = {k: summary.get(k) for k in SUMMARY_KEYS}
    urls = kept["exchangeUrls"]
    attachments = kept["attachments"]

    def text(value) -> str:
        return value if isinstance(value, str) else ""

    return {
        "state": state_name(kept["state"], kept["states"]),
        "url": text(kept["targetUrl"]),
        "resolved_url": text(kept["targetUrlResolved"]),
        "content_type": text(kept["targetUrlContentType"]),
        "started_at": text(kept["startedAt"]),
        "exchanges": str(len(urls)) if isinstance(urls, list) else "",
        "attachments": ";".join(sorted(attachments)) if isinstance(attachments, dict) else "",
    }


def _same_page(a: str, b: str) -> bool:
    return a.strip().rstrip("/").lower() == b.strip().rstrip("/").lower()


def capture_row(wacz, source_id: str, summary=None, note: str = "",
                now: Optional[datetime] = None) -> Dict[str, str]:
    """One register row for a verified capture. Raises CaptureError when the package is not
    whole, when the capture did not finish, or when the summary is for another page."""
    source_id = (source_id or "").strip()
    if not source_id:
        raise CaptureError("a capture is recorded against a source id")
    rep = verify(wacz)
    if not rep.ok:
        raise CaptureError("the package is not whole: " + "; ".join(rep.problems))
    if summary is not None:
        cells = summary_subset(summary)
    else:
        cells = {"resolved_url": rep.resolved_url, "content_type": rep.content_type,
                 "exchanges": rep.exchanges}
    state = cells.get("state") or rep.state
    if state and state not in USABLE_STATES:
        raise CaptureError("the capture's state is %s, and only %s hold a usable copy"
                           % (state, " and ".join(USABLE_STATES)))
    package_urls = [u for u, _ in rep.pages] + ([rep.main_page_url] if rep.main_page_url else [])
    url = cells.get("url") or rep.main_page_url or (rep.pages[0][0] if rep.pages else "")
    if cells.get("url") and package_urls:
        asked = [cells["url"], cells.get("resolved_url", "")]
        if not any(_same_page(a, p) for a in asked if a for p in package_urls):
            raise CaptureError("the summary is for %s and the package's pages do not include it"
                               % cells["url"])
    for cell in (url, cells.get("resolved_url", "")):
        if (cell or cell is url) and not cell.lower().startswith(_WEB):
            raise CaptureError("a capture is recorded for an http or https page, and this one is %r"
                               % cell[:80])
    now = now or datetime.now(timezone.utc)
    return {
        "source_id": source_id,
        "url": url,
        "resolved_url": cells.get("resolved_url", ""),
        "content_type": cells.get("content_type", ""),
        "started_at": cells.get("started_at") or rep.main_page_date or rep.created,
        "state": state,
        "wacz_file": Path(rep.path).name,
        "wacz_sha256": rep.sha256,
        "wacz_bytes": str(rep.bytes),
        "wacz_version": rep.wacz_version,
        "software": rep.software,
        "resources": str(rep.resources),
        "warcs": str(rep.warcs),
        "pages": str(len(rep.pages)),
        "exchanges": cells.get("exchanges", ""),
        "attachments": cells.get("attachments", ""),
        "signed": "yes" if rep.signed else "no",
        "capture_ip_in_package": "yes" if rep.capture_ip_in_package else "no",
        "verified_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": " ".join((note or "").split()),
    }


def load_captures(path) -> List[Dict[str, str]]:
    path = Path(path)
    if not path.is_file():
        return []
    with open(path, encoding="utf-8", newline="") as fh:
        return [dict(r) for r in csv.DictReader(fh)]


def write_capture(row: Dict[str, str], path) -> Path:
    """Add the row, replacing an earlier row for the same source id and the same file bytes.
    Another capture of the same source is a new row: both copies are held. Cells come from the
    captured page and its tool, so each is written in a form a spreadsheet will not run."""
    path = Path(path)
    row = {c: neutralise_cell(row.get(c, "")) for c in CAPTURE_COLS}
    key = (row["source_id"], row["wacz_sha256"])
    rows = [r for r in load_captures(path) if (r.get("source_id"), r.get("wacz_sha256")) != key]
    rows.append(row)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CAPTURE_COLS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in CAPTURE_COLS})
    return path


def recheck(path) -> List[Tuple[Dict[str, str], str]]:
    """Each register row with what its file shows now: same, changed, missing or broken. The
    file is looked for beside the register."""
    path = Path(path)
    out = []
    for row in load_captures(path):
        name = Path(row.get("wacz_file", "")).name       # a file beside the register, never a path
        held = path.parent / name
        if name.startswith("'") and not held.is_file():   # the name as it was before write_capture
            held = path.parent / name[1:]
        if not name or not held.is_file():
            out.append((row, "missing"))
            continue
        rep = verify(held)
        if rep.sha256 != row.get("wacz_sha256"):
            out.append((row, "changed"))
        elif not rep.ok:
            out.append((row, "broken"))
        else:
            out.append((row, "same"))
    return out

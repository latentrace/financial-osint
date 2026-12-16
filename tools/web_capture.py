"""Make, check and record a held web capture (a WACZ) in the capture register.

    python3 tools/web_capture.py capture <url> --source-id <id> [--out-dir <dir>] [--note <text>]
    python3 tools/web_capture.py verify  <file.wacz>
    python3 tools/web_capture.py record  <file.wacz> --source-id <id> [--summary <summary.json>]
                                         [--register <captures.csv>] [--note <text>]
    python3 tools/web_capture.py recheck [--register <captures.csv>]

``capture`` records the page with the installed Chrome over its DevTools protocol
(wt/dossier/cdp_capture.py), packs the WACZ (wt/dossier/wacz_write.py), verifies it, reads every
index line back by its offset, searches the package for the machine's user name and home path,
and writes the register row. It refuses an address that is not http or https and a target whose
host has a private address, and says so when Chrome is missing. The capture goes into a new
folder, ``work/web_capture/<source id>/<UTC time>/``, unless ``--out-dir`` names one; the WACZ,
the recorded parts and ``captures.csv`` sit together there. Chrome does the navigating, in a
fresh profile with no cookies, so there is no signed-in capture; this tool's own connections go
to 127.0.0.1 only. A capture is never re-run to match an older one: each package names the
Chrome build that made it.

``verify`` says whether a package is whole: every member it lists is there at its stated size
and hash, and it holds a WARC. ``record`` verifies, then writes one row to the register, which by
default is ``captures.csv`` beside the WACZ, so the row and the file travel together. ``recheck``
runs every row's file again and says same, changed, missing or broken.

``record --summary`` reads another capture tool's JSON summary through an allow-list
(wt/dossier/web_capture.py::SUMMARY_KEYS): such a summary can hold the tool's options, local
paths and the capturing address, and none of that is copied. Keep a raw summary out of the
repository and out of anything you share.

Exit codes: 0 whole, written, or every row the same; 1 the capture failed, the package is not
whole, the capture is refused, or a row changed, went missing or broke; 2 bad arguments.
ASCII-only stdout, and no path above the repository is printed.
"""
import argparse
import getpass
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from wt import paths  # noqa
from wt.dossier import cdp_capture, wacz_write  # noqa
from wt.dossier.web_capture import (CAPTURE_COLS, CaptureError, capture_row, recheck,  # noqa
                                    verify, write_capture)

REGISTER_NAME = "captures.csv"


def _ascii(text) -> str:
    return str(text).encode("ascii", "backslashreplace").decode("ascii")


def _shown(path) -> str:
    """A path as printed: inside the repository, relative to it; outside it, the name only, so
    no home folder reaches the printout."""
    path = Path(path).resolve()
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return path.name


def _print_report(rep) -> None:
    print("WACZ      %s" % _ascii(rep.path))
    print("sha256    %s  (%d bytes)" % (rep.sha256 or "-", rep.bytes))
    if rep.wacz_version or rep.software:
        print("format    WACZ %s, written by %s" % (rep.wacz_version or "?", _ascii(rep.software or "?")))
    print("holds     %d listed members, %d WARC, %d pages" % (rep.resources, rep.warcs, len(rep.pages)))
    for url, ts in rep.pages[:5]:
        print("  page    %s  %s" % (_ascii(url), _ascii(ts)))
    if len(rep.pages) > 5:
        print("  ...     %d more pages" % (len(rep.pages) - 5))
    if rep.state:
        print("state     %s" % _ascii(rep.state))
    print("signed    %s" % ("yes" if rep.signed else "no"))
    print("capture address in the package: %s" % ("YES" if rep.capture_ip_in_package else "no"))
    for w in rep.warnings:
        print("note      %s" % _ascii(w))
    for p in rep.problems:
        print("PROBLEM   %s" % _ascii(p))
    print("RESULT    %s" % ("whole" if rep.ok else "NOT WHOLE"))


def cmd_verify(args) -> int:
    rep = verify(args.wacz)
    _print_report(rep)
    return 0 if rep.ok else 1


def cmd_record(args) -> int:
    summary = None
    if args.summary:
        try:
            summary = json.loads(Path(args.summary).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print("REFUSED   the summary could not be read: %s" % _ascii(exc))
            return 1
    try:
        row = capture_row(args.wacz, args.source_id, summary=summary, note=args.note)
    except CaptureError as exc:
        print("REFUSED   %s" % _ascii(exc))
        return 1
    register = Path(args.register) if args.register else Path(args.wacz).resolve().parent / REGISTER_NAME
    write_capture(row, register)
    print("RECORDED  %s  %s  %s" % (_ascii(row["source_id"]), row["wacz_sha256"], _ascii(row["url"])))
    print("register  %s" % _ascii(register))
    _row_notes(row)
    return 0


def _row_notes(row) -> None:
    if row["state"] == "PARTIAL":
        print("note      the capture is PARTIAL: it hit a time or size limit, so read the copy before relying on it")
    if row["capture_ip_in_package"] == "yes":
        print("note      the package carries the capturing address; it does not go to a partner as it is")


def _folder_name(source_id: str) -> str:
    """The source id as a folder and file name: letters, digits, dot, dash and underscore."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", source_id.strip()).strip("._")


def _personal_needles():
    """The machine's home path in the forms a file could hold it, and the user name inside a
    path. They are searched for and never printed."""
    home = str(Path.home())
    try:
        user = getpass.getuser()
    except (KeyError, OSError, ImportError):
        user = ""
    needles = {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}
    if user:
        needles |= {"\\users\\" + user, "\\\\users\\\\" + user, "/users/" + user, "/home/" + user}
    return sorted(n for n in needles if len(n) > 3)


def _print_capture(cap) -> None:
    print("browser   %s, DevTools protocol %s" % (_ascii(cap.browser or "?"), _ascii(cap.protocol or "?")))
    print("recorded  %s: %d exchanges, %.1f s" % (cap.state, len(cap.exchanges), cap.seconds))
    for step in cap.steps:
        print("  step    %s: %s (%d ms)" % (_ascii(step["name"]), _ascii(step["outcome"]), step["ms"]))
    for warning in cap.warnings:
        print("warning   %s" % _ascii(warning))


def cmd_capture(args) -> int:
    url = args.url.strip()
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        print("USAGE     capture takes an http or https address, and this is %s" % _ascii(url[:120]))
        return 2
    folder = _folder_name(args.source_id)
    if not folder:
        print("USAGE     the source id %s names no folder; use letters, digits, dot, dash or underscore"
              % _ascii(args.source_id[:80]))
        return 2
    kind = cdp_capture.host_kind(parts.hostname)
    if kind != "public":
        print("REFUSED   %s %s, and the capture takes public pages only" % (
            _ascii(parts.hostname), "has a private address" if kind == "private" else "does not resolve"))
        return 1
    try:
        chrome = cdp_capture.find_chrome()
    except cdp_capture.CaptureFailed as exc:
        print("REFUSED   %s" % _ascii(exc))
        return 1
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.out_dir) if args.out_dir else paths.WORK / "web_capture" / folder / stamp
    stem = "%s_%s" % (folder, stamp)
    print("CAPTURE   %s  (source %s)" % (_ascii(url), _ascii(args.source_id)))
    try:
        cap = cdp_capture.capture(url, chrome=chrome)
    except cdp_capture.CaptureFailed as exc:
        print("FAILED    %s" % _ascii(exc))
        return 1
    record_dir = cdp_capture.write_record(cap, out_dir / stem)
    _print_capture(cap)
    print("record    %s" % _ascii(_shown(record_dir)))
    wacz = wacz_write.pack(record_dir, out_dir / (stem + ".wacz"))
    rep = verify(wacz)
    rep.path = _shown(wacz)
    _print_report(rep)
    rows = wacz_write.read_back(wacz)
    whole = sum(1 for r in rows if r["ok"])
    print("index     %d of %d indexed records read back whole" % (whole, len(rows)))
    for r in rows:
        if not r["ok"]:
            print("PROBLEM   %s  %s" % (_ascii(r["url"][:100]), _ascii(r["problem"])))
    hits = wacz_write.personal_hits(wacz, _personal_needles())
    print("personal  the machine's user name or home path in the package: %s" % ("YES" if hits else "no"))
    if cap.state == "FAILED":
        print("FAILED    the capture's state is FAILED, so no row is written")
        return 1
    if not rep.ok or whole != len(rows) or hits:
        print("REFUSED   the package is not whole, an index line does not read back, or it names this machine")
        return 1
    try:
        row = capture_row(wacz, args.source_id, note=args.note)
    except CaptureError as exc:
        print("REFUSED   %s" % _ascii(exc))
        return 1
    register = out_dir / REGISTER_NAME
    write_capture(row, register)
    print("RECORDED  %s  %s  %s" % (_ascii(row["source_id"]), row["wacz_sha256"], _ascii(row["url"])))
    print("register  %s" % _ascii(_shown(register)))
    for col in CAPTURE_COLS:
        print("  %-22s %s" % (col, _ascii(row[col])))
    _row_notes(row)
    if cap.warnings:
        print("note      read the warnings above before relying on the copy")
    print("note      a whole package is not proof it shows the record: read the screenshot")
    return 0


def cmd_recheck(args) -> int:
    register = Path(args.register) if args.register else Path.cwd() / REGISTER_NAME
    results = recheck(register)
    if not results:
        print("no rows in %s" % _ascii(register))
        return 2
    bad = 0
    for row, outcome in results:
        bad += outcome != "same"
        print("%-8s  %s  %s" % (outcome, _ascii(row.get("source_id", "")), _ascii(row.get("wacz_file", ""))))
    print("RECHECK   %d rows, %d not the same" % (len(results), bad))
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Make, check and record a held web capture (a WACZ).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture")
    c.add_argument("url")
    c.add_argument("--source-id", required=True)
    c.add_argument("--out-dir")
    c.add_argument("--note", default="")
    c.set_defaults(fn=cmd_capture)
    v = sub.add_parser("verify")
    v.add_argument("wacz")
    v.set_defaults(fn=cmd_verify)
    r = sub.add_parser("record")
    r.add_argument("wacz")
    r.add_argument("--source-id", required=True)
    r.add_argument("--summary")
    r.add_argument("--register")
    r.add_argument("--note", default="")
    r.set_defaults(fn=cmd_record)
    k = sub.add_parser("recheck")
    k.add_argument("--register")
    k.set_defaults(fn=cmd_recheck)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

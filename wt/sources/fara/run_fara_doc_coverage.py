"""FARA filing-coverage report and fetch plan (read-only, network-free).

Answers, from canon alone: which registrations does the graph hold filings for,
which filing types, and what is missing. Reads `documents_v2.csv`; writes only
under --out; fetches nothing; mints nothing.

    python3 -m wt.sources.fara.run_fara_doc_coverage [--out work/<job>/] \
        [--wanted work/<job>/wanted_urls.txt] [--reg 90435,90436] [--missing-type Supplemental-Statement]

Why it is read-only. The pull it plans is kickoff-gated
(`lt-hydration-kickoff`), so the plan is the deliverable here and the fetch is a
separate, gated leg. Egress is lane-dependent, not a property of the source: the remote
container's proxy refuses `efile.fara.gov` (measured 2026-09-10, 09-11, 09-21) while the
keyboard reaches it fine (1,577 filings fetched 2026-09-21).

--wanted takes any text carrying eFile document urls (a report's extracted link
list, a bulk-file excerpt, an index dump). Every url it recognises that canon
does not already hold becomes a row of `fetch_plan.csv`. Nothing in this module
asserts a planned filing EXISTS -- it asserts only that canon lacks it.
"""
import argparse
import csv
import io
import os

from wt.paths import DATA
from wt.sources.fara.fara_docs import (
    DOC_TYPES, coverage_by_registrant, doc_refs_from_text, doc_url,
    held_doc_refs, plan_fetch, registrants_without,
)


def load_held(documents_csv=None):
    path = documents_csv or os.path.join(str(DATA), "documents_v2.csv")
    with io.open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return held_doc_refs(rows)


def _reg_sort(regs):
    return sorted(regs, key=lambda r: (0, int(r)) if r.isdigit() else (1, 0))


def write_coverage(refs, out_dir):
    cov = coverage_by_registrant(refs)
    path = os.path.join(out_dir, "doc_coverage.csv")
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["reg_number", "filings_held"] + list(DOC_TYPES) + ["other"])
        for reg in _reg_sort(cov):
            counter = cov[reg]
            known = {t: counter.get(t, 0) for t in DOC_TYPES}
            other = sum(n for t, n in counter.items() if t not in DOC_TYPES)
            w.writerow([reg, sum(counter.values())] + [known[t] for t in DOC_TYPES] + [other])
    return path, cov


def write_plan(plan, out_dir):
    path = os.path.join(out_dir, "fetch_plan.csv")
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["reg_number", "doc_type", "filed", "seq", "url"])
        for ref in plan:
            w.writerow([ref.reg, ref.doc_type, ref.filed, ref.seq, doc_url(ref)])
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="FARA filing coverage and fetch plan (read-only, no network)")
    ap.add_argument("--documents", default=None, help="documents_v2.csv (default: canon)")
    ap.add_argument("--out", default=None, help="write the CSVs to this directory")
    ap.add_argument("--wanted", default=None,
                    help="text file carrying eFile document urls; the plan is these minus held")
    ap.add_argument("--reg", default="", help="comma-separated registrations to report on")
    ap.add_argument("--missing-type", default="Supplemental-Statement",
                    help="report registrations holding no filing of this type")
    args = ap.parse_args(argv)

    held = load_held(args.documents)
    only = {r.strip() for r in args.reg.split(",") if r.strip()}
    if only:
        held = [r for r in held if r.reg in only]

    cov = coverage_by_registrant(held)
    print("FARA filing coverage (read-only; no fetch)")
    print("  registrations with at least one filing held: %d" % len(cov))
    print("  filings held: %d" % len(held))
    totals = {}
    for counter in cov.values():
        for doc_type, n in counter.items():
            totals[doc_type] = totals.get(doc_type, 0) + n
    for doc_type in list(DOC_TYPES) + sorted(set(totals) - set(DOC_TYPES)):
        if totals.get(doc_type):
            print("    %-24s %d" % (doc_type, totals[doc_type]))

    without = registrants_without(held, args.missing_type)
    print("  registrations holding NO %s: %d of %d%s"
          % (args.missing_type, len(without), len(cov),
             (" -- " + ", ".join(without[:12]) + ("..." if len(without) > 12 else "")) if without else ""))

    plan = []
    if args.wanted:
        with io.open(args.wanted, encoding="utf-8", errors="replace") as fh:
            wanted = doc_refs_from_text(fh.read())
        plan = plan_fetch(wanted, held)
        print("  wanted: %d recognised filing refs; NOT held: %d" % (len(wanted), len(plan)))

    if args.out:
        os.makedirs(args.out, exist_ok=True)
        cov_path, _ = write_coverage(held, args.out)
        print("  wrote %s" % cov_path)
        if args.wanted:
            print("  wrote %s" % write_plan(plan, args.out))
    else:
        print("  (no --out: nothing written)")

    # This tool plans; it never fetches and never writes canon. Whether
    # efile.fara.gov is reachable depends on the lane the fetch runs in, so the footer makes
    # no claim about it. A tool states what IT did, never what the network can do.
    print("\nPlan only: this tool never fetches and never writes canon. The fetch is")
    print("kickoff-gated (lt-hydration-kickoff) and egress is lane-dependent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

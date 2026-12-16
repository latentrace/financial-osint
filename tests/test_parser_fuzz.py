"""Seeded corpus fuzz over the pure parse layer (apply pass, the maintainer go
2026-09-01 "make the improvements").

Every row of canon enters through these parsers, and until this file none of them
had ever been handed a malformed input on purpose. The contract under test: for
inputs of the TYPE each parser's caller actually feeds it (note/title strings for
the string parsers, JSON-shaped record dicts for the API normalizers, page text
for the HTML extractors), the parser returns normally or raises only its
documented exception classes. Anything else is a crash bug: on a live run it
kills or silently truncates a batch instead of kicking the row out.

Deterministic by construction (no flake surface): one fixed seed, mutations
derived from in-file seed corpora, no network, no files written, no live
canonical read. The pinned-repro tests at the bottom are the regression ratchet
for the crashes this file caught on its first red run (proven red before the
parser fixes landed, same session); the fuzz loops keep hunting around them.
"""
import random

from wt import money
from wt.sources.court.court_parse import (normalize_attorney, normalize_docket,
                                          normalize_party)
from wt.sources.fara.fara_parse import automap_columns, extract_for_registrants
from wt.sources.fec.fec_parse import (clean_committee_name, normalize_contribution,
                                      parse_amount)

SEED = 20260901

# Characters that break real-world parsers: delimiters, quotes, currency noise,
# control chars, RTL/zero-width marks, HTML metachars, escapes.
_NASTY = list("$,.\"'<>&%\\/|;:()[]{}") + ["\x00", "\t", "\n", "\r", "​",
                                           "‮", "﻿", "\U0001f4b0", "é", "—"]


def _mutate_text(rng, s):
    """One deterministic mutation of `s` drawn from the classic corpus ops."""
    op = rng.randrange(6)
    if not s or op == 0:                      # insert junk
        i = rng.randrange(len(s) + 1)
        return s[:i] + rng.choice(_NASTY) * rng.randrange(1, 4) + s[i:]
    if op == 1:                               # delete a span
        i = rng.randrange(len(s))
        return s[:i] + s[i + rng.randrange(1, min(4, len(s) - i) + 1):]
    if op == 2:                               # duplicate a span
        i = rng.randrange(len(s))
        j = min(len(s), i + rng.randrange(1, 6))
        return s[:j] + s[i:j] + s[j:]
    if op == 3:                               # truncate
        return s[:rng.randrange(len(s))]
    if op == 4:                               # repeat one char into a run
        i = rng.randrange(len(s))
        return s[:i] + s[i] * rng.randrange(2, 40) + s[i + 1:]
    return "".join(rng.sample(s, len(s)))     # shuffle


def _texts(rng, seeds, n):
    pool = list(seeds)
    for _ in range(n):
        base = rng.choice(pool)
        t = _mutate_text(rng, base)
        pool.append(t)
        yield t


_JSONISH = [None, "", " ", "x", "Wire fraud", 0, 5, -1, 3.14, True, False,
            [], {}, [5], ["x"], [None], [{"name": 5}], [{"name": None}],
            [{"name": ["deep"]}], {"name": "x"}, [[]], "9" * 300, "‮[]"]


def _record(rng, keys):
    return {k: rng.choice(_JSONISH) for k in keys if rng.random() < 0.8}


def _no_crash(surface, calls, allowed=()):
    """Run every thunk; anything raised outside `allowed` is a finding. The
    assertion message carries the repro inputs -- the failure IS the repro."""
    findings = []
    for repro, thunk in calls:
        try:
            thunk()
        except allowed:
            pass
        except Exception as e:            # noqa: BLE001 -- the point is the net
            findings.append((repro, e))
    assert not findings, "%s crashed on %d input(s); first repros: %s" % (
        surface, len(findings),
        "; ".join("%.120r -> %r" % (r, e) for r, e in findings[:5]))


# ---------------------------------------------------------------- money

def test_fuzz_money_parse_raises_only_valueerror():
    rng = random.Random(SEED)
    seeds = ["6600000000", "0", "12.5", "-3", "1,000", " 42 ", "1e9", "USD", ""]
    curs = ["USD", "JPY", "BHD", "usd", "XXX", "DOLLARS", "", "U$D", "EURO"]
    calls = [((a, c), (lambda a=a, c=c: money.Money.parse(a, c)))
             for a in _texts(rng, seeds, 300) for c in [rng.choice(curs)]]
    calls += [((v, "USD"), (lambda v=v: money.Money.parse(v, "USD"))) for v in _JSONISH]
    _no_crash("Money.parse", calls, allowed=(ValueError,))


def test_fuzz_money_minor_units_raises_only_unknowncurrency():
    rng = random.Random(SEED + 1)
    calls = []
    for _ in range(200):
        cur = "".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(3))
        m = money.Money.parse(str(rng.randrange(10 ** 9)), cur)
        calls.append(((m.amount, cur), m.to_minor_units))
    _no_crash("Money.to_minor_units", calls, allowed=(money.UnknownCurrency,))


def test_fuzz_is_integer_amount_is_total():
    _no_crash("is_integer_amount",
              [(v, (lambda v=v: money.is_integer_amount(v))) for v in _JSONISH])


# ------------------------------------------------------------------- fec_parse

def test_fuzz_fec_parse_amount_never_raises():
    rng = random.Random(SEED + 2)
    seeds = ["settled for $1.6B in 2019", "$250,000 fine", "$10 million",
             "paid $5", "$7m to the fund", "$,", "$", "no money here"]
    calls = [(t, (lambda t=t: parse_amount(t))) for t in _texts(rng, seeds, 500)]
    calls.append((None, lambda: parse_amount(None)))
    _no_crash("parse_amount", calls)


def test_fuzz_fec_clean_committee_name_never_raises():
    rng = random.Random(SEED + 3)
    seeds = ["ACME PAC (American Corn Millers Etc)", "(", "))((", "Committee"]
    calls = [(t, (lambda t=t: clean_committee_name(t))) for t in _texts(rng, seeds, 300)]
    calls.append((None, lambda: clean_committee_name(None)))
    _no_crash("clean_committee_name", calls)


def test_fuzz_fec_normalize_contribution_never_raises():
    rng = random.Random(SEED + 4)
    keys = ("contribution_receipt_amount", "contributor_aggregate_ytd",
            "contributor_name", "contribution_receipt_date", "sub_id",
            "image_number", "pdf_url")
    calls = [(r, (lambda r=r: normalize_contribution(r)))
             for r in (_record(rng, keys) for _ in range(300))]
    _no_crash("normalize_contribution", calls)


# ----------------------------------------------------------------- court_parse

def test_fuzz_court_normalizers_never_raise():
    rng = random.Random(SEED + 5)
    keys = ("id", "docket_id", "docketId", "case_name", "caseName", "court",
            "court_id", "docket_number", "date_filed", "name", "party_types",
            "partyTypes", "organizations", "attorney_organizations", "contact_raw")
    calls = []
    for _ in range(300):
        rec = _record(rng, keys)
        calls.append((rec, (lambda r=rec: normalize_docket(r))))
        calls.append((rec, (lambda r=rec: normalize_party(r))))
        calls.append((rec, (lambda r=rec: normalize_attorney(r))))
    _no_crash("court normalize_*", calls)


# ------------------------------------------------------------------ fara_parse

def test_fuzz_fara_automap_and_extract_never_raise():
    rng = random.Random(SEED + 6)
    hdr_seeds = ["Registration_Number", "Foreign Principal", "Country/Location",
                 "Fees", "Services", "", "REGISTRATION  number", "location!"]
    headers = [list(_texts(rng, hdr_seeds, 6)) for _ in range(60)]
    calls = [(h, (lambda h=h: automap_columns(h))) for h in headers]
    row_keys = ("Registration_Number", "Foreign Principal", "Country", "Fees")
    for h in headers[:30]:
        colmap = automap_columns(h)
        rows = [_record(rng, row_keys) for _ in range(4)]
        calls.append(((h, rows),
                      (lambda r=rows, c=colmap:
                       extract_for_registrants(r, c, {"90432": "O90001"}))))
    _no_crash("fara automap/extract", calls)


# ------------------------------------------------- pinned repros (the ratchet)
# Each of these crashed on this file's first red run; the exact inputs stay
# pinned so the fix can never regress silently.

def test_parse_amount_comma_only_capture_is_none():
    # "$," satisfies the [\d,]+ capture with commas alone; float("") crashed.
    assert parse_amount("$,") is None
    assert parse_amount("$,,,") is None


def test_parse_amount_absurd_magnitude_is_none():
    # 400 digits overflows float to inf; int(inf) crashed. Not a real amount.
    assert parse_amount("$" + "9" * 400) is None


def test_parse_amount_still_reads_real_notes():
    assert parse_amount("settled for $1.6B in 2019") == 1_600_000_000
    assert parse_amount("$250,000 fine") == 250_000
    assert parse_amount("$10 million") == 10_000_000
    assert parse_amount("no money here") is None


def test_court_party_and_attorney_coerce_nonstring_names():
    # CourtListener drift axis: a non-string name inside the nested list hit
    # .strip() on an int. Coerced like every other court field now.
    assert normalize_party({"name": "ACME", "party_types": [{"name": 7}]}
                           )["party_type"] == "7"
    assert normalize_attorney({"name": "A", "organizations": [{"name": 7}]}
                              )["firm"] == "7"

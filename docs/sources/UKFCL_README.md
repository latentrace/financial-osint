# UK Find Case Law: operator guide

Catalogue row LEGAL-27. Driver `wt/sources/ukfcl/`; its tests and their
fixtures are private. Lead-emit-only: the driver writes no canon, matches nothing against canon and
fetches no judgment.

## What it answers

Whether a name appears in a published judgment of the senior courts and tribunals of England and Wales
since 2001 (party, witness, counsel or mention), by full-text phrase search over the National Archives'
Atom feed. It is not a docket index: unreported cases and most county-court matters are absent, so a zero
is a zero on published judgments only. A hit is an index entry (title, court, neutral citation, date,
link). Read the judgment at the custodian before stating anything from it.

## Run it

```
python3 -m wt.sources.ukfcl.run_ukfcl --probe
python3 -m wt.sources.ukfcl.run_ukfcl --search "Jane Q. Example" --variants
python3 -m wt.sources.ukfcl.run_ukfcl --search "Jane Q. Example" --from-raw work/ukfcl/search_jane_q_example/raw
```

- `--probe` runs the control, a party in long-running commercial litigation, which must return at
  least 20 entries on page 1 (50 at each of the desk's captures). Every `--search` runs the control first; a miss ends the run with exit 2,
  because a zero from a source that failed its control is void.
- `--variants` also queries the spellings `wt/sources/_base/name_variants.py` makes of the name, at most
  `--max-variants` (default 12) including the name as written. When the cap bites, the Latin readings of
  a non-Latin name and the form without middle names are kept first. Each query is logged with
  `variant_of` set to the base query, so `search_record.md` shows what each variant found that no other
  did.
- A live run writes `work/ukfcl/search_<name>/` with `results.csv`, `search_log.csv`,
  `search_record.md` and `raw/` (every response, with an sha256 manifest). `--from-raw` replays that
  cache with no egress and writes no new cache.

Exit codes: 2 a control MISS, a SCHEMA-MISMATCH (a reply that is not an Atom feed) or a raw-cache miss;
3 EGRESS-STOP (the host is not reachable from this machine; report it and do not route around it).

## Rules and hazards

- The query is a quoted phrase; bare words return word soup. A double quote inside a name is dropped.
- Only page 1 is read (50 entries). When the feed names more pages the log note says "page 1 of N; later
  pages not read", so a count of 50 is a floor.
- A variant hit is a lead and names the variant that found it. Variants of two different people overlap
  ("Jane A. Example" and "Jane B. Example" both make "Jane Example"), so a shared hit identifies nothing; the
  entity-resolution procedure decides identity. A suffix (Jr., Sr.) is never dropped.
- The parser refuses a feed that declares a DOCTYPE or ENTITY, or that is not UTF-8, before parsing it.
  An Atom feed needs neither, and the refusal stands in for a hardened XML library (a new dependency is
  surface-and-ask).
- Licence: Open Justice Licence, re-use with attribution; no computational analysis of the judgments
  without the transactional licence. The driver reads index entries only.
- The URL form and the feed shape are those of the desk's two captures; run `--probe`
  before the first sweep.

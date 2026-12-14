# Source: The Accountability Project (publicaccountability.org)

**STATE: CATALOGUED, NOT HYDRATED (2026-09-10; collections page re-read 2026-12-09,
catalogue row NET-07).** No driver, no kickoff, no canonical write. This file is a registry entry recording what exists here. Nothing below has entered `data/*.csv`. Any live pull requires a
vetted hydration kickoff first.

## What it is

The Accountability Project is a cross-dataset name-and-address search index built by the
**Investigative Reporting Workshop (IRW)** at American University. It normalizes many
separate public-records collections into one searchable surface, so a single person or
business name can be run across campaign finance, nonprofit filings, lobbying, federal
spending, licenses and payrolls at once.

**Do not confuse it with LittleSis** (`littlesis.org`, run by the Public Accountability
Initiative), which we already carry at `docs/sources/LITTLESIS_README.md`. Similar names,
different organizations, different data models. TAP is a record-search index; LittleSis is
a curated power-mapping graph.

Structurally TAP is a **discovery / aggregator layer over primaries we mostly already
know**, not a primary itself. Per the research-triage rule, the aggregator is never the
`source_id`: cite the underlying FEC, IRS, LDA, USAspending, OPM or state filing, and use
TAP to find that the record exists.

## Access

Recorded as published by the site, not verified by a fetch beyond the two index pages read
on 2026-09-10.

- Browse by collection: `https://publicaccountability.org/datasets/home/`
- Per-jurisdiction index: `https://publicaccountability.org/datasets/<STATE>/` (for example
  `/datasets/LA/`, `/datasets/US/`). This is the pattern to reuse for other states.
- Dataset detail page: `https://publicaccountability.org/datasets/<id>/<slug>/`
- Search one dataset: `https://publicaccountability.org/dataset-search/#dataset=<id>`
- Name search across everything: `https://publicaccountability.org/search/`
- Change log: `https://publicaccountability.org/change-log/`
- Cleaning code is open source: `https://github.com/irworkshop/accountability_datacleaning`

**Auth:** the site now authenticates through **MuckRock**. Account creation is free. Full
file downloads appear to sit behind login; the browse and search surfaces read anonymously.

## Schema (what we take)

Nothing. No driver is wired and no fields are extracted. Recorded here as the shape a
future driver would meet: each TAP dataset is a flat record table carrying the publisher's
original columns plus IRW-added normalized name and address columns, and it is those
normalized columns the site searches.

## Coverage

Two index pages were read in full on 2026-09-10.

`/datasets/LA/` carries **6 Louisiana-specific datasets** plus the 42 national datasets
below. `/datasets/US/` carries **42 federal datasets**, listed twice on the page in two
sort orders; the two listings were verified to be the same 42 dataset IDs, so the federal
count is 42, not 84.

### Louisiana-specific (6)

| ID | Dataset | Range | Publisher | Records |
|----|---------|-------|-----------|---------|
| 406 | Louisiana campaign contributions | 1997-2021 | LA Ethics Administration Program | 3,381,935 |
| 326 | Louisiana campaign expenditures | 2000-2022 | LA Ethics Administration Program | 1,445,196 |
| 298 | Louisiana contracts | 2015-2020 | LA Division of Administration | 174,123 |
| 228 | Louisiana campaign lobbying expenditures | 2009-2019 | LA Ethics Administration Program | 170,718 |
| 230 | Louisiana lobbyists | 2009-2019 | LA Ethics Administration Program | 86,576 |
| 299 | Louisiana salaries | 2019-2019 | LA Division of Administration | 37,866 |

Provenance the site states for these: contributions from the LA Ethics Administration
Program site; expenditures from the Ethics expenditures search page, described as available
through end of 2022 even though the range field says 2021; contracts from the Louisiana
Checkbook transparency site, again described in the body as running through end of 2022
against a 2015-2020 range field; lobbying expenditures and the lobbyist registry via public
records request and a 2020-04-21 download; salaries via a Louisiana Public Records Act
request delivered as Excel workbooks, current public employees as of 2019.

### Federal / national (42, sorted by record count)

| ID | Dataset | Range | Publisher | Records |
|----|---------|-------|-----------|---------|
| 62 | Federal campaign contributions | 2007-2023 | Federal Election Commission | 683,175,374 |
| 63 | Federal campaign payments | 2007-2023 | Federal Election Commission | 404,302,944 |
| 377 | Federal Prime Grants | 2001-2022 | US Dept of the Treasury | 99,994,939 |
| 375 | Federal Prime Contracts | 2001-2022 | US Dept of the Treasury | 78,532,851 |
| 76 | Directors and employees, nonprofit | 2014-2025 | Internal Revenue Service | 38,392,134 |
| 77 | Grants from nonprofits | 2014-2025 | Internal Revenue Service | 15,043,199 |
| 430 | Federal employee status | 1982-2020 | US Office of Personnel Management | 9,908,281 |
| 359 | COVID-19 Economic Injury Disaster Loans | 2020-2020 | US Small Business Administration | 9,555,185 |
| 358 | Paycheck Protection Program Loans | 2020-2020 | US Small Business Administration | 5,156,850 |
| 376 | Federal Sub-Grants | 2001-2022 | US Dept of the Treasury | 4,912,375 |
| 16 | National Provider Identification File | 2018-2018 | CMS | 4,239,442 |
| 424 | Federal lobbyist work | 1999-2021 | Senate Office of Public Records | 3,694,137 |
| 59 | Contributions to 527 orgs | 2001-2020 | Internal Revenue Service | 3,413,618 |
| 1 | U.S. House disbursements | 2010-2017 | a nonprofit newsroom | 3,225,427 |
| 60 | Expenditures by 527 orgs | 2001-2020 | Internal Revenue Service | 2,699,312 |
| 92 | Nonprofit Master File (EO BMF) | 2025-2025 | Internal Revenue Service | 1,837,216 |
| 56 | Nonprofit directors, form 1023EZ | 2014-2025 | Internal Revenue Service | 1,685,157 |
| 374 | Federal Sub-Contracts | 2001-2022 | US Dept of the Treasury | 1,684,315 |
| 414 | Federal lobbying clients | 1999-2021 | Senate Office of Public Records | 1,596,890 |
| 91 | Revocations of Nonprofit Status | 2025-2025 | Internal Revenue Service | 1,069,991 |
| 2 | Lobbyist contributions (LD-203) | 2017-2017 | Senate Office of Public Records | 1,023,452 |
| 463 | FAA Pilots | 2023-2023 | Federal Aviation Administration | 957,444 |
| 96 | Nonprofit contractors | 2014-2025 | Internal Revenue Service | 879,135 |
| 145 | Dept Veterans Affairs salaries | 2015-2015 | US Dept of Veterans Affairs | 368,085 |
| 466 | FAA Aircraft | 2023-2023 | Federal Aviation Administration | 288,062 |
| 288 | CARES Act Provider Relief Fund | 2020-2020 | US Dept of Health & Human Services | 248,944 |
| 237 | Nursing Home Compare, Ownership | 1942-2020 | CMS | 165,964 |
| 61 | Directors of 527 orgs | 2001-2025 | Internal Revenue Service | 160,611 |
| 296 | 1033 Equipment Transfers | 1990-2018 | US Defense Logistics Agency | 154,780 |
| 437 | Consolidated Screening List | 2022-2022 | US Office of Foreign Assets Control | 32,540 |
| 345 | Closed Covid-19 OSHA Complaints | 2020-2020 | OSHA | 23,380 |
| 241 | Nursing Home Infection-Control Deficiencies | 2014-2020 | CMS | 20,449 |
| 238 | Nursing Home Beds, Locations | 2020-2020 | CMS | 15,450 |
| 422 | Federal lobbying affiliates | 1999-2021 | Senate Office of Public Records | 12,392 |
| 427 | Federal lobbying foreign entities | 1999-2021 | Senate Office of Public Records | 8,987 |
| 370 | United States Plum Book | 2016-2020 | US Government Publishing Office | 8,204 |
| 440 | SEC Broker-Dealers | 2007-2022 | US Securities and Exchange Commission | 8,043 |
| 378 | Employee Benefits Enforcement Cases | 2000-2021 | US Dept of Labor | 6,774 |
| 239 | Hospital beds and locations | 2020-2020 | CMS | 4,710 |
| 337 | Health center supplemental funding | 2020-2020 | HRSA | 1,387 |
| 426 | Federal lobbyist convictions | 1999-2021 | Senate Office of Public Records | 273 |
| 436 | Russian sanction exemptions, 2020 | 2018-2020 | US Dept of the Treasury | 189 |

### Collection totals across all jurisdictions

From `/datasets/home/`: Money in politics 1.4 billion; Voter Registration 114.3 million;
Property 40.2 million; Government Spending 227.3 million; Nonprofits 59.1 million; Public
employees 30.1 million; Licenses 14.5 million; Lobbying 8.8 million; Business Ownership 2.3
million; Compliance 803,856; Medical Facilities 212,597.

Note that Voter Registration, Property and Licenses are large collections with **no
representation in the Louisiana or US index pages read here**. They are presumably other
states. Confirm per state before assuming a state index is the whole picture.

### Re-read 2026-12-09 (the whole collections page)

`/datasets/home/` was read in full on 2026-12-09 through the Firecrawl connector (a live
fetch, HTTP 200; the page's text is 284,349 characters). It lists **359 datasets in 11
collections**. The full list, one row per dataset with its id, collection, name, range,
publisher and record count, is `docs/sources/accountability_project_datasets_2026-12-09.csv`.
Read that file before fetching the page again.

| Collection | Datasets | Records (as the page states) | On 2026-09-10 |
|---|---|---|---|
| Money in politics | 105 | 2.1 billion | 1.4 billion |
| Government Spending | 40 | 292.8 million | 227.3 million |
| Voter Registration | 41 | 176.1 million | 114.3 million |
| Property | 38 | 92.2 million | 40.2 million |
| Nonprofits | 7 | 78.7 million | 59.1 million |
| Public employees | 47 | 34.6 million | 30.1 million |
| Licenses | 18 | 26.2 million | 14.5 million |
| Lobbying | 48 | 11.3 million | 8.8 million |
| Business Ownership | 4 | 2.3 million | 2.3 million |
| Compliance | 5 | 803,856 | 803,856 |
| Medical Facilities | 6 | 212,597 | 212,597 |

What changed since September, from the range and count fields on the page:

- **The large federal sets were refreshed.** Federal campaign contributions (62) now reads
  2007-2026 with 1,126,717,777 records, against 2007-2023 and 683,175,374. Federal campaign
  payments (63) reads 2007-2026 with 676,340,392. Prime contracts (375) and prime grants (377)
  read 2001-2026. Nonprofit directors and employees (76) reads 2014-2026 with 51,090,987, and
  grants from nonprofits (77) 2014-2026 with 21,039,765. Federal lobbyist work (424) reads
  1999-2026.
- **The six Louisiana sets did not move.** Same ranges and same counts as on 2026-09-10.
- **Age is uneven.** 125 of the 359 ranges end in 2026 or later and 155 end in 2020 or
  earlier. The screening list (437) is still the 2022 copy, FAA aircraft (466) the 2023 copy
  and the 1033 transfers (296) end in 2018. A range field is the site's own label and has
  disagreed with the body text before (see the caveats), so check the entry before relying
  on a year.
- **Voter Registration holds 41 state voter files.** These carry private people's names and
  home addresses. Nothing here is a reason to pull one; any use is a scoping decision first.
- **The cleaning code's link moved.** Dataset entries now link
  `https://github.com/The-Accountability-Project-Data/accountability_datacleaning`, not the
  `irworkshop` path recorded above. Not opened; a repository is Tier D.

The triage of 2026-09-10 stands for the two fronts it read. The refresh matters for a state
question, where the state's own campaign-finance or lobbying copy may now run to 2026.

## Join keys

None wired. TAP's own search surface is **name and address**, which is fuzzy by
construction and never an identity key. Any TAP hit routes through the
lt-entity-resolution procedure; a TAP name match is never on its own a merge.

The deterministic keys live in the **underlying primaries**, and for most of the federal 42
we already hold or have scoped the primary:

| TAP dataset | Our existing route | Deterministic key |
|---|---|---|
| 62, 63 FEC contributions / payments | `docs/sources/FEC_README.md` | FEC committee and filing ids |
| 375, 377, 374, 376 prime and sub awards | `docs/sources/USASpending_README.md` | UEI, award id |
| 76, 77, 92, 96, 56, 91 IRS 990 and EO BMF | `docs/sources/IRS-TEOS_README.md` | EIN |
| 59, 60, 61 527 organizations | `docs/sources/IRS-TEOS_README.md` (adjacent) | EIN |
| 414, 422, 424, 426, 427, 2 lobbying | LDA API, not yet carried | Senate LDA registrant and client ids |
| 440 SEC broker-dealers | `docs/sources/SEC-EDGAR_README.md`, `SEC-ADV_README.md` | CIK, CRD |
| 430 federal employee status, 370 Plum Book | not carried | none, name based |
| 296 1033 transfers | not carried | agency name, NSN |

Where we already have the primary, **prefer the primary**. TAP's copies are frozen
snapshots, several of them years stale (see caveats).

## Quality caveats

- **Staleness, as read on 2026-09-10** (the re-read of 2026-12-09 above found the FEC,
  USAspending, IRS and lobbying sets refreshed to 2026; the rest of this bullet describes the
  September state). Despite a live-looking site, most federal copies are old:
  FEC through 2023-02-08, USAspending derived sets through end of 2022, OPM federal employee
  status through 2020, 1033 transfers through 2018-06-30, NPI as of 2018-12-24, Plum Book
  2020 edition. The IRS nonprofit sets are the freshest, refreshed to 2025.
- **Range fields contradict body text** on at least three Louisiana datasets (326, 298 say
  "through end of 2022" in prose against earlier range fields). Trust neither without
  checking the file; treat the discrepancy as an open question, not a fact.
- **Name-and-address matching only.** No entity resolution on their side. Common surnames
  and business names will collide, and the parent/subsidiary look-alike trap applies in
  full.
- **Deliberate duplication.** The site states awards "may appear more than once from
  separate datasets," for instance PPP loans surfacing in both 358 and the prime grants set.
  Do not treat two TAP hits as two events.
- **Redaction gap in 430.** DoD employees and others in sensitive fields had names redacted
  and were excluded, so absence from federal employee status is not evidence of non-service.
- **Aggregator, not primary.** The synthesis artifact is never the `source_id`. Cite the
  filing, not TAP.

## Legal / licensing

Public records republished by a nonprofit newsroom project. Terms of service at
`https://publicaccountability.org/terms-of-service/`; site footer reads "2017-2026 Public
Accountability". **Licence for bulk reuse was NOT established in this pass** and must be
cleared before any ingest. Underlying records are themselves US federal and Louisiana
public records, but that does not settle TAP's terms on its normalized derivative columns.

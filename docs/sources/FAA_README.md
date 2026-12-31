# Source: FAA aircraft registry: operator guide

> Code: `wt/sources/faa/`. Catalogue row: `ASSET-01` in `docs/sources/data_catalogue.csv`.
> Tests:
> `tests/test_faa.py` (offline, a frozen synthetic ZIP under `tests/fixtures/faa/`). Built
> 2026-09-30; replaces the 2023 copy indexed by The
> Accountability Project (`docs/sources/ACCOUNTABILITY-PROJECT_README.md`).

## What it is

The Federal Aviation Administration publishes its aircraft registration database daily as one
ZIP, the releasable subset of the registry: for every U.S.-registered aircraft, the N-number,
serial number, manufacturer and model code, the registrant's type and name, address, the
certificate and last-action dates, the status, the Mode S code, and up to five other names on
the registration. It is the primary record for "who is the registered owner of this aircraft"
(Tier A at its custodian). Its
limit is also its value to the graph: the registrant of record is often an LLC, a trustee bank
(a non-citizen trust) or a management company, so the record names the vehicle and the
resolution of the principal runs through the state registries and the trust, never through
this file alone. The driver marks those vehicles so that next step is visible.

## Access

Keyless download: `https://registry.faa.gov/database/ReleasableAircraft.zip`, the link on the
FAA's "Releasable Aircraft Database Download" page (labelled 60MB; 70,423,882 bytes on
2026-09-30), refreshed daily at 11:30 pm central time. The host answers the driver's scripted
download with HTTP 403 and serves a browser download, so the file comes from a browser
download and every mode runs over it with `--zip`. Members read: `MASTER.txt`
(the registrations) and `ACFTREF.txt` (the manufacturer and model reference). The FAA page lists
seven files in the archive (master, dealer, document index, aircraft reference, deregistered,
engine reference, reserved N-numbers); the build of 2026-09-29 held four and lacked
`ACFTREF.txt`, `ENGINE.txt` and `DEALER.txt`, and a ZIP without `ACFTREF.txt` is a STOP. Layout:
UTF-8 with a byte-order mark, a header row, values padded with spaces, a trailing comma on
every line, dates as `YYYYMMDD`, N-numbers without the `N`. Some registrants have their address
withheld at their request. Driver:

    python3 -m wt.sources.faa.run_faa --probe                          # egress + shape + known answer
    python3 -m wt.sources.faa.run_faa --pull                           # hold the ZIP under work/faa/<date>/ with its sha256
    python3 -m wt.sources.faa.run_faa --lookup N123AB N456CD           # records by N-number -> lookups.csv
    python3 -m wt.sources.faa.run_faa --owners names.csv               # owner screen (columns: label, name) -> owner_screen.csv
    python3 -m wt.sources.faa.run_faa --zip <held.zip> --lookup ...    # any mode over a held file, no download
    python3 -m wt.sources.faa.run_faa --resolve-demo                   # fixture ZIP -> PARTIAL stage

**The host refuses a scripted download (403, 2026-09-30).** Download in a browser, commit
nothing (the ZIP is too large for the repo), and run the lookups anywhere with `--zip`. Each pull writes a listing row
(`listing_<date>.csv`: name, URL, bytes, sha256; method M2) and `counts.json` (records by
registrant type and by vehicle hint); lookups and screens write one search-log row per query.

**Known-answer probe:** `--probe` downloads (or reads `--zip`), checks the shape (both members,
the required columns) and looks up `N11`, registered to the Federal Aviation Administration
itself in the live MASTER of 2026-09-30 (serial LJ-1964, Oklahoma City, Mode S A029D9;
`--probe-n` and `--probe-name` override). A miss is exit 2. The first choice, N1, has no
MASTER row: it is a reserved number, in `RESERVED.txt` under the FAA's National Flight Program
Oversight office, reserved 2024-09-30, so the probe uses N11.

## Schema (what we take)

| FAA field | Lands in |
|---|---|
| `N-NUMBER` | `n_number` (with the `N`); the FtM `Airplane.registrationNumber` key |
| `SERIAL NUMBER` | `serial_number` (`Airplane.serialNumber`) |
| `MFR MDL CODE` joined to `ACFTREF.txt` | `manufacturer`, `model` |
| `TYPE REGISTRANT` (1 individual, 2 partnership, 3 corporation, 4 co-owned, 5 government, 7 LLC, 8 non-citizen corporation, 9 non-citizen co-owned) | `registrant_type`, `registrant_type_code` |
| `NAME`, `OTHER NAMES(1..5)` | `name`, `other_names`; the owner-screen index |
| `STREET`, `CITY`, `STATE`, `ZIP CODE`, `COUNTRY` | address columns (withheld addresses arrive blank) |
| `LAST ACTION DATE`, `CERT ISSUE DATE`, `EXPIRATION DATE` | ISO dates |
| `STATUS CODE`, `MODE S CODE HEX`, `UNIQUE ID` | `status_code`, `mode_s_hex` (the ICAO24 hex the movement sources key on), `unique_id` |
| derived | `vehicle_hint`: `llc` (type 7 or an LLC name), `trustee` (TRUSTEE or TRUST in the name), `manager` (leasing, holdings, management words), else blank |

Nothing here writes a node or an edge. An aircraft or an owner enters canon through a kickoff
that cites the held ZIP's listing row and the registry's own inquiry page for the N-number.

## Coverage

All U.S. civil aircraft with a current registration; deregistered aircraft are in `DEREG.txt`
(not parsed). Military aircraft are absent, foreign-registered aircraft are absent (a foreign
registration lives in that state's register). Daily refresh; we hold dated
snapshots and diff them with `python3 -m wt.sources._base.listing diff <prior> <current>`.

## Join keys

| Peer | Our key | Their key | Class |
|---|---|---|---|
| canon aircraft nodes (FtM `Airplane`) | `registrationNumber` = `n_number`; `serialNumber` | `N-NUMBER`, `SERIAL NUMBER` | deterministic ID |
| Flightradar24, OpenSky, adsb archives, hexdb (`docs/sources/FLIGHTRADAR24_README.md`) | ICAO24 hex | `MODE S CODE HEX` | deterministic ID (the hex is assigned per registration; a re-registration changes it) |
| canon Organization and Person nodes (the registrant) | `name` + `alias` core tokens | `NAME`, `OTHER NAMES` | fuzzy: `exact`, `joined` (the same letters with other word breaks) and `tokens` (two or more) are leads that route through `wt.graph.near_miss` and the ER procedure, never auto-merge |
| state registries and OpenCorporates (CORP-04, CORP-05) | the registrant's name and state | the LLC's formation record | the resolution path for a `vehicle_hint` row; a trustee registration resolves through the trust agreement, which is not public |

A trustee registration (TVPX, Bank of Utah, Wilmington Trust and the like) names the trustee,
not the beneficial owner; the file cannot answer who flies the aircraft, and a story that needs
that reads the FAA's registration file for the N-number (by request) or the operator's own
filings.

## Quality caveats

- The N-number is reused after a deregistration, so a record is identified by N-number plus
  serial number, and a historical claim needs the snapshot of that date, not today's file.
- Addresses withheld at the registrant's request arrive blank; a blank is not "no address".
- The reference join fills `manufacturer` and `model` only when the code is in `ACFTREF.txt`;
  an unmatched code leaves both blank and keeps the code.
- Owner screens on a single token are held (a surname against a national register is the
  namesake trap); a `tokens` hit on a common core is a hypothesis to read at the record.
- A trust flag cannot be built from `TYPE REGISTRANT`. Types 2, 4 and 5 are partnership,
  co-owned and government in the FAA's own dictionary, and there is no trust type: a trustee
  registration shows only in the name, which is what `vehicle_hint` reads. hangarbay
  (`4822572`) flags 2, 4 and 5 as trusts and so marks government aircraft and misses trustee
  registrations; it also never reads `OTHER NAMES`, so its owner search misses co-owners.
  Neither is lifted.
- The ZIP is large; the client holds it in memory. On a small machine, download once and pass
  `--zip`.

## Legal / licensing

U.S. government work, public domain. The FAA publishes the file for download without a key or
terms beyond the withheld-address provision, which the file already honours.

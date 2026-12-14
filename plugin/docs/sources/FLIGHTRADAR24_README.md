# Source: Flightradar24 API (fr24api.flightradar24.com)

**STATE: PRIMARY for aircraft movement; READ-ONLY LOOKUPS; NO DRIVER.**
Flightradar24 is the first call for any question of where an aircraft flew, when, and by
what route. **OpenSky Network is the fallback** (section below). No driver in `wt/`, no
hydration kickoff, no canonical write: lookups run ad hoc and land in
`work/`. Wiring a client under `wt/sources/` is its own job. Items marked ⚠ are
unverified.

## What it is

Flightradar24's commercial API over its aggregated ADS-B and MLAT receiver network: flight
summaries (origin, destination, takeoff, landing, hex, callsign), full position tracks, live
and historic position snapshots, and static airport and airline records. It sees regions
OpenSky does not.

## Access

- Base: `https://fr24api.flightradar24.com/api`.
- Auth: `Authorization: Bearer <FLIGHTRADAR24_API_KEY>` plus `Accept-Version: v1` and
  `Accept: application/json`. Key in `.env`; never print it. It rides a header, not the
  URL, but scrub it from every saved body and every exception message anyway (the
  fec_client traceback-leak precedent).
- Metering: every call spends credits. Response headers `x-fr24-credits-remaining` and
  `x-fr24-credits-consumed` report the balance per call; `/usage?period=30d` breaks spend
  down by endpoint.
- Plan tier, historic retention limit and redistribution terms ⚠ not yet read. Until they
  are, FR24 output stays internal under `work/`, and a handoff cites the flight, not a
  dumped table.

## Call order

| Step | Endpoint | Cost seen 2026-09-25 | Use |
|---|---|---|---|
| 1 | `GET /flight-summary/full?registrations=<REG>&flight_datetime_from=<ISO>&flight_datetime_to=<ISO>` | 18 to 138 credits per call, about 2 to 6 per returned flight | Every flight for a tail in a window. **14-day maximum window**; slice longer spans. Also filters by `callsigns`, `flights`, `painted_as`, `operating_as` ⚠ (not exercised) |
| 2 | `GET /flight-tracks?flight_id=<fr24_id>` | 40 credits per flight | Position points: timestamp, lat, lon, alt (ft), gspeed (kt), squawk, per-point callsign, source (ADSB or MLAT) |
| 3 | `GET /static/airports/<ICAO>/light` | 1 credit | Names a code. 404 on some heliport codes |
| - | `GET /usage?period=30d` | 0 ⚠ | Spend by endpoint |

Not yet exercised ⚠: `historic/flight-positions/{light,full}` (a single-timestamp
snapshot, useful for "what was at this airport at time T"), `live/flight-positions/*`,
`*/count` variants. FR24's own documentation, read through Context7 on 2026-10-29, lists the
historic endpoint with a required Unix `timestamp`, the filters `registrations`, `bounds`
and `limit`, billing per record returned, and history back to 2016-05-11 depending on the
plan.

## Known-answer probe (run it first, every job)

Pull a movement already held for that airframe, or a busy commercial flight in the same
region and window, before trusting any zero.
Probe missed: the zero is void and the job stops.

## Reading the output

- Origin and destination for a helicopter or a remote strip are FR24's nearest-airport
  inference, not a filed plan. A track ends where receiver coverage ends, not where the
  aircraft landed; a null `dest_icao` with `flight_ended: true` means lost, not landed.
- The per-point `callsign` is what the transponder broadcast. A callsign that matches a registration can
  bind a hex to it when no register is at hand. The national aircraft register still outranks it for registration to airframe.
- `actual_distance` against `circle_distance` shows routing; say what the track did, not
  why (airspace avoidance is an inference unless a record states it).
- A zero is still a coverage hypothesis: rotorcraft often carry no ADS-B out, and FR24
  has gaps. Before recording absence, run the OpenSky fallback. Both networks zero =
  "not seen by either network", never "did not fly".
- A landing time settles in flight against landed, and it settles it first. `flight_ended`
  marks a record as closed out, and FR24 leaves it false for a while after the wheels are
  down: DL691 on 2026-08-28 read `flight_ended: false` beside a landing time (pyfr24's
  `flight_in_progress`, `4b96b8d` [Secondary]). A record with neither a landing time nor
  `flight_ended: true` was caught in the air, and its last fix is not an arrival.
- A multilaterated stretch (`source` MLAT) has its speed inferred from signal timing, not
  read off the transponder, and can swing by a couple of hundred knots the aircraft did not
  make. No peak speed is quoted off an MLAT segment.
- `gspeed` is ground speed, so the wind is in it. A turn at cruise can drop it by 100 knots
  or more with no braking. On reciprocal headings the mean of the fastest and slowest
  readings approximates the airspeed and half their difference the wind (Matt Stiles's
  flightradar24 skill, `1e06d2d` [Secondary], on a hold that read 517 to 372 knots).
  Write what the chart shows, never "the aircraft slowed sharply" from ground speed alone.
- Timestamps are UTC, so a late local departure sits on the next UTC date. An empty lookup
  is retried on the neighbouring date before it counts as empty.
- A registration lookup on `flight-summary` returns full flight records, so no second
  summary call is needed for the same flights.
- A trace from a community archive (the paragraph after the OpenSky section) is cited with
  its quality block from `python3 -m wt.sources.adsb.trace_quality <csv>`: tracked minutes,
  gaps, coverage and the share of stale and multilaterated positions. Its gaps are coverage,
  never landings.

## Tier

Secondary, an identified aggregator's record of what its receivers heard. It
establishes that an airframe moved, never who was aboard or who paid. A tail number
enters canon only through its own kickoff, and the passenger link needs its own record.

## Fallback: OpenSky Network

Use when FR24 returns nothing for a window it should cover, errors, or cannot answer the
shape of the question (raw messages via Trino, not applied for).

- OAuth2 client credentials (`OPENSKY_API_CLIENT_ID` / `OPENSKY_API_CLIENT_SECRET`) at
  `auth.opensky-network.org`, Keycloak realm `opensky-network`; REST
  `https://opensky-network.org/api/flights/aircraft?icao24=<hex>&begin=<unix>&end=<unix>`.
- 1-day windows; a span over two day-partitions returns HTTP 400. HTTP 404 is the no-data
  response. `/metadata/aircraft/icao24` is 410 Gone (no registration lookup). The docs'
  2018 example is past retention and 404s, so it is not a usable probe.
- Receiver coverage varies: a sparse region can show an airframe only at its foreign end.

After both: community archives (adsb.lol `globe_history` releases, airplanes.live
`globe_history` traces), then screen-reads of tracker websites, each as a lead. The
archives' readsb traces carry a per-point flag field: bit 1 a stale position, bit 2 the
start of a new leg by the aggregator's own takeoff and landing detector, bits 4 and 8 a
geometric vertical rate and altitude (flight-tracer, `d59114a`, after ADS-B Exchange's
documentation [Secondary]). A reader keeps those bits; legs come from bit 2, never from a
guessed time gap. `wt.sources.adsb.trace_quality.decode_flags` reads them.

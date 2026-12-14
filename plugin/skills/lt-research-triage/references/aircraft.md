<!-- Moved from skills/lt-research-triage/SKILL.md on 2026-11-17; text unchanged. -->

## Aircraft movement: Flightradar24 first, OpenSky fallback

Where an aircraft flew, when, and by what route goes to the **Flightradar24 API first**
(`FLIGHTRADAR24_API_KEY`, in `.env`; recipe, costs and caveats in
`docs/sources/FLIGHTRADAR24_README.md`). **OpenSky is the fallback**: run it when FR24 returns
nothing for a window it should cover, errors, or cannot answer the question's shape. Community
archives (adsb.lol, airplanes.live) and screen-reads of tracker websites come after both, as
leads. The reason is measured: FR24 returned a long-haul leg OpenSky
never recorded, and one airframe's flights in a window where OpenSky returned zero on the
same hex. OpenSky's receivers leave whole regions uncovered.
- Order: `flight-summary/full` by registration (14-day windows), then `flight-tracks` on the
  flights that matter, then `static/airports` to name the codes. Every call spends credits;
  read the `x-fr24-credits-remaining` header.
- Run a known-answer probe first (a movement already held for that airframe, or a busy flight in
  the same region and window). If the probe misses, the zero is void.
- An FR24 zero is still a coverage hypothesis (rotorcraft often carry no ADS-B out). Run the
  OpenSky fallback before recording an absence; a zero from both is "not seen by either
  network", never "did not fly".
- A helicopter's origin and destination are FR24's nearest-airport guess, and a track ends where
  coverage ends. The per-point callsign is what the transponder broadcast.
- Both networks are [Secondary]. A track never says who was aboard.
- Keyed legs run on the investigator's machine; scrub the key from every saved body and error message.

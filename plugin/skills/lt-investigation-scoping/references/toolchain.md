# The reachable toolchain: scripted sources and records with no wired source

The two registers `SKILL.md` names beside the in-session connectors.

- **Scripted / terminal sources (the deterministic mass; research-triage routes it to a script,
  terminal-jobs executes, often because sandbox egress to the host is blocked).** SEC EDGAR including
  the ADV corpus and efts full-text, GLEIF, FEC, FARA eFile filings, IRS TEOS and 990, state Secretary of
  State, and Wayback / archive.org. An atom that needs one of these at volume is a scripted job, not an
  in-session fetch.
- **Records in the world with no wired source yet.** When an atom's only home is a record we do not
  ingest, the spend is standing up the source, which routes through lt-hydration-kickoff (it
  pre-reads the catalogue row and the `docs/sources/` README), not a casual fetch. The catalogue's
  Build next queue is the order those sources are taken in; a plan that needs one further down the
  queue says so, and a record class with no row at all is a finding for the catalogue before it is
  an atom in a plan. Holding one instance of a record as a Document is not the same as having a
  driver to pull it at volume.

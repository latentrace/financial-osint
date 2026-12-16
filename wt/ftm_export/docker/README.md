# BB-5.8 FtM env

**The FtM stack splits across a major version** (FINDINGS F11): every PyPI
`nomenklatura` (<=2.2.3) pins `followthemoney<3.0.0`, so the matching layer cannot
run beside the ftm 4.9.2 model the signed schema map targets. Hence **two images**:

- **`ftm`** (PRIMARY, `Dockerfile`): followthemoney 4.9.2 + real PyICU. The model +
  validation env -- runs the export, LIVE GATE, model validation, parity.
- **`xref`** (`Dockerfile.xref`): nomenklatura 2.2.3 / followthemoney 2.9.7 + PyICU.
  The matching layer -- runs `nomenklatura` xref over the (version-stable) exported
  entities. The `nomenklatura` CLI is unusable (its `textual` TUI import is broken by
  a version skew, F13), so the xref runner uses the Python API.

A **host ICU-degraded venv** (section C) is the no-Docker fallback that was used
2026-06-15 before Docker was installed; the Docker primary run (2026-06-16) is now
authoritative and was confirmed byte-identical to it (F12).

## A. Docker -- primary (export + validation)

```
# from the repo root:
docker compose -f wt/ftm_export/docker/docker-compose.yml build ftm   # compiles PyICU vs libicu-dev; build-time smoke imports ftm + real PyICU
docker compose -f wt/ftm_export/docker/docker-compose.yml run --rm ftm
# stages to work/ftm_export/ ; canon (data/) is mounted READ-ONLY
```
Exact locks are committed (`requirements.lock.txt`, `requirements.xref.lock.txt`);
regenerate with `docker run --rm lt-ftm:bb5.8 pip freeze`.

## A2. Docker -- xref (matching layer)

```
docker compose -f wt/ftm_export/docker/docker-compose.yml build xref   # nomenklatura 2.2.3 + ftm 2.9.7 + PyICU (numpy<2 pinned, F13)
docker compose -f wt/ftm_export/docker/docker-compose.yml run --rm xref
# reads work/ftm_export/entities.ftm.json -> writes xref_candidates.csv + xref_report.txt
```
Note: Occupancy + Position are 4.x-only schemata absent in ftm 2.9.x, so those
entities are skipped on load (F14). Candidates are review leads, never merges --
route through lt-entity-resolution.

## C. Host ICU-degraded venv (fallback — no Docker)

`followthemoney`'s schema/property registry (what the LIVE GATE + validator check)
is pure-Python and never transliterates; only `normality.transliteration` hard-imports
PyICU. So the model loads on a plain host once a 6-line `icu` stub stands in for the
unbuildable PyICU. Name-normalization degrades (acceptable for this Latin-script
corpus, per an earlier toolchain evaluation); xref/matching stays Docker-only.

```
bash wt/ftm_export/docker/host_degraded_bootstrap.sh          # builds work/ftm_export/.venv_ndp
./work/ftm_export/.venv_ndp/Scripts/python.exe -m wt.ftm_export --anchor P90001 --out work/ftm_export
```

Pinned set used 2026-06-15 (in `requirements.host-degraded.txt`): followthemoney==4.9.2,
rigour==2.1.2, normality==3.1.0, pydantic==2.13.4 / pydantic_core==2.46.4, orjson==3.11.9.

## What the projector/validator do (env-independent)

- `python -m wt.ftm_export` — LIVE GATE (installed-model term check) -> project the
  P90001 subgraph (read-only over canon) -> model-validate every emitted
  `Schema:property` -> parity report -> stage to `work/ftm_export/`.
- The **projector is pure** (no `followthemoney` import) so the offline tests
  (`tests/test_ftm_export.py`, frozen fixture) run on plain `py -3.13`
  with no FtM env at all.

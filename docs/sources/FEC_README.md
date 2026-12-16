# FEC Provenance Backfill — Runbook

> **Layout note:** code lives in `wt/sources/<src>/`; canonical CSVs in `data/` (resolved via `wt.paths`, cwd-independent); run-time extracts/diffs/checkpoints write to `work/` — delete-after-dry-run rules now apply to `work/<file>`. Drivers run `python -m wt.sources.<src>.<driver>` from repo root. Unrewritten path mentions below predate the restructure.

Updated 2026-06-06.

Backfills FEC primary-source provenance onto **FEC-eligible `DONATED_TO` edges**: resolve the recipient committee, pin the specific
Schedule-A receipt by donor surname + the edge's stated amount, mint an
`fec_schedule_a` Document, and UNION its S-id into the edge's `source_ids`.

---

## Files

| File | Role |
|---|---|
| `fec_client.py` | OpenFEC client. Reads `FEC_API_KEY` from env (`_load_dotenv()` loads `.env`, which is gitignored). `committees(name)` → `/committees/?q=`; `schedule_a(cid, donor)` → `/schedules/schedule_a/`. Paces politely; never logs the key. |
| `fec_parse.py` | `parse_amount` ($1M/$7M/$250,000/"$10 million"), `clean_committee_name` (prefers parenthetical expansion), `normalize_contribution` (maps Schedule-A response keys → Contribution). **Adjust `normalize_contribution` if live field names differ.** |
| `fec_resolver.py` | Pure gates. `match_committee` (token-set equality, then subset fallback). `match_contribution` (donor surname AND amount → matched / ambiguous / review / no_match). Never invents a match. |
| `run_fec.py` | Driver: `--validate`, `--dry-run`, or live run. Writes the three audit CSVs. |
| `apply_fec.py` | **Gated** append-only apply. Matched → mint `fec_schedule_a` doc (ground_truth) + UNION S-id into `source_ids` + `[FEC]` note + `suggest_tier=ground_truth`. review/ambiguous/no_match → `[ENRICH_ATTEMPT]` note only. |
| `run_apply_fec.py` | Single-receipt apply driver (idempotent via the `[FEC ` note guard). |
| `committee_overrides.csv` | edge_id → verified committee_id + source_url. Skips the unreliable name gate. |
| `test_fec_core.py` (7) + `test_apply_fec.py` (3) | `python -m pytest -q` → **expect 10 passed**. |

---

> **Worklist sweep:** `wt/sources/fec/run_fec_sweep.py` runs a worklist against OpenFEC: `fec=committee` rows record EVERY candidate `committees` returns (id, name, designation, treasurer; never a pick), `fec=contributor` rows query Schedule A over the row's `First Last` variants x its record-backed states (or nationwide, through `SweepClient.schedule_a_nationwide`, which rebuilds the frozen keyset loop WITHOUT `contributor_state`) x cycles 2016-2026 under a page cap, and every receipt is classified by the row's `AnchorKey`: surname mismatch or a first name the row does not allow is `no_match` (the spouse/namesake guard), name + employer token is `match`, name + state is `review`, name alone is `review`, and a row with no record-backed anchor is capped at `review`; the anchors as run ride at the foot of `fec_results.csv`. Receipts are evidence rows for adjudication, never edges.

## Run order

```
pip install pandas requests pytest
# FEC_API_KEY in .env (gitignored) or exported in the SAME shell. NEVER hardcode/log it.
# nodes_v2.csv + edges_v2.csv present in this folder.

python -m pytest -q          # 10 passed
python -m wt.sources.fec.run_fec --validate # GATE: confirms key set + a known committee resolves + schedule_a returns
python -m wt.sources.fec.run_fec --dry-run  # offline wiring: 0 matched
python -m wt.sources.fec.run_fec            # live: pins receipts; surfaces ambiguous/review, never guesses
# apply is SEPARATE and gated — run_apply_fec.py, with backups + state.py after
```

Outputs (audit logs, NOT canonical): `fec_extract.csv`, `fec_edges_diff.csv`, `fec_ineligible.csv`.

---

## Committee resolution — names lie, receipts are the identity test

- **OpenFEC `q=` buries common names.** A common-word name can return over a thousand hits; the client pulls 20, so the real committee can sit hundreds of places down and never be a candidate. For common-word PACs, supply hand-verified IDs via `committee_overrides.csv`.
- **An override row is not valid until you confirm the named donor's receipt actually sits in that committee_id.** Verify-by-receipt-BEFORE-write. (The donor's receipt presence is the only reliable identity check.)
- **Cycle splits:** two committees can share a name across cycles. Attribute each donor to the committee where their receipt actually sits.
- **Identical names / false positives:** several committees can share one name, and a name match can hold **0** relevant receipts.

---

## Contribution pinning gotchas (`match_contribution`)

- Edges often state an **aggregate** amount that matches no single receipt → use the donor TOTAL (with include/exclude tokens to drop spouses).
- Donors filed under **entity names** fail surname match — attribute to the person, state the entity in-note.
- Same surname ≠ same person.

---

## Verification gate

**`python state.py` is THE gate — ad-hoc pandas reads are orientation only.** Run it fresh after every canonical mutation and paste the STRUCTURAL CHECKS block as evidence. Green = `dup=0` across nodes/core/leaf, `dangling sources/targets=0`, ground_truth floor OK. Two edge files matter: confirm an edge's presence/absence in **both** before any dedup.

---

## Join keys

Our key /
their key / match class, deterministic IDs first. Everything below deterministic
routes through **lt-entity-resolution** — nothing auto-merges on name.

| Peer / surface | Ours | Theirs | Match class |
|---|---|---|---|
| Committee identity | hand-verified `committee_overrides.csv` (edge_id → committee_id + source_url); enriched edges union the minted `fec_schedule_a` Document S-id into `source_ids` | FEC committee_id (C00…) | deterministic via overrides; otherwise token-set name equality behind the gate |
| Receipt pin | donor surname + the edge's stated amount | Schedule-A receipt | gated (`match_contribution` → matched/ambiguous/review/no_match); receipts are the identity test — a receipt is human-verified before any override row is written |
| IRS-TEOS | EIN-labeled donors | EIN | deterministic where the filing carries it |
| Candidate IDs | not used | — | — |

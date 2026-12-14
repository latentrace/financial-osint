---
name: lt-ftm-schema
description: "Use for any FollowTheMoney (FtM) schema / property / type question: mapping a canon field or verb to FtM, modeling a new node/edge/asset, wiring a term into the wt/ftm_export projector, a pass, identifier-type / matchable-key questions, or BEFORE declaring 'no schema for X' -- FtM, not canon's 5 storage labels, is the modeling vocabulary. Triggered by: 'what FtM schema', 'is there a property for', 'how do we model X', 'add to the projector', 'FtM align'. NOT for non-FtM canon CSV edits (that's graph-mutation)."
---

# Latent Trace FtM schema

Latent Trace canon **projects to FollowTheMoney** (`wt/ftm_export`). When a modeling question comes
up, the answer lives in the **FtM model**, not in canon's five local storage labels
(Organization, Security, Person, Position, Event). Those labels are the **storage layer**; FtM is
the **modeling vocabulary**. This skill is the discipline and the one-command check, so that no
session declares a "missing schema" for something FtM models natively.

## Check before saying "no schema for X", in this order `[compensation:premise-unverified]`

1. **The one-command lookup**, installed-model facts and projector wiring in one call:
   ```
   py -3.13 tools/ftm/schema_lookup.py <Schema>[:<prop>] [<CANON_VERB>]
   ```
   For example `Airplane:registrationNumber`, `Vessel:imoNumber`, or `Ownership OWNS`. It
   reports (a) whether the schema or property is in the installed model and the property's type
   (flagging `identifier` keys), and (b) whether the projector is already wired
   (`GATE_SCHEMATA`, `GATE_PROPS`, the verb buckets) or needs a `model_spec` extension, with a
   verdict line.
2. **The committed reference.** `docs/ftm_model_reference.md` is a dump of the installed model
   (its `followthemoney` version is named in the reference header): every schema, `extends`,
   edge endpoints, and properties with their types. It is the offline ground truth; grep it
   (`## Airplane`).
3. **The whole-map gate.** `wt/ftm_export/live_gate.py` `run_gate()` validates every term in
   `model_spec` against the installed model (a live import, in Docker or the
   `work/ftm_export/.venv_ndp` host-degraded environment). Use it when changing the map.
4. **The web explorer** (`followthemoney.tech/explorer/schemata` and `/types`) comes last, as a
   latest-version cross-check only: `Event:category` appeared in the web spec and was absent
   from the installed model. The installed model wins over the web.

**Answer from the installed model, not from training memory.** `[compensation:premise-unverified]`
Property names and types change between FtM versions, and memory is the documented failure this
skill exists to prevent.

## An identifier-type property is the matchable key

A property whose FtM **type is `identifier`** is a matchable key, and the keys do not weigh the
same: `docs/ER_Anchor_Taxonomy.md` (rendered from `wt/graph/anchor_taxonomy.py`) ranks them per
schema with what agreement and disagreement on each may prove. An LEI, an EIN, an INN or OGRN and
a national ID number are decisive; a ticker, an ISIN on a company and an aggregator id
corroborate; a bare `registrationNumber` is lead; `Airplane:icaoCode` names a type, never an
airframe. **Match on a decisive anchor, never the name** `[domain]`; a UEI namesake once matched
on name alone. `model_spec.GATE_IDENTIFIER_PROPS`
asserts that each such property is `type==identifier` in the installed model, not merely
present. When you resolve an asset or entity, put the authoritative key on its `identifier`
property and match on that.

## Modeling a new node, edge or asset: extend the projector, gated

FtM almost certainly models it already: it has `Airplane`, `Vehicle`, `Vessel`, `RealEstate`,
`Security`, `BankAccount` and `Asset`; `Ownership`, `Directorship`, `Employment`, `Payment`,
`Occupancy` and more; and `Identification`. Adding it to the export is a **gated `model_spec.py`
extension**, not a new schema:
1. Confirm the schema and properties exist in the installed model (steps 1 and 2 above).
2. Add them to `model_spec.py`: `GATE_SCHEMATA`, `GATE_PROPS`, `GATE_IDENTIFIER_PROPS` (for any
   identifier property), `EDGE_ENDPOINTS` and `GATE_EDGE_ENDPOINTS` (for an edge), the verb
   buckets (such as `OWNERSHIP_VERBS`), and `node_accepts` and `_PROP_SCHEMAS`.
3. Run `live_gate.py`; it must report the new terms present in the installed model.
4. **Emit only a `Schema:property` the installed model has.** `[domain]` Where it lacks one,
   record the drift and degrade (the `Event:category` to `Event:description` precedent) rather
   than emitting an invalid property.
5. Reuse existing verbs where possible. Canon `OWNS` and `HOLDS_ASSET` both already project to
   FtM `Ownership`, so ownership edges need no new vocabulary.

**Gate each `(schema, prop)` pair by the installed model, including when writing a plan.**
`[compensation:premise-unverified]` A plan once gated edge `status` and `role` emission on the
`extends` hierarchy recalled from memory. The installed model disagreed: Occupancy carries
`status` but not `role`, and Payment carries neither. Run `schema_lookup.py` when writing the plan, not only at the run, because a wrong
`schema:prop` baked into a plan ships as an invalid-property emit.

**Golden regeneration on Windows.** `[compensation:encoding-incomplete]` Regenerate
`tests/fixtures/ftm_demo/expected_entities.json` with `json.dumps(..., sort_keys=True)` and an
explicit LF (`write_text(..., newline="")`, with a trailing `"\n"`). The committed golden is
sort_keys and LF, and a naive regeneration churns the whole file (CRLF and key reorder) and
buries the real additive diff. (The test compares parsed structures, but a clean git diff is the
review surface.)

## After a followthemoney upgrade

Regenerate the reference, re-run the gate, and re-commit:
```
work/ftm_export/.venv_ndp/Scripts/python.exe tools/ftm/dump_model_reference.py   # -> docs/ftm_model_reference.md
```
The reference header carries the version it was generated against, because a stale reference is
a silent trap. `[domain]`

## Where it all lives

- `tools/ftm/schema_lookup.py`, the lookup and this skill's entry point.
- `docs/ftm_model_reference.md`, the committed installed-model dump (offline truth).
- `wt/ftm_export/model_spec.py`, the signed canon-to-FtM map as gated data, with the verb buckets.
- `wt/ftm_export/live_gate.py`, which validates the map against the installed model.
- `tools/ftm/dump_model_reference.py`, which regenerates the reference.
- `docs/FtM_Schema_Map_2026-06-15.md`, the signed design-intent map (prose).
- The arc (V1, V2, IDKEYS, IDCOLS, REVAL) is the precedent for any extension; the
  `CryptoWallet` extension (canon Security with
  `subtype_legacy = crypto_wallet`, `publicKey` the matchable key, a wallet token on any other
  schema riding `registrationNumber` plus an `Identification`; since 2026-10-04 a current owner
  folds into `CryptoWallet:holder`, because `Ownership:asset` cannot take a wallet) is the latest
  worked case, with its method in `docs/sources/ONCHAIN_README.md`. The same day an owned
  Organization became `Company`, and every emitted edge is checked against the installed
  model's endpoint ranges (`model_spec.ENDPOINT_RANGES`; map section 1 amendment).

## Why this skill exists

An enrichment job once staged aircraft as fitting "none of the 5 canon schemas, an open modeling
question." FtM has `Airplane` natively and `model_spec` already maps `HOLDS_ASSET` and `OWNS` to
`Ownership`. One `schema_lookup.py` call would have answered it. Check first.

## What this misses

- It answers against the model installed on the machine it runs on, so two hosts on different followthemoney versions get different answers.
- It cannot tell whether model_spec.py is wired into the live projector or only edited and never run through live_gate.py.
- It has no way to catch a golden fixture regenerated with the wrong line ending or key order, since it checks schema, not output.
- It never confirms the reference doc's stated version still matches the installed model when someone reads it.

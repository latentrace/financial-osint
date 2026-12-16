# Controlled vocabularies (the CBox layer)

One CSV per enumerated canon column. A row is a concept: one preferred label (the value
canon stores), a genus-differentia definition, optional alternative labels, and a
lifecycle status. Nothing is deleted; a deprecated concept keeps its row and names the
concept to USE instead. Column names follow SKOS so a partner conversion is mechanical
if a partner ever pulls on it; until then these stay CSV (Data-Standard Lock 5).

| column | meaning |
|---|---|
| `scheme` | the column this vocabulary governs |
| `pref_label` | the one stored value for the concept |
| `definition` | one sentence, genus then differentia, never circular |
| `scope_note` | boundary or trap note; where a definition ends and a neighbour begins |
| `alt_labels` | variants that resolve to this concept, pipe-separated; a checker treats a stored alt_label as "USE pref_label" |
| `status` | proposed, approved, active, deprecated, retired |
| `replaced_by` | on a deprecated row, the concept to USE |
| `fold_into` | a proposed synonym fold; a proposal only, the fold itself is a gated canon pass on the maintainer's go |
| `since`, `source` | when and on what authority the row was written |

`doc_type.csv` adds `is_primary` (mirrors the code map that decides the Primary or
Secondary chip; the drift test holds them equal), `proposed_primary` (recommendations
awaiting adjudication) and `record_family` (the methodology lead-in family).
`relationship_canonical.csv` adds `claim_type` (the dossier section; the vocabulary's
truth), `code_claim_type` (what the code routes today; empty is the adoption gap),
`ftm_edge`, `ftm_direction` (`as_stored` or `invert` against FtM's declared endpoints),
`polarity_note` and `layer` (core, leaf, structural).

`tie_kind.csv` governs the `role` of an edge on a documentary verb (the
verbs in its `applies_to` column, `REFERENCED_IN` today): what the record shows about the entity
it names. It adds `evidence_rule` (what the record must show to earn the kind), `rank` (a
classifier assigns the first kind in rank order whose rule the record meets; `mentioned_only`,
last, is the default when the record shows nothing more), `applies_to`, `ftm_schema` and
`ftm_property` (the kind rides FtM `role` after the verb, on Documentation or UnknownLink),
`related_verb` (a separate edge the record may also earn; the kind never creates it) and
`legend_class` (the stroke class of the deck option in `skills/lt-deck/options/`). A record
that shows the act itself earns the verb, not a kind: a signature is `SIGNED`.

Checks: `wt/vocab.py` (integrity conditions, row checks and `check_tie_kinds`), `wt/canary.py` and
`tools/canary_small.py` (the three verdict lines), `tests/test_canary_small.py`.
Governance: the maintainer is the authority; the session in the lane is the steward
for the duration of a job. A new value is a row here before it is a value in canon.

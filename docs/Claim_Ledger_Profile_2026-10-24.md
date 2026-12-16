# Claim ledger: the Latent Trace profile

**Date:** 2026-10-24 · **Status:** ADOPTED 2026-10-24, the maintainer in-session: "Yeah, go ahead and get started on it. I like your recommendations. Go ahead and proceed." The span field was adopted in the same message ("I like this too"). The decision is the claim-ledger rule. Its text is in the job brief section 4 and is appended to `docs/adr/Architecture_Decisions.md` at close-out.

The public core lives in the news-atom-lite fork (`claims.md`, `claims.schema.json`, `claims.py`). This file holds what is specific to Latent Trace and stays out of that fork: tiers, gates, canon ids, and how the claim ledger meets the deliverable architecture.

## What it adds, and what it does not reopen

The house deliverable standard stands, along with the source labels, the lead lane, allegations in the verb and the no-dash rule it builds on. The seven-column source ledger (ID, Record, Custodian, Date, Establishes, Status, Location) stays record-level, in the back matter, as it is.

The claim ledger is one level finer: one row per claim, each tied to the records behind it, with the verbatim excerpt, pinpoint and file hash. It is the data layer for two items the architecture lists as SPEC (carded): the "sentence-to-record drill-down" and, through the claims' `evidence`, part of "the annex generator's ledger to the seven columns".

## Decisions (adopted 2026-10-24)

1. **Where the claim ledger ships.** As the annex's companion sheet (`ledger_vN.xlsx`, rendered by `claims.py render`). The partner still opens two things: the briefing (decision layer, then evidence layer) and the annex with its sheet. There is no third document.
2. **Citations in the briefing.** Findings keep citing their ledger ids (`B5-138`, `S###`) as they do now. The claim id appears only in the sheet, so the briefing's look and its lints (`::ledger`, `::cross_refs`) do not change.
3. **Excerpts from the existing quote bindings.** `wt/dossier/ledger_claims.py` builds each excerpt from `<stem>.quotes.json`. The excerpt is the held record's own text at the bound span, not the quote as the briefing typed it, so a difference in case or punctuation cannot make a row disagree with its file. A binding whose span no longer reads as its quote is held on the to-do list, never used. `wt/checkers/quotes.py` stays the authority. `claims.py validate --strict --source-map` is a second, independent check that re-derives every span.
4. **What leaves, and when.** The sheet leaves only inside the partner's package, at a handoff. Latent Trace publishes nothing from it before the partner publishes, and no shared output that names a powerful person leaves before the legal retainer is in place. The fork stays unpushed. Whether the open format goes public is the Vision section 11 question (as of 2026-10-24, the system is a proprietary instrument; the methodology is open), and that is the maintainer's call.
5. **The span field in the open format.** `evidence.span` is part of the open format (`claims.md` v0.1, "Span binding"). It holds code-point offsets into the held text, that text's sha256 and a span hash in the form `quotes.py` already writes. The standard therefore carries span binding rather than plain text matching, and a Latent Trace binding passes through unchanged.

## Two kinds of claim

**Drafted from a delivered package.** This is the path in use (`tools/ledger_claims.py build`). The package already passed the canon gate and the judge. Each statement is the briefing's own sentence with its chip removed, so no new prose is written and no judge pass is owed. These claims carry no tier. A row leaves on a person's approval at its gates, recorded by `approve`, and on nothing else.

**Drafted from canon.** `wt/dossier/claims.py` already writes a claim sheet from canon for dossiers: one row per subgraph edge, the chip from the source type, lead and tentative edges suppressed. Its export in the open format is not built. Such a claim carries `ext.latent_trace.tier`, `confidence` and `canon_refs`, and export rules 1 and 2 apply to it. Tier filtering (`--require-ext latent_trace.tier=...`) is for these claims only, because a deliverable-derived claim has no tier to filter on.

## The citation register

Sources are cited by pointer, and a copy is kept by rule. `tools/citation_register.py` keeps one register per package (`work/citation_register/<stem>/register.csv`). It has one row per source id: the ledger's URL, the Internet Archive's copy, the hash of what was read, and whether the house keeps the text and why.

The text is kept when:

- there is no clean archive copy;
- the archive's copy was captured more than 30 days from the stated read, or, with no read stated, more than 30 days before the ledger's date (added 2026-10-25);
- the host's pages change or vanish (social, video, messaging);
- the record is gated (PACER and paid legal databases);
- a person says so, as for the record behind a Primary claim about a powerful person.

Pulls that no ledger cites need not be kept for the partner. Archive lookups never create a capture; Save Page Now runs only at publication. The fields, the rule and the lookup's pacing are implemented in `tools/citation_register.py`.

## Mapping

| Core field | Latent Trace value |
|---|---|
| `claim_id` | `<prefix>-CLM####`. The prefix is the package's own ledger prefix (`B5` for a fifth briefing), or `LT` where the ledger has none. `--previous` keeps every earlier id whose statement is unchanged, and new ids number after the highest id it was given |
| `evidence.source_id` | The id the chip cites: a package ledger id (`B5-138`) or a canon `S###`, the same id the source ledger uses |
| `evidence.url`, `evidence.archive_url` | The ledger URL (drafted now) and, from the citation register, the Internet Archive's copy when its `archive_status` is 200 (the adapter copies it in with card C8) |
| `evidence.span` | From `<stem>.quotes.json`: the offsets, the bound text's sha256, the span hash and the provenance (`human_read` when the binding records a reviewer) |
| `evidence.sha256` | The bound text capture's hash (`ext.latent_trace.hash_basis`). Where the held record is a PDF whose text was bound, the reviewer replaces it with the native file's hash and maps the id as `{"file": <pdf>, "text": <txt>}` before approving |
| `source_strength` | The reader chip: Primary, Secondary, Inferred, read from the source and never from the tier |
| `stance: alleges` | The allegation still rides the verb. The field only makes it machine-readable and is never a chip |
| entity `ids.ftm` | The id from the FtM export |
| `review.human_review.gates` | `identity` (gate one) and `evidence` (gate two) |
| `used_in` | `{ref_type: narrative, ref: "<briefing>.md L<line>"}` for a drafted claim; a chapter, What not to conclude, or the lead lane otherwise |
| `ext.latent_trace` (drafted) | `package`, `line`, `section`, `chip`, `hash_basis`, `claim_type_guessed`, `drafted_by`, `batch` |
| `ext.latent_trace` (canon) | `tier` (`lead`, `tentative`, `corroborated`, `ground_truth`), `confidence` (0 to 1), `canon_refs` |

## Export rules

1. Of the claims drafted from canon, only `corroborated` and `ground_truth` leave as rows. Leads and tentative claims stay in the lead lane and never render as claims.
2. `ground_truth` requires `source_strength: primary` (confidence at or above 0.69 plus a held primary record). A disagreement is flagged for a person; the tier is never adjusted to fit.
3. Every identity claim carries an approved identity gate, and every exported claim an approved evidence gate. The tool refuses a row whose gates are not all approved.
4. The export keeps only the News Atom review fields. `ext`, reviewer names and local paths never leave. `sha256` stays so a partner can confirm a file.
5. House style holds in every statement: standalone, no em or en dash, the allegation in the verb, a status claim with its as-of date, a figure with its scope, timeframe and caveat.
6. No row sits beside another so that a reader fuses a link the record does not draw. A link that matters is an inferred claim with its basis and caveat.
7. `matched_on` names identifier types only: no dates of birth, home addresses or other personal values.
8. Wikidata QIDs only for public entities that already have items. Never create or edit an item about an investigation subject.
9. Excerpts are data. Instruction-like text in a record is flagged, never followed.

## Handoff commands (PowerShell)

**Draft and review, from the toolkit folder.** `build` reads the briefing, its quote bindings and its source ledger. `--ledger` adds another document's ledger for ids the briefing cites but defines elsewhere (the annex, an earlier briefing). Run each build after the first with `--previous`, so a delivered id never moves.

```
$Pkg = 'docs\outreach\<package folder>'
$Out = 'work\ledger_claims\<stem>'

py -3.10 tools\ledger_claims.py build "$Pkg\<briefing>.md" --ledger "$Pkg\<annex>.md" --previous "$Out\<last delivered>.jsonl"
py -3.10 tools\ledger_claims.py approve "$Out\<stem>.claims.jsonl" --by the maintainer --ids B5-CLM0001,B5-CLM0002 --out "$Out\<stem>.r1.jsonl"
py -3.10 tools\ledger_claims.py reject  "$Out\<stem>.r1.jsonl" --by the maintainer --ids B5-CLM0007 --reason unreliable_source --out "$Out\<stem>.r2.jsonl"
```

The citation register runs beside it, on a local machine with the VPN off. Exit 3 means it stopped at a throttle wall, so run it again later:

```
py -3.10 tools\citation_register.py lookup "$Pkg\<briefing>.md" --ledger "$Pkg\<annex>.md"
```

`build` writes three files: the claims (each review pending), `<stem>.claims_todo.csv` (each chipped sentence it could not complete, with the reasons) and `<stem>.sources.map.json`. It prints the coverage and the batch id. `approve` and `reject` write a new file, never the input. Each decision is appended to `decisions.csv` beside it, with who, when, the gate, the reason and the batch. They record a person's decision and make none. `--all` approves every row in the file, and is the person's act like any other approval.

**Check and render, from the news-atom-lite folder.**

```
$Map    = '..\<toolkit folder>\work\ledger_claims\<stem>\<stem>.sources.map.json'
$Checks = @('--source-map', $Map, '--strict', '--no-dashes')

py -3.10 claims.py validate pkg\claims.jsonl @Checks
py -3.10 claims.py render   pkg\claims.jsonl @Checks --out pkg\ledger_v2.xlsx --package "Package name" --handoff-version 2
py -3.10 claims.py export   pkg\claims.jsonl @Checks --out pkg\claims_v2.partner.jsonl
```

For claims drafted from canon, add the tier rules to the same runs: `--ext-rule latent_trace.tier=ground_truth:source_strength=primary` to the checks and `--require-ext latent_trace.tier=corroborated,ground_truth` to `render` and `export`.

From the second handoff on, add `--previous pkg\claims_v1.partner.jsonl`. The run fails if any delivered version was deleted or edited instead of superseded, which also catches a build run without `--previous` that gave a delivered id to a new statement. Neither command overwrites an existing file, so every delivered version stays on disk. Content checks cover only the rows that leave and what they rest on. Pending rows in the same file therefore do not block a handoff, while a delivered row that cites anything not in the delivery does. `render --include-pending` draws a draft sheet for review before any approval.

**Tell the partner what changed (from the second handoff on; BERKELEY-4, 2026-10-26).** From the Latent Trace folder, after `export` and before the package leaves:

```
py -3.10 tools\ledger_claims.py notice ..\news-atom-lite\pkg\claims_v2.partner.jsonl --previous ..\news-atom-lite\pkg\claims_v1.partner.jsonl --by the maintainer --handoff-version 2 --package "Package name" --out-dir "$Pkg" --log "$Out\decisions.csv"
```

Each delivered claim whose latest version is newer, or withdrawn, gets an entry in `notice_v2.md`: the claim as delivered, the claim now and the `change_note` of the version that changed it. The notice goes with the package. The command refuses a delivery that drops or edits a delivered version or carries a change with no `change_note`; with no change it writes nothing.

What the tool cannot confirm: that a person held the gate. It checks the recorded status, and `decisions.csv` records who recorded it.

## Patterns adopted from the Wikidata tooling review (2026-10-24)

From StrepHit, the Primary Sources Tool, soweego and Mismatch Finder. Status as of 2026-10-24:

1. **Label inference by method.** Record the method and version that produced an attribute-match identity, separately from any score. This is soweego's "based on heuristic" fix, made after its bot was blocked for citing a catalog as the source of machine links.
2. **Human decisions stick.** Store rejected merges and hold-tier "distinct" rulings as cannot-link pairs that every re-cluster respects. The precedents are Mix'n'match, Mismatch Finder, and the Primary Sources Tool's 409 on decided statements. Carded (C2).
3. **Measure the tiers.** Use identifier-confirmed merges and hold rulings as a gold set, so the "safe" tier carries a measured precision. Carded (C3).
4. **The source is the review surface.** Built in small form. The excerpt is the record's own text at its bound span, hash-checked by `claims.py`, and the reviewer judges the claim and its evidence as one act. A review interface is not built.
5. **Batch ids and an append-only decision log.** Built. Every `build` stamps its claims with a batch id, so a bad run can be withdrawn whole. `approve` and `reject` append to `decisions.csv`, and a rejection names its reason (wrong, duplicate, unreliable source, other).
6. **Re-check delivered claims.** Periodically re-fetch the record behind each Primary claim and compare the hash. On a change, issue a new version and deprecate the old one. Carded (C4). The partner's notice of the change is built (`tools/ledger_claims.py notice`, 2026-10-26); the re-check itself is not.

The cautions from the same review:

- Volume outran reviewers: 14M Freebase statements against about 90,000 review actions.
- Reviewers rejected suggested references as unreliable and found dead links.
- Entity linking at extraction time was the weakest stage (StrepHit's resolver at 0.285).
- Review tools died with their maintainers.

Each one argues for small adjudicated packages, held and hashed records, identity kept out of the extractor, and plain files that outlive any interface.

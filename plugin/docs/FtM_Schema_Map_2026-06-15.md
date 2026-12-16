# canon → followthemoney schema map — SIGNED (BB-5 / BB-5.8)

**Status:** SIGNED 2026-06-15 (the maintainer); **amended 2026-06-16 (the maintainer)** — decisions #6 (DONATED_TO→`Payment`) + #7 (Deal→`Event`). Promoted from
`work/bb5_ftm_readiness/SCHEMA_MAP_DRAFT.md`. This is the spec for the **BB-5.8
FtM export** (the dossier's coupled validation target) and the canon→FtM node/edge
typing reference. The BB-5 dossier *projector* (Phase 1) does not consume this map;
the FtM export (Phase 2, Docker-gated) does.
**Authority:** every FtM term is quoted exactly (`Schema:property`) from the official
model at **followthemoney.tech/explorer/schemata** (pulled 2026-06-15). Do not
paraphrase the identifiers. **Before the live export (BB-5.8), re-validate every
`Schema:property` below against the installed `followthemoney` model — that is the
source of truth once the env is up; this doc is the design intent.**

**FtM model facts that drive everything below:**
- Node schemata inherit `LegalEntity` → `Thing`. Edge schemata inherit `Interval`
  (gives `startDate`/`endDate`/`date` + `Interval:proof` → a source Document entity).
  An FtM "edge" is itself an entity that contracts to an edge in a graph.
- Matchable schemata (`LegalEntity`/`Company`/`Person`/`Organization`/`Security`/
  `Position`) are what yente/nomenklatura xref keys on — so the identity-fill gap
  (readiness-audit Gap 1: ~70% of the first subject's org neighbors are name-only) is what
  caps cross-referenceability. Name-only entities export display-only, never
  ID-matched (fidelity check #8 — the parent/sub trap on the way out).

---

## 1. Node schema: Latent Trace `schema` → FtM schema  **[SIGNED: decision #2]**

**Rule (signed):** `CIK present ⇒ Company` · `classification = government ⇒ PublicBody`
· `else ⇒ Organization`. EIN on a non-CIK org rides the **generic**
`LegalEntity:taxNumber`, NOT `Company:irsCode` — so nonprofits/funds stay
`Organization` and are not mislabeled companies.

**Amendment 2026-10-04 (the maintainer's go on the recommendation in the
the stanza of an earlier job).** The installed model (followthemoney 4.9.2) gives
`Ownership:asset` the range `Asset`, and a plain `Organization` is not an `Asset`. Its own
descriptions settle which schema an owned entity takes: Organization is "any type of
incorporated entity that cannot be owned by another (see `Company`)", and Company "can also
be used to model more specific constructs like trusts and funds. Companies are assets, so
they can be owned by other legal entities." A read-only range pass over one subject's export found
664 of 746 `Ownership` entities with an `Organization` asset, across 282 organizations
(267 `pe_fund`, 5 `trust`, 3 `holding_co`, 3 `corporate_other`, 1 `tech_company`, 3 blank).
So decision #2 gains one rule:

- An Organization that is the asset of an ownership-routed edge in the export (a §3
  `Ownership` verb, or the leaf `UNDERLYING_ASSET_OF` inversion) whose owner is a
  LegalEntity projects as **`Company`**. Only the schema label changes: identity props stay as
  the Organization rule gated them (EIN on `taxNumber`, never `irsCode`), and Company carries
  every one of them. The projector records `OWNED_ORG_AS_COMPANY` per organization.
- An Organization whose `classification` is `nonprofit`, `nonprofit_501c`,
  `political_committee`, `political_party`, `political_org`, `labor_union` or `advocacy_ngo`
  stays `Organization` (the model names charities and foundations as unownable), and an
  ownership edge into it becomes an `UnknownLink` under the range guard below.
- The typing is per export: an Organization owned in one export and not in another may be a
  Company in the first and an Organization in the second. The two merge cleanly, since
  Company is an Organization.

**Range guard (same amendment).** Every edge the projector emits is checked against the
installed model's range for each endpoint property (`model_spec.ENDPOINT_RANGES`, re-checked
by the live gate's `range:` terms). An edge with an endpoint outside its range projects as an
`UnknownLink` in canon direction, keeping the verb and the edge's own role in `role` and its
dates, flagged `RANGE_TO_UNKNOWNLINK:<Schema>:<prop>`. The live case on 2026-10-04 was E90011,
P90002 `HOLDS_POSITION` P90001 with the post "reports_to": a Position's organization must be an
Organization, and P90001 is a Person. The export's model validation now also reports every
reference outside its range (`RANGE CHECK`, report-only; it never changes the exit code). After
the amendment that export reads 0 of 7,665 references out of range.

**Amendment 2026-11-29 (decided yes under North Star Lock 6,
exact-match fidelity, by the orchestrating session on the maintainer's instruction of 2026-11-29: "A lot
of this you can just go ahead and do using your best judgment").** A canon case is a court
case, and the installed model has `CourtCase` (reference line 834) with `CourtCaseParty`
(party → case, line 885). Projecting it as a generic `Event` left the four court-party verbs
on `UnknownLink`. Decision #2 gains one rule:

- A canon `Event` node is a **case node** when its `subtype_legacy` is `litigation`, or when a
  court-party verb (DEFENDANT, PLAINTIFF, PARTY_TO, ARGUED_IN) runs into it from a non-Event
  source. A case node projects as **`CourtCase`**. Only the schema label changes: an `Event`
  and a `CourtCase` take the same Thing props from the node. The projector records
  `EVENT_AS_COURTCASE` per node. Canon types many cases `event_or_action`
  (one federal lawsuit among them), so the subtype alone would miss them; on 2026-11-29 the rule
  marks 81 canon Event nodes (23 `litigation`, 76 court-party targets, 18 both).
- A court-party edge into a `CourtCase` projects as `CourtCaseParty`, `party` = canon source,
  `case` = canon target, the verb in `role` ahead of the edge's own role. An edge stored case →
  party, party → party or into a deal keeps `UnknownLink` under the range guard
  (`CourtCaseParty:case` takes `CourtCase` only; `party` takes any Thing, as the installed
  model declares).
- Every other canon `Event` stays `Event`.

| canon schema | FtM schema | rule / split |
|---|---|---|
| Organization **with a CIK** | **`Company`** | use the subtype so `Company:cikCode` / `Company:irsCode` / `Company:capital` are available |
| Organization, `classification=government` (DoW/Treasury/IRS class) | **`PublicBody`** | gov bodies only |
| Organization, all other (funds, LPs/LLCs, nonprofits, no CIK) | **`Organization`** | EIN → `LegalEntity:taxNumber` (generic), not `Company:irsCode` |
| Organization that is the **asset of an ownership edge** in the export, unless its `classification` is nonprofit, political or union | **`Company`** | **amended 2026-10-04**: see the amendment below; identity props unchanged, EIN still `taxNumber` |
| Person | **`Person`** | |
| Position (the 345 post nodes) | **`Position`** | "a post one or more people MAY occupy" — feeds the Occupancy path (§3) |
| Event | **`Event`** | |
| Security — **tradeable** instrument | **`Security`** | "a tradeable financial asset" — §1a classifier |
| Security — **bank/brokerage/cash/IRA account** | **`BankAccount`** | accounts are NOT FtM Security — §1a classifier |
| Security — real property | **`RealEstate`** | §1a classifier |
| Security — other / ambiguous | **`Asset`** | generic fallback, flagged — §1a classifier |
| Security — **crypto wallet or exchange account**, `subtype_legacy = crypto_wallet` | **`CryptoWallet`** | amended 2026-10-03: the explicit subtype only, never a name regex, the Airplane rule; `publicKey` is the matchable key, `blockchain` the namespace, `managingExchange` the custodian label; who holds the wallet is `CryptoWallet:holder` (amended 2026-10-04, §1a) |

### 1a. Security tri-split classifier  **[SIGNED: decision #3 — keyword classifier, Asset fallback]**

Deterministic, off the account-type field first, then name tokens; ambiguous →
`Asset` (generic) + a `review` flag. ~34–73 nodes on the first subject.

**Amendment 2026-10-03 (the maintainer's in-session go to apply the recon's cards).** A held
crypto wallet or exchange account is an account, so it stays in canon's Security bucket
(PROJECT_INSTRUCTIONS: accounts are Security) and projects to FtM `CryptoWallet`, gated on
`subtype_legacy = crypto_wallet` alone and tested ahead of the account regex so "Exchange
Account" lands on `CryptoWallet`, not `BankAccount`. A wallet-address token (`ETH:`, `ARBITRUM:`,
`SOL:`, `BTC:`, `TRON:`; every EVM chain canonicalizes to `EVM`) rides `publicKey` on a
`CryptoWallet` and `registrationNumber` plus an `Identification` naming the chain on any other
schema. The seven wallet-shaped nodes filed as Organization or Security are re-schema'd through
`tools/ftm/migrate_crypto_wallets.py` under the kickoff document; method
and tiers in `docs/sources/ONCHAIN_README.md`.

**Amendment 2026-10-04 (a wallet's holder; the maintainer's in-session "use your best judgement and
proceed").** The installed model (followthemoney 4.9.2) gives `Ownership:asset` the range
`Asset`, and `CryptoWallet` (extends Thing, Value) is not an `Asset`; `CryptoWallet:holder`
takes a `LegalEntity`. Read from the committed dump on 2026-10-04 and confirmed by the live
model's gate the same evening (`Asset False LegalEntity`). So an
ownership-routed edge (§3 `Ownership` verbs, and the leaf `UNDERLYING_ASSET_OF` inversion) that
touches a `CryptoWallet` routes in one of two ways:

| case | FtM |
|---|---|
| a current ownership edge from a Person, Organization, Company or PublicBody into a wallet | folds into the wallet's **`holder`**; the audit row reads `CryptoWallet:holder`, polarity `FOLDED`, flag `FOLDED_INTO_WALLET_HOLDER` (the `Event:involved` precedent) |
| a former verb (`FORMER_BENEFICIAL_OWNER`), an edge with an `endDate`, a wallet on the owner end, or a non-LegalEntity owner | **`UnknownLink`** (`subject` → `object` in canon direction, `role` = the verb, dates kept), flag `WALLET_OWNERSHIP_TO_UNKNOWNLINK` |

`holder` carries no dates or provenance, so only a current tie folds; the fold's tier and
source documents stay on the audit row. No `Ownership` entity ever carries a wallet on either
end. On live canon this moves three edges into `holder` (E90021 P90002 → O90051, E90022 P90005 → O90052,
E90023 P90006 → O90053), each of which projected before as an out-of-range `Ownership`.

**Amendment 2026-11-29 (under North
Star Lock 6, exact-match fidelity, decided by the orchestrating session on the maintainer's instruction of
2026-11-29: "A lot of this you can just go ahead and do using your best judgment").** A licence
is a held instrument, so it stays in canon's Security bucket and projects to FtM `License`
(reference line 1853; extends `Contract`, which extends `Asset`), gated on `subtype_legacy =
license` alone, the CryptoWallet rule. The value is exact: Organizations typed
`licensing` are companies and never match. The node's `status` (active, expired, revoked,
suspended) reaches `License:status` and its `classification` (general or specific) reaches
`License:classification`. The three subtype gates now read one map, `model_spec.SUBTYPE_SCHEMAS`,
which `wt/questions` also reads. The issuer and holder routes are in §3's amendment of the same day.

| test (first match wins) | FtM schema |
|---|---|
| `subtype_legacy = license` (amended 2026-11-29) | **`License`** |
| `subtype_legacy = aircraft` (2026-06-20) | **`Airplane`** |
| `subtype_legacy = crypto_wallet` (amended 2026-10-03) | **`CryptoWallet`** |
| account-type field set, or name matches `Bank`, `Brokerage`, `Cash`, `IRA`, `401(k)`, `Checking`, `Savings`, `Money Market`, `… Account` | **`BankAccount`** |
| ticker / CUSIP present, or name matches `Common Stock`, ` COM`, `Shares`, `Bond`, `Note`, `Pfd`, `Fund` units, `Class [A-Z]` | **`Security`** |
| name matches `LLC`-held `Real`, `Property`, `Land`, `Residence`, `Acres`, street/parcel tokens | **`RealEstate`** |
| else | **`Asset`** + `review=1` |

**Finding (unchanged):** our single `Security` schema is a superset of four FtM
schemata; faithful export must classify each node and carry the `review` flag for
the Asset fallbacks.

### 1b. Deal nodes (`deals_v2`, 122) → FtM `Event`  **[SIGNED: decision #7, amended 2026-06-16]**

FtM has no native "Deal", and Latent Trace deals are **multi-party hubs** (linked by 205
`PARTICIPATED_IN` + `SIGNED`/`FACILITATED` edges), so a deal does **not** fold into a single
binary FtM transaction edge. v1 maps each Deal to FtM **`Event`** (a dated, multi-party
occurrence) — preserving the hub, vanilla-yente compatible; typed-transaction semantics deferred to v2.

| deals_v2 field | FtM target (exact) | notes |
|---|---|---|
| the Deal node | **`Event`** | one `Event` per Deal (incl. the 1 `type=settlement_fund`, flagged) |
| `label` | `Thing:name` | |
| `effective_date` | `Event:date` / `Event:startDate` | |
| `deal_type` (investment / government_action / contract / ma_acquisition / political_finance / legal_disposition / …) | `Event:description` note | **AMENDED 2026-06-18 (exact-match fidelity, North Star Lock 6):** ftm 4.9.2 `Event` has no `category` property, so `deal_type` rides in `Event:description` with no invented property. The implemented projector already degrades this way (DEAL_TYPE_DEGRADED). The typed semantic stays a Latent Trace sidecar; the v2 classifier below (the real fix) routes deal_type to typed FtM schemata (ContractAward / Ownership / Payment / CourtCase). |
| `value_usd_low`/`high` | **no `Event` money property** → `Event:description` / note | the one real loss; revisit if xref needs typed value |
| `legal_authority`, `cfius_status`, `status` | `Event:description` / note | |
| incoming `PARTICIPATED_IN` / `SIGNED` / `FACILITATED` | **`Event:involved`** | hub edges become Event membership; `SIGNED`/`FACILITATED` keep their verb in the claim sheet |
| `source_ids` | `Thing:proof` → Document | per §4 |

**Loss (v1, accepted):** who paid whom how much under what authority flattens into an `Event` +
description. A **v2 `deal_type` classifier** (contract/government_action→`ContractAward`,
investment/M&A/debt/divestiture→`Ownership`+value, political_finance→`Payment`,
legal_disposition→`CourtCase`, real_estate→`RealEstate`) recovers it for the binary-party cases;
multi-party deals stay `Event`. Out of v1 scope.

---

## 2. Identity fields: `nodes_v2` → exact FtM identifier properties

| nodes_v2 field | FtM property (exact) | notes |
|---|---|---|
| `leiCode` | `LegalEntity:leiCode` | LEI |
| `registrationNumber` (SoS reg #) | `LegalEntity:registrationNumber` | |
| CIK (where stored) | `Company:cikCode` | requires FtM `Company` (so: CIK ⇒ Company, §1) |
| `taxNumber` = EIN | `Company:irsCode` **only if `Company`**; else `LegalEntity:taxNumber` | per the §1 rule — nonprofits get the generic property |
| UEI (USASpending/SAM) | `LegalEntity:uniqueEntityId` | dedicated property; pairs with BB-4 grain |
| `jurisdiction` | `LegalEntity:jurisdiction` | country type |
| `incorporationDate` | `LegalEntity:incorporationDate` | node temporal-start |
| name / aliases | `Thing:name`, `Thing:alias`, `LegalEntity:abbreviation`, `Thing:previousName` | |
| **PFID `805-`** (ADV private-fund ID) | **`LegalEntity:registrationNumber`** (~~stored as `PFID:805-…`~~) | **[SIGNED: decision #5]** — v1 uses registrationNumber, no custom prop; carry a `[PFID]` note so it round-trips. Vanilla-yente compatible. **[SUPERSEDED 2026-06-20 — see the decision-#5 revision in §5: store the BARE value (no `PFID:` prefix) on `registrationNumber` + a native `Identification` entity. The prefix broke matching.]** |
| `VAT:` token | **`LegalEntity:vatCode`** | **[AMENDED 2026-06-20]** native 1:1 `identifier`; was collapsed onto `registrationNumber` (O90061). Verified type=identifier, matchable vs installed model 4.9.2. |
| `CAGE:` token | **`cageCode`** (Company/Organization/PublicBody) | **[AMENDED 2026-06-20]** native 1:1; was on `registrationNumber` (O90062). `cageCode` is org-only (not base LegalEntity/Person). |
| `WIKIDATA:` token | **`wikidataId`** (Thing → all schemata) | **[AMENDED 2026-06-20]** native 1:1; was on `registrationNumber` (P90001). |
| `ISIN:` / `DUNS:` / `LEI:` / `GIIN:` token | `Security:isin` (issuer Company → `Company:isinCode`) / `dunsCode` / `LegalEntity:leiCode` / `giiNumber` | **[AMENDED 2026-06-20]** native 1:1; **defensive** (0 in canon today) — recognition closes a latent leak so a future token lands 1:1, not on the multiplex. GIIN (FATCA) is domain-relevant for the offshore Cayman/Lux fund vehicles. |
| CRD / SEC# / FEC / FARA / jurisdictional SoS reg (FL-DOC/CRO/KVK/RCS/MANAGED_OFFICE/NYSDFS) | **`LegalEntity:registrationNumber`** (BARE value) **+ a native `Identification` entity** (`number`=bare, `type`=scheme, `authority`=issuer, `holder`=the entity) | **[SUPERSEDES the prefix approach — an earlier job decision #5, REVISED 2026-06-20]** FtM has no dedicated `pfidCode`/`crdCode`/`fecId`. The BARE value rides `registrationNumber` (matchable — a counterparty's clean value matches), and the scheme is preserved on a native `Identification` (FtM's own qualified-identifier schema). NO `KEY:` prefix (a prefix breaks matching + forces consumers to parse). See the §5 decision-#5 note. |
| qualified CIK (`CIK_GP`/`CIK_GROUP`/`CIK_TechMgmt`) | **NOT emitted as this entity's identifier** | **[2026-06-20]** a *related* entity's CIK, never this node's — emitting the bare value would FALSE-MATCH this node to the parent. Flagged (`QUALIFIED_CIK_NOT_OWN`), recorded as a faithful loss. The parent/subsidiary trap on the way out. |

**Finding:** every Latent Trace external ID now lands on a matchable FtM `identifier` property —
native where one exists, else the bare value on `registrationNumber` + a native `Identification`.

**[AMENDED 2026-06-20]** Categorical 1:1 audit (full canon, 6465 nodes;
validated against installed `followthemoney==4.9.2`). Every authoritative-key **category** maps to
exactly one matchable FtM `identifier` property: native categories (LEI/own-CIK/EIN/UEI/ticker/
ISIN/VAT/CAGE/Wikidata/DUNS/GIIN) on their dedicated prop; no-native-prop categories (PFID/FEC/
FARA/CRD/SEC#/SoS reg) as the **BARE value on `registrationNumber` + a native `Identification`
entity** carrying the scheme (`type`/`authority`) — NO prefix, so a customer's clean data matches
and nothing is ignored. The projector sources every key from STRUCTURED fields (never `notes`);
`key_identifier` is internal pointers only. Full map + audit: `work/ftm_align_idkeys/CATEGORICAL_MAP.md`
+ `AUDIT.md`. Live gate: 14/14 `idtype` checks pass + Identification validates; round-trip 18/18;
model validation 0 offenders (10037 props live); suite 481 green; goldens regenerated + inspected.

---

## 3. Edge schema: `relationship_canonical` → FtM edge (with direction)

FtM edge source/target are fixed per schema; our stored direction is checked against
them. **Polarity is a canon invariant — the INVERT rows below are a hard
verification target (a silent inversion passes every row-count check).**

**Maps cleanly (the spine):**

| canon verb | FtM edge | FtM source → target | our direction |
|---|---|---|---|
| FORMER_BENEFICIAL_OWNER, HOLDS_ASSET, HOLDS_INTEREST_IN, SPOUSE_HOLDS_ASSET | `Ownership` | `owner` → `asset` | P-source = owner ✓ (FORMER/DIVESTED set `Interval:endDate`); a `CryptoWallet` endpoint routes per §1a amendment 2026-10-04 (`holder` or `UnknownLink`); an owned Organization projects as `Company`, and any other endpoint outside the model's range sends the edge to `UnknownLink` (§1 amendment 2026-10-04) |
| DIVESTED_TO | `Ownership` (new owner) + `endDate` on prior | owner → asset | trust = new owner; consider `Succession` if entity-replacement |
| RECEIVED_COMPENSATION | `Payment` | `payer` → `beneficiary` | **INVERT**: our recipient is `beneficiary`; amount → `Value:amount`/`currency` |
| **DONATED_TO** (FEC political contributions) | **`Payment`** | `payer` → `beneficiary` | **[amended 2026-06-16, decision #6]** donor = `payer` (our source) → committee = `beneficiary` — **no invert** (contrast RECEIVED_COMPENSATION); amount/currency → `Payment:amount`/`Payment:currency`; types the FEC contribution edges instead of the §3 `UnknownLink` default |
| REPRESENTED_BY (amicus counsel) | `Representation` | `agent` → `client` | **INVERT**: counsel = `agent`; our `O REPRESENTED_BY P` stores client→agent |
| CONTRACTED_WITH | `Contract` / `ContractAward` | (procurement schema) | use `ContractAward` when a DoW award is the object |

**Office-holding — HELD_POSITION_AT (858) + HOLDS_POSITION (442): the hotspot.**
**[SIGNED: decision #4 — faithful 4-way + Position materialization]**

Classify each edge off `role` / `post` / `original_verb`; `Membership` is the
explicit flagged fallback. Every classification lands in the claim sheet with its
`original_verb` so the verify pass spot-checks routing + polarity.

| if the role is… (first match wins) | FtM edge | source → target |
|---|---|---|
| board seat / director / trustee (`role` ∈ {Director, Board, Trustee, Chair of the Board}) | `Directorship` | `director` → `organization` |
| named public office (`post` matches a `Position` node, or `role` ∈ {Secretary, Deputy Secretary, Under Secretary, Administrator, Commissioner, Director of <agency>, Chair of <body>}) | `Occupancy` | `holder` → `post` (a `Position` entity); Position → org via `Position:organization` |
| employment (`role` ∈ {CEO, CFO, COO, President, Managing Director, Partner, Principal, Counsel, Analyst, employee, officer}) | `Employment` | `employee` → `employer` |
| else / unclassifiable | `Membership` (+ `review=1`) | `member` → `organization` |

- `HOLDS_POSITION` = current (no `endDate`); `HELD_POSITION_AT` = former (`endDate` set).
- `RESIGNED` is **not** a separate FtM edge — it sets `endDate` on the relevant
  Directorship/Employment/Occupancy. `APPOINTED` → the same edge with a start/election date.
- **Occupancy materializes `Position` nodes** (we have 345; only the subject-subgraph
  subset is projected). This is the single largest mapping by volume — the classifier
  is deterministic, so it stays mechanical-class.

**No native FtM schema (the accountability layer — lossy).**
**[SIGNED: decision #1 — flatten to `UnknownLink`, verb in `UnknownLink:role`]**

| canon verb | FtM edge | what is carried / lost |
|---|---|---|
| HAS_CONFLICT_WITH (mission-spine, first-class), ADVOCATED_FOR, CRITICIZED, SUPPORTED, OPPOSED, ACTED_AGAINST, FACILITATED, CAUSED, TRADED_AHEAD_OF, DEFENDED, RULED_ON, etc. | `UnknownLink` (`subject` → `object`) | endpoints + `Interval` dates + `proof` kept; **verb preserved as `UnknownLink:role` string** (fallback `Interest:summary`), not a typed edge |
| HAS_AGREEMENT_WITH, TRANSACTED_WITH | `UnknownLink`, or `Payment`/`Contract` if monetary/procurement | interval kept, verb flattened |
| INVESTIGATED | `CourtCase`/`CourtCaseParty` if a docket; else `UnknownLink` | not natively modeled |
| PARTICIPATED_IN | **`Event:involved`** if target is a Deal (→`Event`, §1b); else `Membership`/`ProjectParticipant` | depends on target type |
| FOUNDED | `Ownership`/`Directorship` + role, or `UnknownLink` | founding act not modeled |

Rejected for v1: custom schema extension (breaks vanilla xref + maintenance); drop
(loses the mission accountability layer). Revisit custom-extend only if xref later
demands the typed semantic.

**Amendment 2026-11-28.** The vocabulary's `ftm_edge`
and the projector now agree on every active verb, held by `tests/test_vocab_projector_agree.py`
through `wt.ftm_export.project.route`, which runs the projector's own branches. Each
disagreement was settled by the brief's rule, and the per-verb lines are in
the job brief. New routes, each term read from
`docs/ftm_model_reference.md` (v4.9.2):

| canon verb | FtM edge | FtM source → target | our direction |
|---|---|---|---|
| BENEFICIAL_OWNER, FORMERLY_OWNED (former), LIMITED_PARTNER_OF | `Ownership` | `owner` → `asset` | as stored |
| PORTFOLIO_COMPANY_OF | `Ownership` | `owner` → `asset` | **INVERT**: canon stores company → fund |
| GENERAL_PARTNER_OF, TRUSTEE_OF | `Directorship` | `director` → `organization` | as stored |
| MANAGED_BY | `Directorship` | `director` → `organization` | **INVERT**: canon stores fund → manager |
| LOBBIED_FOR, REGISTERED_AGENT | `Representation` | `agent` → `client` | as stored |
| NAMED_IN, REFERENCED_IN, AUTHORED, CONTRIBUTING_AUTHOR, INCLUDED_IN | `Documentation` | `document` → `entity` | **INVERT**; only when the target projects as a `Document`, else `UnknownLink` by the range guard |
| FIRED | office-holding classifier | as `HELD_POSITION_AT` | as stored, former |
| FAMILY_OF (new) | `Family` | `person` → `relative` | as stored; the kin term rides `Family:relationship` |
| ASSOCIATE_OF (new) | `Associate` | `person` → `associate` | as stored; the association word rides `Associate:relationship` |
| ORGANIZER_OF (new) | `UnknownLink` | `subject` → `object` | as stored; the reference's `Directorship` names governance properties only |

`Family` and `Associate` take `Person` at both ends; another endpoint sends the edge to
`UnknownLink` with its verb and kin word in `role`. The vocabulary moved to `UnknownLink` for
FUNDED, DIVESTED_TO, MERGED_WITH, BENEFICIARY_OF, APPOINTED, DEFENDED, CONTRACTED_WITH and
AWARDED_TO, whose canon rows do not carry the typed schema the row had named. Held, each
on the test's exception list: the court-party verbs (cases are canon `Event` nodes, and
`CourtCaseParty` needs a `CourtCase`), INCORPORATED_IN and NODE_REDIRECT_OF (the projector
still emits `UnknownLink` for both), and three rule-(a) routes that change the
`tests/fixtures/canary_small` goldens: HAS_LIABILITY_WITH → `Debt`, REGISTERED_FARA_FOR →
`Representation`, SUBSIDIARY_OF → inverted `Ownership`.

**Amendment 2026-11-29 (under
the maintainer's instruction of 2026-11-29 quoted at its top).** The held routes are wired, the canary
goldens regenerated, and each term was read from the reference and passed by `live_gate.py`
against followthemoney 4.9.2 the same day:

| canon verb | FtM edge | FtM source → target | our direction |
|---|---|---|---|
| HAS_LIABILITY_WITH | `Debt` | `debtor` → `creditor` | as stored; Debt carries neither `role` nor `status` |
| REGISTERED_FARA_FOR | `Representation` | `agent` → `client` | as stored (registrant → foreign principal) |
| SUBSIDIARY_OF | `Ownership` | `owner` → `asset` | **INVERT**: canon stores child → parent; a child outside `Asset` (a PublicBody component) stays `UnknownLink` by the range guard |
| DEFENDANT, PLAINTIFF, PARTY_TO, ARGUED_IN | `CourtCaseParty` | `party` → `case` | as stored, when the target is a case node (§1 amendment 2026-11-29) |

The `Documentation` route now puts the verb in `role` ahead of the edge's own role (PR 858
review), so an author and a person only named in a document export apart.

**Amendment 2026-11-29.** FAMILY_OF exports **INVERT**: the canon target is
`Family:person` and the canon source `Family:relative`. The kin term in `role` names what the
canon subject is to the target (P1 FAMILY_OF P2, role son, says P1 is P2's son), and FtM reads
`Family:relationship` from the primary person's side, so the relative is the subject. The row
above that reads "as stored" is superseded. ASSOCIATE_OF stays as stored, since its terms are
symmetric. The FtM property text stays VERIFY-BEFORE-STATING until `live_gate.py` passes it.

**Amendment 2026-11-29 (the same authority as §1a's amendment of the day).** Two
verbs link a licence. Each term was read from the reference and from the installed
followthemoney 4.9.2 in a scratch venv (brief P8), and `live_gate.py` passed all fifteen new
terms the same day:

| canon verb | FtM | FtM source → target | our direction |
|---|---|---|---|
| LICENSOR_OF (issuer → licence) | folds into **`License:authority`** (range LegalEntity) | (a property, no edge) | the audit row reads `License:authority`, polarity `FOLDED`, flag `FOLDED_INTO_LICENSE_AUTHORITY`; the edge's `startDate` becomes `License:contractDate`, and its `endDate` degrades into `License:description` as `ends <date>` (`LICENSE_END_DEGRADED`), because License has no `endDate` in 4.9.2; an edge into a non-License, or from a non-LegalEntity, is `UnknownLink` (`LICENSOR_TO_UNKNOWNLINK`) |
| LICENSEE_OF (holder → licence) | **`ContractAward`** | `contract` → `supplier` | **INVERT**: contract = the licence (range Contract, which License extends), supplier = the holder (LegalEntity); `startDate`, `endDate` ("the date of expiry of a document"), `status` and `role` carry the holder's term and a revocation; a non-License target stays `UnknownLink` by the range guard |

**Amendment 2026-11-29 (on the maintainer's request
in session of 2026-11-29).** One verb names the organizer of an event, kept apart from ORGANIZER_OF's formation
sense. `Event:organizer` is read from the reference (`## Event`, type entity); its range, LegalEntity, is written from
followthemoney 4.9.2's `Event.yaml` and waits on `live_gate.py` on a local machine:

| canon verb | FtM | FtM source → target | our direction |
|---|---|---|---|
| ORGANIZED_EVENT (organizer → event) | folds into **`Event:organizer`** (range LegalEntity) | (a property, no edge) | the audit row reads `Event:organizer`, polarity `FOLDED`, flag `FOLDED_INTO_EVENT_ORGANIZER`; the edge's own dates are not carried onto the Event, which keeps its own date; a source outside LegalEntity is `UnknownLink` flagged `RANGE_TO_UNKNOWNLINK:Event:organizer`, and a target that is not an Event, a CourtCase included, is a plain `UnknownLink` |

A dated purchase needs no verb. `ACQUIRED` is deprecated and names `OWNS`, whose route already
gives `Ownership` with the edge's dates and role: a periodic transaction report's purchase line
is `OWNS`, filer → security, `startDate` the transaction date, `role` `purchase`. A sale is
`FORMERLY_OWNED` with `endDate`.

**Amendment 2026-11-29 ("put the verb in role on Representation and Directorship too").** Every
`Representation` and every `Directorship` the projector emits carries the canon verb first in
`role`, then the edge's own role when it has one, as `Documentation` and `CourtCaseParty` do. That
covers LOBBIED_FOR, REGISTERED_AGENT, REGISTERED_FARA_FOR and REPRESENTED_BY on `Representation`;
GENERAL_PARTNER_OF, TRUSTEE_OF and MANAGED_BY on `Directorship`; and the `Directorship` the
office-holding classifier picks for HELD_POSITION_AT, HOLDS_POSITION, RESIGNED and FIRED, where the
verb also says current from former on an edge with no `endDate` (`FORMER_NO_ENDDATE`). So a FARA
registration, a lobbying registration, a registered agent and counsel export apart. No route,
polarity or endpoint moved. Employment, Membership, Occupancy and Ownership keep the edge's own
role only. `Representation:role` and `Directorship:role` were read from the reference and passed
by `live_gate.py` against followthemoney 4.9.2 the same day.

**Amendment 2026-11-29 ("put the verb in role on Ownership too").** Every `Ownership` the
projector emits carries the canon verb first in `role`, then the edge's own role when it has one.
That covers the forward `OWNERSHIP_VERBS` (OWNS, FORMERLY_OWNED, FORMER_BENEFICIAL_OWNER,
HOLDS_ASSET, SPOUSE_HOLDS_ASSET and the rest of the bucket), the inverted PORTFOLIO_COMPANY_OF and
SUBSIDIARY_OF, and the leaf UNDERLYING_ASSET_OF. So OWNS and FORMERLY_OWNED, or HOLDS_ASSET and
SPOUSE_HOLDS_ASSET, export apart, and former ownership is told by the verb where the edge has no
`endDate`. No route, polarity or endpoint moved. The wallet folds (`CryptoWallet:holder`, and the
ownership edge a wallet cannot sit in, which goes to `UnknownLink` with its verb) and the
range-guard fallback are unchanged. Employment and Membership keep the edge's own role only,
pending the maintainer; Occupancy carries no `role`. `Ownership:role` was read from the reference and passed
by `live_gate.py` against followthemoney 4.9.2 the same day.

**Amendment 2026-11-29 ("Employment and Membership get the verb too").** Every `Employment` and
every `Membership` the projector emits carries the canon verb first in `role`, then the edge's own
role when it has one. Both come only from the office-holding classifier, for HELD_POSITION_AT,
HOLDS_POSITION, RESIGNED and FIRED, and the role-less `Membership` fallback
(`OFFICE_MEMBERSHIP_FALLBACK`) now carries the verb as its only `role`. So a current post and a
former one export apart on these two schemata as on `Directorship`, where the edge has no
`endDate`. No route, polarity or endpoint moved, and the fallback flag stays. The range-guard
fallback to `UnknownLink` is unchanged. Occupancy carries `status`, not `role`, and is unchanged.
`Employment:role` and `Membership:role` were read from the reference and passed by `live_gate.py`
against followthemoney 4.9.2 the same day.

---

**Amendment 2026-12-15 (on the maintainer's word of the same
day).** The line of 2026-11-28 sent every AWARDED_TO row to `UnknownLink`, because canon holds no Contract node. A row
whose notes name one federal award now reaches the schema the map first gave it. Each term is in the reference, and
`live_gate.py` checked it against the installed followthemoney 4.9.2 the same day:

| canon verb | FtM | FtM source → target | our direction |
|---|---|---|---|
| AWARDED_TO, when the notes hold exactly one `piid=` value and exactly one `/award/CONT_AWD_...` address whose id carries that PIID | **`Contract`**, materialized once per award id (`wt-award-<id>`, its underscores written as dots because FtM drops a reference that holds one), and **`ContractAward`** | `contract` → `supplier` | canon source becomes `Contract:authority`, canon target `ContractAward:supplier`; `name` is the PIID, `contractDate` and `date` the action date, `endDate` the end of performance, `classification` the PSC and NAICS codes; an endpoint outside `LegalEntity` sends the edge to `UnknownLink` and makes no Contract |
| AWARDED_TO, any other row | `UnknownLink` | `subject` → `object` | as stored, unchanged |

No amount is emitted. Canon's `amountUsd` on these rows holds an obligation, and the value itself is withheld on the
rows marked `value_disclosed=FALSE` (audit flag `AWARD_VALUE_WITHHELD`). CONTRACTED_WITH is not routed. The field
mapping behind the names is `docs/Procurement_Crosswalk.md`.

## 4. Provenance carry-over

`source_ids` → `Interval:proof` (edges) / `Thing:proof` (nodes) — both reference a
source **Document** entity; our `S###` documents project to FtM `Document`/`Pages`.
`tier`/confidence have **no** FtM property — they live in the dossier chip layer, not
the export. The FtM export carries the *facts*; the dossier chip carries the *tier
read*. Keep them separate (the projection principle).

---

## 5. Decisions — ALL SIGNED 2026-06-15 (the maintainer)

1. **Accountability-verb policy = flatten to `UnknownLink`** (verb → `UnknownLink:role`,
   fallback `Interest:summary`). Lossless on endpoints + `Interval` + `proof`;
   vanilla-yente compatible.
2. **Org node split = `CIK ⇒ Company` · `government ⇒ PublicBody` · `else ⇒ Organization`**
   (EIN on non-CIK orgs → generic `LegalEntity:taxNumber`).
3. **Security tri-split = keyword classifier (account-type + name tokens), `Asset`
   fallback flagged** (§1a).
4. **Office-holding = faithful 4-way** (Directorship / Employment / Occupancy /
   Membership classifier off role tokens; Occupancy materializes `Position` nodes;
   Membership = flagged fallback).
5. **PFID home = `LegalEntity:registrationNumber`** (stored `PFID:805-…`, `[PFID]`
   note), no custom property in v1.
   - **[REVISED 2026-06-20 — DECIDED; the maintainer delegated the call]** The v1
     "prefix-tagged `registrationNumber`" (`PFID:805-…`) is **superseded**. It was customer-harmful:
     a `PFID:`/`CRD:`/`FEC:` prefix means a counterparty's clean `805-…` value will NOT match ours,
     and it forces every consumer to parse our private prefixes. FtM 4.9.2 has no native
     `pfidCode`/`crdCode`/`fecId`/`faraId`/`secNumber`, but it DOES have the native **`Identification`**
     schema (`holder` + `number`(=identifier, matchable) + `type` + `authority` + `country`) — that
     is exactly how FtM accounts for authority-issued ids it has no dedicated property for, in tabular/
     graph form. **New rule:** PFID/CRD/SEC#/FEC/FARA/SoS → the **BARE value on
     `LegalEntity:registrationNumber`** (matchable, no prefix) **+ a native `Identification` entity**
     carrying the scheme (`type`) and issuer (`authority`). Bare → "just works" for matching; the
     `Identification` preserves what each id *is* with zero custom parsing — nothing ignored. A
     qualified CIK (`CIK_GP`) is NOT emitted (parent/sub trap; bare would false-match the parent).
     Verified live: 104 Identification entities, 0 prefixed registrationNumber values, model
     validation 0 offenders. No custom schema, vanilla-yente/Aleph native. (`AUDIT.md` §4.)
6. **DONATED_TO → `Payment`** (`payer`→`beneficiary`, **no invert**; amount/currency typed via
   `Payment:amount`/`Payment:currency`). **[amended 2026-06-16]** — types the FEC contribution
   layer instead of flattening it to `UnknownLink`.
7. **Deal nodes (`deals_v2`) → FtM `Event`** (multi-party hub; participants → `Event:involved`;
   `deal_type` + USD value carried as category/description; typed-transaction classifier deferred
   to v2). **[amended 2026-06-16]** — §1b.

**Open for BB-5.8 build (not blocking the sign-off):** re-validate FtM
`Schema:property` identifiers against the installed model at env stand-up; quantify
the name-only export-display-only set on the live subgraph (readiness audit: ~437
orgs / ~70%).

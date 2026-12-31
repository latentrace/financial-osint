# Investigation records map and pattern library

*Reference for the lt-investigation-scoping skill (lookup material lives in docs/, the skill points). The skill's method step 4 (map each atom to its primary record) and the pattern hunt read this file on demand. Edits here are edits to the scoping desk's domain knowledge; keep the skill's pointer accurate.*

## The primary-record map (your domain knowledge)

Grouped by the question being asked. Name the record, not the category. Which source carries
each record, and whether it is wired, is the data catalogue's question, not this file's: the
groups below map to the catalogue's groups (`docs/sources/Data_Catalogue.md`: OFFL for the
revolving door, CORP for capital and structure, INFL and GOVM for the money, LEGAL for
litigation and enforcement, XBRD for overseas ownership, ASSET for aircraft, vessels and land),
and a record named here is reached through the catalogue row that ranks its source.

**Revolving door and financial conflict**
- OGE Form 278e (annual public financial disclosure): assets, outside positions, income. The spine of
  every conflict story.
- OGE Form 278-T (periodic transaction report): trades during service.
- Ethics agreements, recusal statements and letters: what the official promised to divest or step back
  from.
- Ethics waivers and authorizations (18 U.S.C. 208(b)): permission to act despite a conflict. A waiver
  is itself a story.
- Post-employment / cooling-off bars (18 U.S.C. 207): the window in which contact with the former
  agency is restricted. The contact inside the window is the lead.
- Agency calendars, visitor logs, meeting records (FOIA): whether the contact actually happened.

**Capital and corporate structure**
- SEC EDGAR: 10-K, DEF 14A proxy, Forms 3/4/5 (insider holdings), SC 13D/13G (5 percent beneficial
  ownership), 13F (institutional holdings), S-1 / 424B (offerings). The CIK is the identity key.
- Form ADV (every registered investment adviser): Part 1A Schedule A
  and B (direct and indirect owners), Schedule D Section 7.A (financial-industry affiliations), and
  Schedule D Section 7.B.1 (each private fund the adviser runs, with gross asset value, fund type, and
  the GP and related persons). This is the control record, not the name record, and it is where the
  fund family becomes visible.
- **The ADV chain** is the technique: walk adviser -> related persons
  -> advised private funds (7.B) -> control persons (Schedule A and B) to map a fund family from
  control facts, not name tokens. It is the cleanest defeat of the parent/subsidiary trap, because it
  tests against the filing whether an LP and an LLC, or a Cap Corp and an Inc, are one control group or
  two distinct entities, rather than guessing from string overlap. The resolved chain feeds
  lt-entity-resolution; the fund-to-asset detail it exposes is where the leaf edges
  (UNDERLYING_ASSET_OF) come from.
- GLEIF (LEI), state Secretary of State registrations, CUSIP / ticker, UCC liens.

**Money toward influence and toward government**
- FEC itemized receipts: donations, by committee and window. A lawful donation count is not wrongdoing
  on its own.
- Lobbying disclosures LD-1 / LD-2 (LDA): who lobbied whom, on what.
- FARA registrations: representation of a foreign principal. A FARA gap is a lead.
- IRS Form 990: nonprofit and 501(c)(4) flows, dark-money tracing.

**Government spending toward the firm**
- USASpending.gov and FPDS (contract awards), SAM.gov (entity registration), GAO and Inspector General
  reports, congressional hearing and committee report records.

**Litigation and enforcement**
- Overseas courts by the subject's jurisdiction: first find what that jurisdiction's courts, judgment
  databases, insolvency registers and regulators expose and the desk can reach (server-side or in the
  browser pane), probe each with a known case, catalogue it; then run the party sweep as the US sweep is
  run, every name with a control. Found so far: UK judgments (LEGAL-27), Cyprus, the Czech
  insolvency register, Romania, the Russian arbitration courts (read-only,
  no file ever downloaded from a Russian or Chinese government source); the anonymised publishers
  carry no party search. A foreign action is where a chain's pledges, loans and sanctions
  complaints surface.
- PACER / RECAP via CourtListener (a connected MCP), SEC enforcement actions, DOJ releases, state AG
  actions. A litigation atom carries the case count, the causes of action, and whether the subject is
  named personally.

**Overseas and beneficial ownership**
- OpenCorporates, the ICIJ Offshore Leaks Database, OCCRP Aleph, Companies House (UK) and peer
  registries, FinCEN beneficial-ownership, OFAC SDN (sanctions), the BIS Entity List (export control),
  CFIUS, and sovereign-wealth-fund or foreign-LP disclosures. The story is usually the chain, not the
  node: who ultimately owns or controls, through how many layers, in which secrecy jurisdiction.

## The pattern library (the shapes you hunt)

Each pattern names its disconfirming check inline, so you go looking
to kill it.

The table is the index: every shape below with its group, where its hunt runs and the catalogue rows
that carry it. It is generated from `inputs/patterns/patterns.csv`, and `tests/test_patterns_registry.py`
holds the table and the entries in step. The entries are the reading text and are written by hand.

<!-- patterns-index:start generated by wt/patterns/registry.py from inputs/patterns/patterns.csv; edit the CSV, then run python3 -m wt.patterns.registry --write -->

| Shape | Group | Hunt | Catalogue rows |
|---|---|---|---|
| The revolver | join | `wt/sources/lda/lda_hunts.py` | INFL-03, OFFL-02, OFFL-01 |
| Asset held while deciding | join | screen `asset-held-while-deciding` | OFFL-01, OFFL-03, GOVM-01 |
| Alumni placement, both directions | join | by hand | OFFL-02, OFFL-08, CORP-02 |
| Capital toward a decision | join | by hand | INFL-02, INFL-03, INFL-01, GOVM-01 |
| The undisclosed version | join | by hand | INFL-01, INFL-03, CORP-02, OFFL-01, OFFL-07, ASSET-09, ASSET-12 |
| The red-flag disclosure | join | by hand | INFL-03 |
| Foreign influence through a domestic front | join | `wt/sources/lda/lda_hunts.py` | INFL-01, INFL-03 |
| The peer-relative anomaly | filing-set | `wt/sources/lda/lda_hunts.py` | GOVM-01, INFL-02, INFL-03 |
| The one-shot whale | filing-set | `wt/sources/lda/lda_hunts.py` | GOVM-01, INFL-02, INFL-03 |
| Say against pay | join | by hand | INFL-02, INFL-03, OFFL-10, GOVM-12 |
| Concentration on one body | filing-set | by hand | GOVM-01, INFL-03 |
| Boilerplate and the filing mill | filing-set | `wt/sources/lda/lda_hunts.py` | INFL-01, INFL-03 |
| The slip | filing-set | `wt/sources/lda/lda_hunts.py` | INFL-01, INFL-03 |
| The parked title | instrument | by hand | ASSET-09, LEGIS-05 |
| The side conveyance | instrument | by hand | ASSET-09, LEGIS-05 |
| The other side's form | join | by hand | CORP-01, GOVM-12, INFL-03, INFL-04 |
| One name, many persons | structure | by hand | CORP-03, CORP-05, CORP-14, INFL-04, LEGIS-05 |
| The dark layer | structure | by hand | CORP-03, GOVM-01, GOVM-12, INFL-04 |
| Two registers, two stories | join | by hand | CORP-01, CORP-03, CORP-05, INFL-04 |
| The window and the room | structure | by hand | INFL-04, NET-01 |
| The recapitalization on the eve | timing | by hand | XBRD-02, XBRD-04, XBRD-06, XBRD-07 |
| The facilitator as the subject | structure | by hand | ASSET-09, CORP-08, CORP-09, CORP-10, CORP-11, CORP-12, CORP-13, CORP-14, CORP-15, LEGAL-01, LEGAL-04, LEGAL-19, LEGAL-20, LEGAL-21, LEGAL-22, LEGAL-23, LEGAL-24, XBRD-07 |
| The no-charge agreement | instrument | by hand | CORP-05, INFL-11 |
| The stacked gift | join | by hand | CORP-05, INFL-02, INFL-07, INFL-08, INFL-11, LEGIS-05 |
| The interval | timing | screen `the-interval` | CORP-05, INFL-02, INFL-11, XBRD-06, LEGAL-01 |
| The burst | timing | screen `the-burst` | CORP-05, GOVM-12, INFL-01, INFL-03, XBRD-06 |
| The dollar-exact step | join | by hand | GOVM-01, GOVM-12, INFL-02, INFL-11 |
| The declared split | join | by hand | OFFL-01, CHAIN-02, INFL-01, CORP-01 |
| The account that outgrows its appropriation | filing-set | `wt/sources/omb/sf133_ratio.py` | GOVM-01, GOVM-12 |
| The busy zero | filing-set | by hand | CORP-05, GOVM-01, INFL-04, NET-01 |
| The pivot | timing | by hand | CORP-05, NET-01 |
| Two totals, two measures | join | by hand | GOVM-12 |
| The common hand | structure | by hand | ASSET-09, CORP-05, INFL-04, LEGAL-01, XBRD-06, GOVM-01 |
| The revival | timing | by hand | CORP-05, INFL-04, NET-01 |
| The next edition | filing-set | by hand | OFFL-01, INFL-03, INFL-01, CORP-01 |
| Wealth against known income | join | by hand | OFFL-01, OFFL-07, ASSET-09, ASSET-12, ASSET-01, ASSET-06, CORP-05 |
| The name on the title | structure | by hand | ASSET-09, ASSET-12, ASSET-01, ASSET-06, CORP-05, INFL-04, OFFL-01 |
| The power of disposal | structure | by hand | ASSET-09, CORP-05, LEGAL-01 |
| The loan with no need | instrument | by hand | ASSET-09, CORP-07, XBRD-50, OFFL-01 |
| The claim nobody defends | join | by hand | LEGAL-01 |
| The single bid | filing-set | `wt/sources/usa/usa_ocds.py` | GOVM-01 |
| The supplier out of its line | join | by hand | GOVM-01, GOVM-02, CORP-05, NET-01 |

42 shapes, 11 with a hunt in code. Groups: join (two or more record sets joined on an identity, an amount or a statement); filing-set (one filer or one population measured against itself or its peers); instrument (the terms of one instrument, read line by line); structure (who the legal persons are, who recurs, and where the record goes dark); timing (dates, order and cadence). `python3 -m wt.patterns.registry --applicable <catalogue ids>` lists the shapes a record set can carry; `--asked` prints the same as the block a job's FINDINGS fills in.

<!-- patterns-index:end -->

- **The revolver.** Official to industry to government, or the reverse. The legal pressure point is the
  cooling-off window; the story is a contact inside it. Kill check: the bar did not apply, or the
  contact is documented as permitted.
- **Asset held while deciding.** A position or holding in a contractor, or in a fund that holds it,
  retained while the official makes decisions affecting it. The 278e shows the holding, the recusal
  record shows whether they stepped back, the decision record shows whether they acted anyway. The
  story is the GAP between them. Kill check: a completed divestiture or a recusal on file covering the
  decision. The same shape off the federal register has the vendor's owner sitting on the body
  when it approved the funding for the program the vendor sells into, where the
  records are the body's own roster and minutes, the recusal, if there was one, is in the minutes, and a
  current seat is claimed only when a current roster shows it ("sat on", not "sits on").
- **Alumni placement, both directions.** The fund seeds its people into the agency that buys from or
  oversees its portfolio; the agency's people land at the fund. Map the roster both ways. Kill check:
  the placements predate any decision nexus, or no decision authority attaches.
- **Capital toward a decision.** Donations, speaking fees, board seats, or a fund stake flowing toward
  a decision-maker around a favorable decision. Association, never causation, until a record draws the
  line; flag the confounders. Kill check: the timeline inverts, or the decision was made by others.
- **The undisclosed version.** For each pattern, the sharpest story is usually the MISSING disclosure
  or the absent recusal, not the disclosed one. Look for the form that should exist and does not.
  The same holds inside a form that was filed. An official's declaration sets the opening balance for
  wealth against known income, and an asset the registers show and the declaration omits is the lead:
  the Kazinda court drew its inference from properties left off the declarations, as the Basel
  Institute tells the case (OFFL-01, OFFL-07 against ASSET-09 and ASSET-12; widened 2026-12-14).


The three above that no single source answers, asset held while deciding, alumni placement both ways and
the undisclosed version, are the join patterns, and they are ours: the published playbook sets have
nothing for them. The eight below were added 2026-10-03 from muck's twelve playbooks. Each hunt names its catalogue row (`docs/sources/Data_Catalogue.md`) and runs as code where
it can (`wt/sources/lda/lda_hunts.py` carries the Senate LDA ones); a hunt's output is a lead until the
filing is read, and the kill check is run before the lead is written down.

- **The red-flag disclosure.** A registrant or lobbyist who carries a self-reported conviction,
  debarment or sanction and is active, often for a notable client. Record: the LD-2's
  `conviction_disclosures` (INFL-03), read beside the grant records. Kill check: the disclosure concerns a namesake, or the conviction
  is outside the beat.
- **Foreign influence through a domestic front.** A domestic-looking client whose LD-2 lists a foreign
  owner or contributor at 20 percent or more, lobbying on an issue that touches that owner, with no FARA
  registration for the principal. Record: the LD-2's `foreign_entities` (INFL-03) against FARA
  (INFL-01) and the owner's own register (XBRD). Kill check: the registrant is exempt from FARA because
  it registered under the LDA (the statutory exemption, confirmed through legal-research before it is
  stated anywhere), or the foreign holding is below the line.
- **The peer-relative anomaly.** One filing's figure far from the filer's own baseline, measured in log
  space so a tenfold jump and a tenth-sized report both show: a windfall engagement or an under-report.
  Record: `income` by registrant and filing type (INFL-03); the same shape fits obligations by recipient
  (GOVM-01) and receipts by committee (INFL-02). The figure is query-cited; the filing is the record.
  Kill check: a quarterly figure set against a year-to-date one, an amendment, or a merger of
  registrants.
- **The one-shot whale.** A counterparty seen exactly once, for a top-percentile sum: one fight, not a
  relationship. Record: a `client_name` seen once with a top-percentile `income` (INFL-03); a one-time
  donor (INFL-02); a single large award (GOVM-01). Kill check: the client files under another name
  (resolve first), or the engagement spans a registration and a termination.
- **Say against pay.** A public statement that contradicts the money: a member's releases on an issue
  set beside the lobbying aimed at the member's committee and the money received, in the same quarter.
  Record: Congress Press (OFFL-10, a candidate row: the members' own releases with the bioguide id, 2001 to present), beside INFL-02 and INFL-03.
  A contradiction is an inference across three records. Kill check: the release predates the money,
  the committee assignment changed, or the statement concerns a different provision. The same shape with
  the government as the speaker sets its own account in a court filing against its own
  books.
- **Concentration on one body.** A client or firm aiming far more of its activity at one agency or
  committee than its peers do; the concentration itself is the story. Record: `government_entities` and
  `issue_codes` by client (INFL-03); awards by agency (GOVM-01); report the share against the
  population's share. Kill check: the body is the only one with jurisdiction over the issue.
- **Boilerplate and the filing mill.** The free-text field meant to say what the filer did repeats
  word for word across unrelated records. One registrant stamping one sentence across many clients is a
  template mill; many registrants reaching for the same phrase is the industry's vagueness norm; either
  way the disclosure discloses nothing, and the duplication is provable from the filings. Record:
  activity descriptions by registrant (INFL-03); FARA activity descriptions (INFL-01); grant purposes
  and procurement justifications. Kill check: the phrase is the form's own suggested wording.
- **The slip.** A high-volume filer breaks its own template once: a description far longer than its
  norm, a named office, a field it always leaves blank filled in, an amendment that changes a fact. The
  deviation from the filer's own norm is the thing it did not mean to disclose. Record: the registrant's
  own filing set (INFL-03; FARA supplemental statements, INFL-01), read against its median. Kill check:
  the filer changed counsel or software, or the named office is boilerplate elsewhere.

The eleven below were added 2026-10-03 from five investigations, each traced to the record that made it
and to the read that reset the frame. None was the opening hypothesis of its investigation. Each is the
shape the records held after the first frame was killed or narrowed, which is why a library built from
opening hypotheses alone would not carry them. Two entries above were widened instead of duplicated
(asset held while deciding; say against pay).

- **The parked title.** A public body takes title to a private project so the project is exempt from
  property tax, and leases it back. The executed lease, not the authorizing resolution or the release,
  holds the terms: whether the tenant can leave at will and for what price, when the jobs clock starts,
  who can amend the payment schedule and whether the taxing bodies that depend on it must consent, who
  pays the body's counsel. The resolution can state none of this ("as negotiated"). Record: the executed
  lease and resolution in the board's own file, the recorded conveyance to the body (ASSET-09), the
  minutes and recordings, the state's PILOT cap statute (LEGIS-05); counsel's account to the board is
  read against the instrument, never in its place.
  Kill check: the lease was in the public file before the vote and the resolution incorporates it, and
  the exit and amendment terms match the state's standard form.
- **The side conveyance.** Several instruments recorded within minutes of each other by the same hands
  are one transaction, and the one the release never mentions is the story. Read them in recording order
  with the consideration and the authority each recites, and read every subparagraph of the cited
  statute for where the proceeds must go and who must approve first. Record: the clerk's conveyance
  index by grantor, grantee and the morning's instrument numbers (ASSET-09); the statute each instrument
  names as its authority (LEGIS-05). Kill check: the side instrument is recited in the main one or in the release, and
  its consideration is market.
- **The other side's form.** A payment the recipient's books do not name is on the payer's own
  disclosure, because the payer's duty to file is a different duty from the recipient's. When a channel
  keeps the payer anonymous by design, enumerate the payers and search the filing each of them owes: the
  lobbying contribution report's payee and honoree fields (INFL-03), a foundation's grants schedule
  (INFL-04), an issuer's filings (CORP-01), a paying agency's budget-execution lines (GOVM-12). Carry the
  field terms with any zero. The scoping skill's inversion section is the method; this is the hunt. Kill
  check: the payer described the payee or honoree in other words (search both fields, both periods, with
  a control query), or the disclosed payment is a different one.
- **One name, many persons.** The name a roster, a brand or a story uses is not a legal person, and the
  count of legal persons behind it decides the question: who gave, who files, whose limit applies, which
  one holds the assets, where it is organized. Resolve the name to its registry entities before any
  claim, and pull each entity's full governing-persons list and the owner of each shared address, since
  a search keyed on one person returns only that person's rows; a trust-company brand on several charter
  lists is as many legal persons as charters, tied to a group only by the regulator's approval record.
  Record: the state registry's officer, agent and address fields (CORP-05, CORP-14), GLEIF
  (CORP-03), the IRS business master file (INFL-04), and the attribution rule of the statute where a
  limit is at stake (LEGIS-05). Kill check: the statute treats the entities as one person, or the trade
  name is a registered fictitious name of a single entity.
- **The dark layer.** A money or asset layer that by law files nothing: a parent and its subordinates
  under a group exemption, an account missing from the spending feed, an office outside the
  public-records statute. Its zero is structural, not evidentiary, and a write-up that says "we could not
  find where the money went" without saying why misreports the record. Name the boundary, then hunt at
  it: the entities on the filing side of the line, the entity split across it, the counterparty that
  does file, the subsidy recipient whose own application and expense lines name the vendor. Record: the IRS business master file's filing-requirement code and group exemption number
  (INFL-04), GLEIF for the issuers (CORP-03), the SF133 against USAspending (GOVM-12, GOVM-01), the
  agency-held copy of an instrument the exempt office holds. Kill check: the layer files somewhere else (a
  990-T, a state charity registration, a published audited statement), or the payment crossed to a
  filer.
- **Two registers, two stories.** The same relationship described differently by two registries the
  parties themselves file to: an entity that declares no person controls it in one register while
  sitting inside a group exemption in another; a holding corporation listed where the roster
  names the operating company. Record: GLEIF level 2 parent exceptions (CORP-03) against the IRS
  affiliation code and group exemption (INFL-04); an issuer's subsidiaries exhibit (CORP-01) against the
  state registry (CORP-05). Kill check: the registers define control differently (accounting
  consolidation against tax affiliation), so both are true and the contradiction is definitional.
- **The window and the room.** The one well-documented decision is a window on a standing arrangement,
  and the arrangement is the story: a vendor selling into a program whose funding body its owner sat on. Size the room
  from the parties' own claims over time and from the rosters, then test the claim of scale. Record: the
  vendor's own site and its archive history (NET-01), the bodies' published rosters and minutes across
  years, the program's grant terms, the filers at the boundary (INFL-04). Kill check: the base resolves
  small or regional, or the arrangement is a one-off; a recusal in the minutes ends the conflict thread
  and leaves the scale question standing.
- **The recapitalization on the eve.** A person's companies change their registered capital, by
  certified revaluation of assets or by pledged cash, in the weeks around that person's appointment,
  engagement or public act. The gazette dates the decision, the notary, the registration and the
  accountant, and the sequence is the finding, stated with no motive implied; what was revalued, whether
  the pledged cash was paid and who the counterparty is are the registry file's to answer, not the
  notice's. Record: the trade-registry gazette and company file (XBRD-06, XBRD-04, XBRD-07, XBRD-02),
  beside the dated appointment record. Kill check: a statutory or tax-driven revaluation window moved
  many companies' capital the same season (established through legal-research before it is stated
  anywhere), or the increase predates any relationship.
- **The facilitator as the subject.** The trustee, registered agent, free-zone operator or commercial
  agent that forms, administers or fronts a structure is searchable by its exact legal name across
  courts, registers, sanctions actions and other parties' exhibits, where the beneficial owner is not; a
  country word matches surnames and captions, a facilitator's legal name does not. Start from the firms
  the regulators list, search backward from the enforcement date (the trustee's name can sit in a public
  docket months before the agency acts), and follow the chain to the one register that names people and
  the one that names assets. Record: the trust-company and trust-bank lists (CORP-08 to CORP-13),
  Florida's officer-listing register and the deeds behind it (CORP-14, CORP-15, ASSET-09), the Gulf
  free-zone directories (XBRD-07), the court record by exact name (LEGAL-01, LEGAL-19 to LEGAL-24), OFAC
  (LEGAL-04). Kill check: the firm's role is ministerial and the instrument names the controller
  elsewhere, or the exact name has a namesake on the list. The local partner paid at the moment of a public award is the same subject, searched the same
  way: a March 2013 payment by a bank's Tanzanian sister company to a local partner, suspected of being
  meant to win officials' favour for a USD 600 million government placement, and commissions of more than
  USD 16 million on one Peruvian aircraft purchase, about USD 708,000 of it forwarded to the seller's own
  vice-director (the Basel Institute's accounts of the Standard Bank agreement of 2015 and the Peruvian
  forfeiture; the settlement papers and dockets, LEGAL-01; widened 2026-12-14).
- **The no-charge agreement.** A private party supplies a public function for nothing, keeps the asset
  it creates and names no terms for it. The consideration is the access, the data or the pole, and the record of it is
  thin by design. Hunt where the public record does exist: the agreement and its cancellation at the
  public body, the licensing regulator's file, the neighboring bodies' agendas for successor
  arrangements, the operator's political giving. The famous national vendor is the baseline, not the
  local story. Record: the public body's agreement and minutes (a public-records request; no catalogue
  row), the state licensing regulator's roster, the state's campaign-finance exports (INFL-11), the
  registry for the operator's cluster (CORP-05). Kill check: the agreement states terms for the data and
  a price, or the agency's own policy governs the access.
- **The stacked gift.** Same recipient, same day or week, parallel amounts from entities that share an
  owner, officer, agent or mailbox. Lawful or not turns on the statute's attribution rule and on the
  limit for that office class in that year, both established before anything is written. Runs as code:
  group contributions by recipient and date, join contributor names to the registry's officer and agent
  fields, flag the clusters. Record: the state's campaign-finance exports with address and employer
  (INFL-11, INFL-07, INFL-08; INFL-02 federally), the registry (CORP-05), the attribution statute
  (LEGIS-05). Kill check: the entities are not one person under the rule, or the aggregate sits under the
  limit; a shared address that is a registered agent's proves nothing.

Nine more, added 2026-10-04 from the same five investigations read a second way, for the timing, cadence,
scale and reconciliation signals in them. Each is a measurement before it is a story, and each is first tested against the coverage of the
record that shows it: a pilot's heavy Delaware count measures which courts publish, not where
the structures are; a bucket built by keyword matching is not a count; an unread image file is not a zero.
Four run as code over records already catalogued (the interval, the burst, the dollar-exact step, the
account that outgrows its appropriation). Three are built: the fourth (`wt/sources/omb/sf133_ratio.py`), and the interval and the burst as screens over canon's dated facts
(`inputs/screens/the-interval.sql`, `the-burst.sql`), which read only what
canon dates: a record held in a briefing and not yet in canon as a dated edge cannot appear. The
dollar-exact step is not built.

- **The interval.** The days between a private act and the public act it sits beside, stated as the
  records date them and with no motive implied: a revaluation days before the appointment; a PAC gift weeks
  after the company's formation; a settlement dated days before the agency's first letter. The same clock on a
  stated relationship: the first dated co-record against the window the parties give ("a couple of years
  ago" against a recent first record). This is the measuring instrument for capital toward a
  decision's kill check. Record: dated registry and gazette events (CORP-05, XBRD-06), contributions by
  date (INFL-02, INFL-11), the custodian's own index for the first co-record, the public act's own date.
  Kill check: the filer's base rate (it does this on this cadence anyway), or the order inverts. Runs as
  code: every dated event for each entity in a story against the story's dated acts, flagged within a
  window. The clock also runs on a court's calendar. In
  the Basel Institute's Hout Bay account the trusts were rebuilt in 2012, after an appeal court ruled
  that restitution could be ordered and before any order was made, and the protector resigned on 22
  March 2013, eleven days after the prosecutor sought a restraint and three days before the court
  granted it (docket dates, LEGAL-01; widened 2026-12-14).
- **The burst.** A filer's cadence breaks: a run of gazette notices in one window; two nonprofits
  incorporated on consecutive days; two firms formed in an operator's circle within twelve months; an
  obligation in one month larger than any on the account's books. The burst's first date is the lead. Record: registry event
  histories (CORP-05, XBRD-06), SF133 monthly lines (GOVM-12), filings per period (INFL-01, INFL-03).
  Kill check: an administrative cause (a law change, a fiscal year-end, a renewal season, a revaluation
  season). Kin to the slip, which is a break in content; this is a break in cadence. Runs as code: events
  per period against the filer's own history.
- **The dollar-exact step.** Two books that agree to the dollar and the month: a June collection on
  one account against a June payment of the same amount from another agency's account; a payer's
  obligations stepping by a receiver's tranche in the month it arrived; the two
  halves of a stacked gift. The exact match is the attribution, carried as Inferred; a near match is a
  lead with its gap named; the unmatched residual ships as a figure. Record: SF133 monthly cumulatives and
  File B by object class on both sides (GOVM-12, GOVM-01), contribution exports by date (INFL-02,
  INFL-11). Kill check: round amounts match by chance (one agency sweep returned 109 and 87 unrelated
  hits), so the match must be non-round and in the month, and a second pairing is wanted before the
  payer is named. Runs as code: diff the monthly cumulatives on both sides and match the steps.
- **The declared split.** A governing document says how money divides, and the division is looked for in a
  ledger its author does not keep. In ProPublica's investigation of a crypto venture (December 22, 2026), the
  venture's own paper divided its net revenue into two fixed shares, and a sworn disclosure divided one of those
  shares again, so one holder's part of any payout was known before a ledger was opened. On the ledger, one
  wallet paid six others at the same moment in almost exactly those proportions, and two payouts to one of them
  summed, to the dollar, to a line of that disclosure. The shape gives two tests. The ratio
  signature, several transfers from one source at one time in the document's proportions, finds the payouts
  with no name in hand. The derived figure, the document's share of the ledger's sum equal to a line in a
  sworn filing, ties them to the filer. A filing can carry the share in its own figures: two of its lines
  can each be the document's share of a round sum. Every non-round figure in a sworn filing is a search term in
  the payer's ledger. The same shape off the chain: a FARA exhibit's fee terms against the registrant's reported receipts (INFL-01); an
  operating agreement or offering exhibit against the distributions a filer reports (CORP-01); a syndicate's
  stated shares against each lender's own notice. Record: the governing document at its author's own page;
  the sworn filing (OFFL-01); the ledger (CHAIN-02, or the payer's books). Kill check: halves, thirds and
  tenths divide money by chance, so the signature wants a share that is not a round fraction or three shares
  held at once, and it runs over every outflow of the source in the window, stating the tolerance, the count
  that fit and the count that did not. A derived figure built from chosen payouts states how many receipts
  the address had and which of them the sum leaves out. A match to the dollar needs a unit with no
  price (a stablecoin, a dollar ledger); a priced asset matches within the day's range and is a lead with its
  gap named. The match attributes the receipt, carried as Inferred. Who holds the address is a separate claim
  (`docs/sources/ONCHAIN_README.md`, R1), and why the payer paid is a third. Runs by hand, in four page reads
  once the filing is held.
- **The account that outgrows its appropriation.** A budget account whose resources run far beyond
  what Congress gave it, fed by reimbursements, gifts or offsetting collections: in one case more than a hundred
  times its appropriation.
  Rank every account by collections over appropriation; the outliers are the leads and the apportionment's
  funds-provided-by field is the first record on each. Record: the SF133's collection lines against its
  appropriation line (GOVM-12), the apportionment files, USAspending for the account the feed omits
  (GOVM-01). Kill check: a revolving or working-capital fund built to run on collections, a
  supplemental the account was opened for, or a payer written into the account's own appropriation
  language (fees, a trust fund, power customers), which the first cycle
  showed to be most of the general-fund rows; credit-reform financing and capital-reserve accounts are
  design, and an appropriation line that misses funding arriving by transfer or contract authority
  makes the ratio an artifact (read what else fed the account before any row is a lead). Kin to the
  peer-relative anomaly; the ratio across the population is the new thing. Runs as code over every account in an SF133 cycle:
  `python3 -m wt.sources.omb.sf133_ratio --xlsx <volumes> --out work/sf133_ratio/<job> --expect <account>`,
  and the whole cycle from the portal as one command, `py -3.13 -m wt.sources.omb.run_sf133
  --pull --fy 2026 --out ... --held ... --expect <account>`
  (`docs/sources/OMB-SF133_README.md`).
- **The busy zero.** An entity whose observable activity outruns what it reports: a registration
  platform at zero revenue and zero assets on a 990-N, behind hundreds of event pages. The
  reverse holds too, a filer with revenue and no footprint. Record: the IRS record's filing code,
  revenue, assets, ruling date and care-of address (INFL-04), the entity's own site and its archive
  (NET-01), awards (GOVM-01), the state registry (CORP-05). Kill check: the activity is booked by a
  sister entity that files (the operating company behind the nonprofit's brand), or the figures lag a
  fiscal year.
- **The pivot.** Public counterparties fall away while new private ones form in the operator's circle:
  cancelled extensions and "no records" answers; a site live after years parked; new
  firms formed by members of the operator's holding company, the customer classes its site markets to. The date order is the trend,
  and nothing in it shows a data flow. Record: agendas and cancellations at the public bodies, registry
  formations by the same principals (CORP-05), the archive (NET-01), the licensing roster. Kill check:
  the private ventures predate the contraction, or no record ties them beyond common membership.
- **Two totals, two measures.** One agency's pages give two totals for one stream (a flat schedule and
  an escalated one); three measures of one project's spending (approved, obligated, and spent or
  committed); a memo's figure against a re-derived one. Define each
  measure, reconcile what reconciles, and carry the one that will not as the lead, never as an error until
  a record says so. Record: the instrument's own schedule (compute the sums), the SF133 line, the
  official's release and the press figure, each dated. Kill check: the figures reconcile once each is
  defined. A loss figure moves the same way. In the Basel
  Institute's Hout Bay account the calculated loss rose tenfold after the South African government
  intervened, and in its Serwamba account the prosecution claimed a whole vehicle as proceeds where the
  defence conceded only the UGX 8,000,000 of tax paid on it (widened 2026-12-14).
- **The common hand.** One person or firm recurring across records meant to be independent: the
  accountant on two reports dated the same day; counsel who notarized a conveyance and whose document
  numbers sit on the board's paperwork; the registered agent across a five-entity cluster; names recurring across the disputes of a small pilot. Count the
  recurrences; the recurrence is the finding and coordination is not. Record: the notary, agent,
  preparer and accountant fields of instruments and filings (ASSET-09, XBRD-06, CORP-05; the 990's
  preparer block, INFL-04), party lists across dockets (LEGAL-01). Kill check: the local base rate (one
  notary in the parish, one chamber accountant, one agent firm most of the state's companies use). On a vendor file the same
  count is many vendors, few hands: in the Basel Institute's Migori account sixteen companies that took
  one county's contracts from 2013 to 2017 were registered to seven family members of one proxy. Record:
  the awarding body's vendors (GOVM-01 for federal awards) against officers, agents and addresses
  (CORP-05; widened 2026-12-14).
- **The revival.** A dormant entity, body or site reactivated shortly before it is needed: an exemption
  revoked and reinstated years later; a company revoked and reinstated within a year; a domain parked
  for years and then live; a development board seated, organized and voting within six weeks. The revival date against
  the use date is the hunt. Record: registry status histories (CORP-05), the IRS auto-revocation and
  reinstatement dates (INFL-04), the archive (NET-01), the body's own organizing minutes. Kill check: the
  revival has its own cause on the record (a lapse cured on notice, a statutory re-registration), or the
  use follows it by years.

One more, added 2026-11-03 from Derek Willis's part of the IRE26 panel "How to investigate Washington from
anywhere" (June 2026). The
thirty-three above measure a filer against its median, its peers, another register or its own cadence, and none
reads a recurring report against its next edition.

- **The next edition.** A recurring report read against its own last edition. Take the two most recent, convert
  both to text, compare the numbers, the section headings and the language, and flag what was added, softened or
  removed. The removal is the lead. Derek Willis's example is the OCC's annual report to Congress on minority
  depository institutions, 20 numbered pages in the 2024 edition and 8 in 2025, with Project REACh, the advisory
  committee's section, the owner codes on the bank list and two of three appendices gone (both editions read at
  occ.gov, 2026-11-03). Kin to the slip, which reads one filing against the filer's median, and to the pivot,
  which dates counterparties falling away; here the baseline is the filer's own previous edition. Record: 278e
  report pairs (nominee to first annual, annual to annual) with the 278-T reports between them (OFFL-01), LD-2
  lobbyists and issue codes by quarter (INFL-03), FARA supplemental statements and their foreign principals
  (INFL-01), the subsidiaries in a 10-K's Exhibit 21 (CORP-01). Kill check: a transaction report or amendment
  explains the change, the item fell below a reporting threshold or moved to another schedule, or the form itself
  changed. On a 278e the transaction record runs past the 278-T, since the next annual's Part 7 and the ethics
  agreement's compliance certification both count, and the certification has a box for a divestiture that needed
  no 278-T. First hunt: an asset on one 278e and
  gone from the next with none of those records, which tests the completed divestiture that asset held while
  deciding takes as its kill check. It waits on OFFL-01's parser.

Five more, added 2026-12-14 from the Basel Institute on Governance's asset recovery material: fourteen case
studies, Andrew Dornbierer's *Illicit Enrichment* (2021) and its Annex II on source and application of funds
analysis. The case studies are the Institute's accounts of court proceedings
and are [Secondary]: each example below is what the Institute reports, and a claim about a case goes to its
judgment. The investigators in those cases had bank records and compulsory process. A job here has registers
and disclosures, so each entry is written for the public side of the shape. Five entries above were widened
instead of duplicated (the undisclosed version; the facilitator as the subject; the interval; two totals, two
measures; the common hand).

- **Wealth against known income.** What a person acquired or spent in a set period, against the lawful income
  the records show for the same period. Annex II's sum is applications less known lawful sources, and a positive
  remainder is money from a source no record names; the book quotes a Ugandan judge calling it "an offence of
  mathematical calculation" (Uganda v B.D Wandera). The Kazinda court counted a hotel suite rented for over six
  months, three plots of land and four vehicles against a principal accountant's known income, and Kenya's
  commission ran the sum on a Treasury accountant for 2002 to 2007, the years the contracts in question were
  approved and paid. From public records the sum is one-sided. Registers put a floor under the applications (the
  price on a deed where the state records one, a registered aircraft, a company formed) and a disclosure puts a
  ceiling on the sources (a 278e reports most values in ranges; take the top of each). An
  open-ended band ("Over $1,000,000", "Over $50,000,000") has no top, so a disclosure that carries one gives
  no ceiling until another record bounds it, and the sum does not run. A floor above a ceiling
  is the lead, and it is a question to put to the person, never a finding about where the money came from.
  Annex II's rules carry over. Start the period on a day the holdings are known, such as a nominee report. A
  role with more opportunity, a large loan, a major purchase and unusual travel mark where a period opens. A
  cash withdrawal is not spending, and a transfer between a person's own accounts is neither side of the sum. A
  spouse's income is a source, and a purchase in a relative's name is an application. A negative remainder
  means applications are missing, and clears no one. Record: the official's disclosures for sources and opening
  holdings (OFFL-01, OFFL-07); deeds and mortgages (ASSET-09, ASSET-12), aircraft and vessels (ASSET-01,
  ASSET-06) and company formations (CORP-05) for applications. Kill check: a lawful source the records in hand
  do not show (a spouse's income, savings from before the period, a documented loan, an inheritance, an asset
  sold); a gap too small to carry (the annex says to proceed only where the disproportion is significant); a
  period drawn to produce the gap. (BASEL: Annex II; Kazinda; Anglo Leasing; Kiamba; Madagascar.)
- **The name on the title.** An asset registered to a relative, an associate, a company or a charity while
  another person pays for it, uses it and keeps its papers. In the Kazinda case a Mercedes was registered to a
  monk who was a family friend, and three plots were transferred as a gift to a monks' group whose witnesses
  said it did not own them and whose annual meeting reports did not show them, while the donor kept possession
  and the land titles. A sale agreement in the Serwamba case named the buyer's girlfriend's mother. A Pakistani
  court the book cites (Muhammad Yaqub v The State) attributed land in a brother's name to the accused because
  he paid the price in person, and land in his wife's name because she had no income of her own. The tests are
  the hunt: who paid; who occupies, drives or manages the asset; who holds its papers; whether the named owner
  has means of its own; whether the named owner's books carry it; whether the named owner defends it when it is
  challenged. Record: the deed and the address the tax bill goes to (ASSET-09, ASSET-12); aircraft and vessel
  registrations (ASSET-01, ASSET-06); the named company's officers and filings (CORP-05); a charity's return
  and its noncash gifts (INFL-04); the official's own disclosure, which covers a spouse's and dependent
  children's holdings (OFFL-01). Kill check: the named owner has income that covers the purchase, or carries
  the asset on its books and uses it. Each test met is evidence of who benefits. None is merge evidence, and
  the named owner stays its own node. (BASEL: Kazinda; Serwamba; Anglo Leasing; Indonesia; Migori; the book,
  pages 112 to 113.)
- **The power of disposal.** The person who can move an asset is named in a different document from the person
  who owns it. In the Hout Bay case the defendant was no beneficiary of the Nevis trusts that came to own a
  company holding about USD 23.3 million in a Jersey account. He was their protector, with wide powers to
  remove trustees and add beneficiaries, and he could have been added as a beneficiary at any stage. In the
  Shining Path case a Swiss account could not be tied to a crime by its origin, and Peru's case rested on its
  destination: the holder had granted the organisation's leadership an unlimited power of disposal over it. Ask
  of any structure who may appoint, remove, sign or direct, and read the instrument that says so. Record:
  powers of attorney and trust certificates recorded beside deeds (ASSET-09); the signer, manager and organizer
  fields of registry filings (CORP-05); trust instruments and account papers filed as exhibits (LEGAL-01). Kill
  check: the power is ministerial (a closing agent's power for one transaction), or nothing shows the holder
  could benefit. A power shows capacity and its use is a separate record: the Institute's account says it was
  never proven that the organisation had accessed the account. (BASEL: Hout Bay; Shining Path.)
- **The loan with no need.** A loan taken when the borrower has no evident use for it and repaid from money
  with no visible source, so that what the borrower holds afterwards traces to a bank. In the Indonesian timber
  case the defendant borrowed in 2020 with no specific need for a loan, mixed the proceeds of his log trade
  with the borrowed money and used those proceeds to pay the loan back. On the public record the shape is a
  mortgage or lien that appears on an asset bought outright and is satisfied early, or a liability that enters
  one disclosure and is gone from the next with no income reported that could retire it. Record: the mortgage
  and its satisfaction by date (ASSET-09), UCC financing statements and their terminations (CORP-07, XBRD-50),
  the liabilities part of a 278e across two editions (OFFL-01). Kill check: the loan financed a dated purchase
  or a refinancing, or the payoff matches a sale, a bonus or a distribution the disclosure reports. A loan from
  a relative or a related company is the name on the title read from the lender's side. (BASEL: Indonesia.)
- **The claim nobody defends.** When an asset is seized or challenged, who steps forward to claim it and who
  does not. In the Anglo Leasing case the relatives and companies named on the properties made no significant
  effort to defend their ownership, and the Institute's account says this helped convince the judge who the
  owner was. In Jersey the shelf company Windward Trading pleaded guilty to laundering and did not contest
  confiscation of about GBP 3.6 million. In the United States the record holds the same test as a filing: in a civil
  forfeiture case a person claiming an interest in the seized property files a claim asserting that interest
  (18 U.S.C. 983(a)(4)(A), 2023 edition, read at govinfo.gov on 2026-12-14), so the docket carries either a
  named person's statement of what they own or a default. Record: forfeiture dockets against property, with
  their claims, answers and default judgments (LEGAL-01). Kill check: the docket shows why no claim came (a
  settlement, a claimant abroad who would not come before the court, a sum smaller than the cost of counsel).
  A filed claim is the claimant's assertion until a court rules on it. (BASEL: Anglo Leasing; Windward
  Trading.)

Two more, added 2026-12-15, from [Cardinal](https://cardinal.readthedocs.io/), the Open Contracting Partnership's
library of red flags for contract data. Cardinal documents eleven; the nine left out need records no catalogue row
reaches yet, most of them the losing bids. The field mapping is `docs/Procurement_Crosswalk.md`.

- **The single bid.** A contract opened to competition that drew one offer. Record: extent competed and the number
  of offers on the award (GOVM-01). Kill check: the award was never open to competition; an order carries its
  parent contract's competition fields, so read the level where the competition took place; or one offer is
  normal for that product, agency and year, which needs the base rate. A hit is a lead and says nothing about why
  the others stayed away. Runs as code. (From the Open Contracting Partnership's Cardinal library, R018; not yet
  used on a case here.)
- **The supplier out of its line.** A company wins work its own record gives no sign it can do, or sells things
  that do not belong together. List its awards by what was bought, in the award's own words, and set them beside
  what the company says it does. Ask three things of each award that stands apart: had it done this before; who
  there could do it; did the line appear on its site or registration only around the award? Record: award
  descriptions with product and industry codes (GOVM-01), the registration (GOVM-02), formation date and stated
  purpose (CORP-05), the archived site (NET-01). Kill check: it is a reseller, distributor, holding company or
  large prime, where breadth is the business; a subcontractor, partner or acquired firm does the work; the code
  is a miscoding the description corrects; or the awards sit under another firm of the same name. Quote the
  awards and the company's own words; the mismatch is a lead and the reason for it is not in these records.
  (From Cardinal's R048, which counts product categories against other suppliers; read here as a judgement on
  one supplier. Not yet used on a case here.)

## The connections pass

What a running job does with a hypothesis, between the scoping plan and the judge's read. The scoping
skill frames the question before the job exists and the editorial judge tests the draft after it; this
is the step in the middle, and `tools/loops/paste_prompt.py` prints its five lines on every job prompt.
A job that states how people, firms or money connect, or drafts anything a partner reads, runs it.

**1. Hypotheses first.** Each one is a claim with a subject, a verb, an object and a window, written
with the record that would kill it. Look for the killing record before the confirming one. A job
carries more than one: the leading account, the strongest innocent account (the boring explanation),
and any account the partner's own reporting raises. A subject with no theory yet gets the map first
(the scoping skill's "A broad assignment") and its hypotheses from the map.

**2. Read what is held before fetching.** In this order, because each is cheaper than the next:

- The thread's open rows, with the stops, questions and next records the last report left.
- Canon, by identifier and never by name alone: `python3 -m wt.sqlite_export.build`, then SQL or
  full-text search through the read-only handle, or the canon MCP server. Query both edge files.
- Every live screen in `inputs/screens/screens.csv`, run against the current canon
  (`python3 -m wt.screens.run <name>`), and the lead ledger's standing rows for the subject
  (`python3 -m wt.leads.ledger --state`). A lead the editor suppressed is not surfaced again without
  a new record.
- The job's own held records, read by their page map (`tools/page_map.py`), and the search record of
  every earlier job on the thread before any absence is stated.
- The catalogue rows for the subject's jurisdictions and record types
  (`docs/sources/Data_Catalogue.md`): each row not yet read for this subject is a named gap, and a
  `tested-client` row is run before a `candidate` row is opened. A record that names a wallet address
  brings in group CHAIN and `docs/sources/ONCHAIN_README.md`; a name in a non-Latin register is
  searched in its own script (`wt/sources/_base/fold.py`); prior coverage runs through the web search
  connectors (NET-02) and the outlets' own archives, never Media Cloud (NET-19), which is on demand for the kinds of
  reporting a subject has drawn and as a fallback archive (rescoped 2026-11-11).

**3. Look for three things and name each one found.**

- **Links.** One identifier in two record sets that were made independently: a registration number,
  an address, a registered agent, an officer, a notary, a phone, counsel, an aircraft, a funder
  upstream of two wallets. The link is the identifier; a shared name is a lead until the
  entity-resolution procedure settles it, and a shared address or agent is weighed against how many
  others share it.
- **Trends.** A count, an amount or a ratio by period, with the baseline named: the filer's own
  history, its peers, or the population. The interval, the burst, the dollar-exact step and the
  account that outgrows its appropriation above are trend shapes. A trend states its denominators
  and the period it does not cover.
- **Anomalies.** A record unlike its neighbours, a break in a series, a date inside a statutory
  window, a form that should exist and does not. The slip, the next edition, the busy zero, the revival and
  the undisclosed version above are anomaly shapes. An absence is tested on a case that must be found
  before it is read as an anomaly.

Then run the pattern library over the result: for each shape whose records are in hand, the hunt and
its kill check. `python3 -m wt.patterns.registry --applicable <catalogue ids>` lists those shapes from
the catalogue rows the job has read, with the rows each shape still wants, and `--asked` prints them as
the block FINDINGS fills in: found, with the record; none; or not asked, and why. Run it again when a new
record class lands. Spend a tenth to a fifth of the run here, off the leading hypothesis.

**4. Gate each candidate.** The four surfacing gates of the scoping skill's first-pass checks
(template collapse, the actor test, the boring explanation first, one bounded prior-coverage search)
run before a candidate costs attention. A survivor goes one of two ways. If its records carry it, it
is stated in the draft at the strength they support, with its label. If they do not, it is surfaced
to the lead ledger (`python3 -m wt.leads.ledger --add surface ...`) with its claim, its probe and its
boring explanation; an agent surfaces and suppresses, and promotion is the editor's.

**5. Keep the table.** The job's FINDINGS section carries one row per hypothesis:

| Hypothesis | Kill check | Records read | Outcome |
|---|---|---|---|
| subject, verb, object, window | the record that would end it | what was read, with the catalogue row or the held file | held at its tier; killed, by which record; or open, with the next record and its custodian |

A killed hypothesis stays in the table with the record that killed it, so the next job on the thread
does not chase it again and a later record can lift a wrong kill. An open one becomes a row on the desk's
thread list when the report ships. In the deliverable, a connection is stated
at the strength the records support and no lower; a trend carries its baseline; an anomaly
carries the innocent account it was tested against; and what was ruled out is said in "What not to
conclude".

What this misses: it reads what the house holds, so a subject outside canon and the catalogue gets
a thin pass and the table should say so. The screens are six, and eleven of the thirty-four shapes
have a hunt in code (the index at the head of the library says which); the rest are hunted by hand. Nothing here merges two nodes or writes canon; those keep their own gates.

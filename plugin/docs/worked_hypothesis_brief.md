# A worked hypothesis brief: the Harbor Street case

The case and every name in it are invented ([demo/CASE.md](https://github.com/latentrace/financial-osint/blob/main/demo/CASE.md)). This is the `lt-investigation-scoping` skill's output on that case, three times. One hypothesis stands, one stays open, and the records kill one, which stays in. "We" is whoever runs the brief. The ids are rows in `demo/data/`, so every id below can be checked against the graph.

An atom is one fact one record can settle. The tiers run lead, tentative, corroborated, ground_truth. An inferred edge stops at corroborated however strong its records are. ground_truth means a primary record held and a confidence at or above 0.69. It says what a fact rests on, and nobody vouches for it by using the word.

**The assignment.** A newsroom asks whether the chair of the Northmarch Harbor Commission had a stake in the company that won the Harbor Street concession, which the authority's notice values at $412,000,000 over thirty years (E90035, S90007), and whether money or contact shaped the vote. It holds the public minutes and the notice of award. This run can add the chain between the chair and the company, and say what the records do not show.

## Hypothesis 1: the chair held an interest in the winner and voted without recusing

Avery Lindqvist (P90001) held a financial interest in Skerrowmere Terminals LLC (O90003), through Quillmere Capital Partners II LP (O90101), on 12 March 2024, and voted that day (O90091) on Skerrowmere's concession (D90001) without recusing.

**Verdict: Stands**, with atom 3 open, atom 4 unasked and atom 2 undated. The chair held an interest in the fund that held the winning bidder at its statement of 31 December 2023, voted aye on a four to three count that would have been three to three without that vote, and signed the agreement on 2 April 2024 (E90010). The minutes record no recusal. No row shows a payment from Skerrowmere to Lindqvist, so the records do not show that the chair profited from the award.

**KILL CONDITION (look here first).** A recusal in the minutes of 12 March 2024 (S90006). One document, and it ends the hypothesis if it says so. The next kills are a statement of interests that omits the fund, or a fund record showing Skerrowmere sold before the vote.

**LINK KINDS.** The hypothesis needs a holding that runs from the chair to the winner, and a vote. An allegation is not a holding, and a spouse's bond is not the chair's.

| Hypothesis | Link kind | Satisfies or rules out | Record field that carries it | Verb | FtM edge |
|---|---|---|---|---|---|
| 1 | An interest in a fund | Satisfies, with the row below | The holdings line of the statement of interests (S90002) | HOLDS_INTEREST_IN | Ownership |
| 1 | A company in that fund's portfolio | Satisfies, with the row above | The company line of the portfolio statement (S90012) | PORTFOLIO_COMPANY_OF | Ownership |
| 1 | A vote on the award | Satisfies | The roll call in the minutes (S90006) | PARTICIPATED_IN | Event |
| 1 | An alleged conflict | Rules out, since a letter that alleges a conflict states no holding | The commissioner's letter (S90021) | HAS_CONFLICT_WITH | UnknownLink |
| 1 | A holding in the spouse's name | Rules out as the chair's own | The spouse's schedule in the statement of interests (S90002) | SPOUSE_HOLDS_ASSET | Ownership |

**WHAT WE ALREADY HOLD.** The minutes record an aye and no recusal, so the first kill failed, and `E90007` is ground_truth. The statement of interests (S90002) lists the limited-partner interest in a band of $250,001 to $500,000, and `E90004` is ground_truth. The portfolio statement (S90012) lists Skerrowmere since June 2022, and `E90040` is ground_truth. No record says the chair holds an interest in Skerrowmere itself, so the reading of the two records is an inferred edge, and `E90008` stops at corroborated. The same statement lists shares of the losing bidder (E90103, a lead) and, under the spouse's holdings, a bond of Ashgrove Kiln Group Ltd (E90017), the parent of the subcontractor the award names (E90047). Those cut in more than one direction, and the parent and the subsidiary stay apart.

**ATOMS, RECORDS, ATTAINABLE TIER**

| # | Atom | Record | FtM property | Ceiling | Role | State |
|---|---|---|---|---|---|---|
| 1 | Did the chair recuse on 12 March 2024? | Minutes and roll call, S90006 | Event `involved`, with the member's role on the edge | ground_truth | Kill | Held, no recusal |
| 2 | Did the chair hold the fund interest? | Statement of interests, S90002 | Ownership `owner`, `asset`, `sharesValue` | ground_truth | Kill | Held for 2024, in a value band, in a statement dated 3 February 2025, with no purchase date in the row |
| 3 | Did the fund still hold Skerrowmere on the vote's date? | The fund's portfolio statement for 2024 and any record of a sale | Ownership `startDate`, `endDate` | ground_truth | Kill | Open, since S90012 stops at 31 December 2023. The Ledger's article of 11 March 2025 is headed "Authority hires from the winning bidder's sponsor" (S90005), which is press and gives no date of holding |
| 4 | Was it a conflict under the region's rules? | A ruling by the Office of Public Ethics (O90204) | UnknownLink `subject`, `object`, `role` | ground_truth on a ruling | Confirm | No published ruling. Commissioner Wilhelmina Aldergrove (P90010), who voted no, alleged a conflict in a letter of 20 March 2024 (S90021), and The Northmarch Ledger, a regional newspaper, reports a preliminary review (S90005) |
| 5 | Did the chair hold an interest in Skerrowmere on 12 March 2024? | S90002 and S90012 read together | Ownership `owner`, `asset`, on an inferred edge | corroborated | Confirm | Held at its cap |
| 6 | What does the chair say? | The chair's account, asked on the record | Document `date`, on a new document row | ground_truth that the chair said it, corroborated for what it reports | Confirm | Not asked. It comes last, after the records |

**SEQUENCE.** Atom 1, since one document in hand could end the thread. Atom 3, the open kill. Atom 2. Atom 4, by asking the ethics office whether a ruling exists. Atom 5 needs no retrieval. Atom 6 last.

**JOB SPEC.** The discriminating question is whether the fund held Skerrowmere on 12 March 2024. The record sought is the fund's 2024 portfolio statement, from the adviser that published the 2023 one (S90012). The adviser's Form ADV, its registration with the securities regulator, dated 28 March 2024 (S90011), sixteen days after the vote, is already held, and no row drawn from it lists Skerrowmere. Catalogue row CORP-02 is where a real one lives. Retrieval can be delegated, and the reading of two records stays with the person scoping. Stop when the sale date or the continued holding is read, or when the adviser refuses, and hand a refusal back to the newsroom. If the 2024 statement omits Skerrowmere, the chain ended some time in 2024, and only the sale date settles the vote's date.

**DISCONFIRMING DELIVERABLE.** A sale before 12 March 2024 rules out the chain on the day of the vote, and the donations and the meeting below would stand alone. A 2024 statement without Skerrowmere opens that date and does not settle it. The commissioner's allegation (`E90084` sits at corroborated) and the reported preliminary review (`E90013` sits at tentative) stay where they are either way, since neither is a ruling.

## Hypothesis 2: the chair and the adviser's chief discussed the award before the vote

Lindqvist and Bartholomew Ixworth (P90007), who founded and runs Quillmere Capital Management LP (O90133), the adviser that manages the fund, as of its Form ADV of 28 March 2024, discussed the Harbor Street award at their meeting of 20 February 2024.

**Verdict: Open.** The commission's public calendar lists the meeting three weeks before the vote and gives no agenda. Nothing in hand says what they discussed.

**KILL CONDITION (look here first).** Notes of the meeting that give other subjects and omit the award. The commission holds its side of any such record, so a records request is the first step.

**LINK KINDS.** The hypothesis turns on what was said, and the graph has no column for that. The gap is written down as a gap, so the meeting is never read as its subject.

| Hypothesis | Link kind | Satisfies or rules out | Record field that carries it | Verb | FtM edge |
|---|---|---|---|---|---|
| 2 | A meeting of the two | Satisfies only with the row below | The entry in the public calendar (S90017) | MET_WITH | UnknownLink |
| 2 | The subject of the meeting | Satisfies | Notes of the meeting, which nobody holds yet | model gap: which column holds the stated subject of a meeting | none until the gap is settled |
| 2 | Gifts to one campaign committee | Rules out, since two donors to one committee need never have spoken | The committee's itemized receipts (S90013) | DONATED_TO | Payment |
| 2 | A former post at the adviser | Rules out, since a post says who worked where and nothing of a conversation | The adviser's Form ADV (S90011) and the Ledger's article (S90005) | HELD_POSITION_AT | Employment |

**WHAT WE ALREADY HOLD.** The calendar (S90017) lists the meeting, and `E90009` is ground_truth for the meeting and says nothing of its subject. Ixworth founded the adviser and is its chief executive (E90060, E90061), and it manages the fund (E90055).

The money runs beside it. The filing of the Desrosiers for Northmarch Committee (O90206), the campaign committee of regional transport secretary Callum Desrosiers (P90005), itemizes $10,000 from Ixworth in two receipts from 30 September 2020 (E90074) and $2,500 from Lindqvist on 12 October 2020 (E90015), five months before Desrosiers named Lindqvist chair (E90006). Ixworth is a trustee of the Pennant Hollow Fund (E90079), which granted $350,000 to Pennant Hollow Policy Inc in 2023 (E90078). The Ledger reports that Policy Inc ran advertisements for the concession in February 2024 (E90081, corroborated). The Ledger's statement that the adviser gave to the fund stays a lead (E90080), since the Form 990 names no donors.

People moved too. The Ledger says Teodor Hale (P90003) ran the adviser's infrastructure team until the end of 2023 (E90063). The authority's roster of April 2025 lists Hale as director of the project finance unit (E90025), a post the row dates from January 2024. These facts sit side by side. None of them states what was said on 20 February 2024.

**ATOMS, RECORDS, ATTAINABLE TIER**

| # | Atom | Record | FtM property | Ceiling | Role | State |
|---|---|---|---|---|---|---|
| 1 | Did the meeting take place? | Public calendar, S90017 | UnknownLink `date` | ground_truth | Confirm | Held |
| 2 | What was its subject? | Notes or correspondence, by records request to the commission (O90002). Catalogue row OFFL-09 is the real kind | none yet, the model gap in the link kinds above | ground_truth on a record that states it | Kill or confirm | Open |
| 3 | Did the adviser or the fund have a part in the bid? | The bid file behind the notice of award (S90007), from the authority (O90148) | Event `involved` | ground_truth | Confirm | Open |
| 4 | What do the two say it was about? | A person's account, asked on the record | Document `date`, on a new document row | ground_truth that they said it, corroborated for what was discussed | Confirm | Last, after the records |

**SEQUENCE.** Atom 2, since it is the only record that can settle the subject. Atom 3, which changes what the meeting would mean. Atom 4 last, so the questions rest on what the records say.

**JOB SPEC.** The discriminating question is whether any record states the subject of the 20 February 2024 meeting. The record sought is the commission's file on that calendar entry. A hit gives a new document row and an edge at ground_truth on the subject. Stop when the commission answers.

**DISCONFIRMING DELIVERABLE.** Notes of the meeting that give other subjects and omit the award kill the hypothesis. A fuller calendar entry or setup correspondence giving another subject narrows it and leaves it open. An answer that no notes exist rules out the notes and leaves the meeting's subject unknown, and the deliverable says that in those words.

## Hypothesis 3: one company paid the campaign and supplied the ferries

Merrowgate Marine LLC gave $1,000 to Desrosiers's committee on 2 October 2020, then won the contract to fuel the ferries run by Skerrowmere's subsidiary (O90004) in September 2024.

**Verdict: Killed**, on the records held. Two companies share the name. The donor is a New York yacht broker (O90202), and the fuel supplier is a Delaware company (O90201). Nothing in hand links the broker to the concession.

**KILL CONDITION (look here first).** An identifier that splits the name. The extract from the Legal Entity Identifier (LEI) register (S90019) answers it in one read. Catalogue row CORP-03, GLEIF, the Global Legal Entity Identifier Foundation, is where a real one lives. A name match was never evidence that these were one company.

**LINK KINDS.** The hypothesis needs one company at both ends, the gift and the contract. A shared name does not make two register entries one company.

| Hypothesis | Link kind | Satisfies or rules out | Record field that carries it | Verb | FtM edge |
|---|---|---|---|---|---|
| 3 | A gift to the campaign | Satisfies, with the row below, on one company | The contributor and address on the receipt (S90013) | DONATED_TO | Payment |
| 3 | A contract to fuel the ferries | Satisfies, with the row above, on one company | The contract, which is unseen, and the Ledger's article (S90005) | CONTRACTED_WITH | UnknownLink |
| 3 | A shared company name | Rules out, since two entries under one name can carry two identifiers | The LEI on each entry of the register extract (S90019) | property: leiCode | none, a comparison of two node columns |

**WHAT WE ALREADY HOLD.** The extract shows two LEIs and two registered offices. The committee's receipt (S90013) gives a New York address, so the $1,000 is the broker's, and `E90075` is ground_truth. The Ledger (S90005) names the supplier, and the extract places it in Delaware. The contract itself is unseen, so `E90077` is corroborated.

**ATOMS, RECORDS, ATTAINABLE TIER**

| # | Atom | Record | FtM property | Ceiling | Role | State |
|---|---|---|---|---|---|---|
| 1 | Are the two names one company? | LEI extract, S90019 | Organization `leiCode` | ground_truth | Kill | Held, two LEIs |
| 2 | Which one gave the $1,000? | The receipt's address in S90013 | Payment `payer`, `amountUsd`, `date` | ground_truth | Kill | Held, New York, the broker |
| 3 | Which one holds the fuel contract? | S90005 with S90019, and the contract if it can be had | UnknownLink `subject`, `object`, `role` | corroborated, ground_truth with the contract | Confirm | Held at corroborated |

**SEQUENCE.** Atom 1, one read that splits the name. Atom 2, one line in a filing already held. Stop there. Atom 3 stays at corroborated, and the hypothesis revives only if the contract names the broker.

**JOB SPEC.** None remains unless the contract surfaces. The two records stay two nodes, one row for each company in the graph, and they never merge.

**DISCONFIRMING DELIVERABLE.** The kill line, kept so nobody chases this again, is that the $1,000 donor and the fuel supplier are two companies with two LEIs, and no record connects the broker to the concession. A reader who searches the name and finds both needs this line most.

## The three hypotheses as questions

`inputs/questions/harbor-street.csv` holds the three hypotheses as questions. Each row names the query that answers it and the link kinds it needs, in the words of the tables above. `inputs/questions/harbor-street-sets.csv` lists the companies the queries read, in three sets: the winner, its sponsor and the campaign committee. This command runs them on the demo graph and writes nothing.

```
python3 tools/questions.py run --investigation harbor-street --canon demo/data --format md
```

| id | verdict | detail |
|---|---|---|
| H1 | answers: 2 rows | 1 holder across sets campaign, sponsor, winner; rows: P90001 sponsor O90101 HOLDS_INTEREST_IN E90004; P90001 winner O90003 HOLDS_INTEREST_IN E90008 |
| H2 | cannot answer: missing property (the subject of the meeting) | summary is a column of no canon file the runner reads (deals_v2.csv, documents_v2.csv, edges_v2.csv, edges_v2_leaf.csv, nodes_v2.csv) |
| H3 | answers: 0 rows | 0 holders across sets campaign, sponsor, winner |

H1 returns the two holdings: the chair's interest in the fund and the inferred interest in the winner. The query reads neither the vote nor the date of the holding, so the brief's verdict still rests on atoms 1 and 3. H2 stops at the model gap its link kinds name. The graph holds the meeting, and no column holds what was said in it. H3 returns nothing, and that is the kill. No one company node is the source of both a gift to the committee and a contract with the winner. The donor and the supplier are two nodes, and the query does not join them on a name.

A runner's verdict says what the graph can answer today. It is not the brief's verdict, which a person writes after reading the records.

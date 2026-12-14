# The Harbor Street Case

The Harbor Street case is entirely fictional. Every name, number and event is invented. That includes every person, organization, location, financial transaction, government filing and court decision. Any resemblance to actual people or organizations is coincidental.

The dataset uses intentionally fictitious identifiers: LEIs beginning with `DEMO00GRAPH`, CIKs beginning with `99`, and EINs beginning with six zeros. All URLs use `example.org`. None of these records makes a claim about a real person or organization.

The following narrative explains the relationships and events recorded in the five CSV files in `demo/data/`. The toolkit uses this fictional case throughout its examples, evaluations and tests. Avery Lindqvist (`P90001`) serves as the starting point for generating dossiers and exporting records.

## The story

### A new commission chair

The Northmarch Regional Authority (O90148) owns the harbor at Northmarch. Its Harbor Commission (O90002) awards concessions to companies that operate the harbor's terminals.

In March 2021, regional transport secretary Callum Desrosiers (P90005) appointed Avery Lindqvist (P90001) to chair the commission. The regional council confirmed the appointment in a recorded vote (E90006, E90002, S90001).

Lindqvist is a marine engineer. According to the statement of financial interests, Lindqvist wholly owns Lindqvist Marine Engineering LLC (O90001) and stepped back from the firm on 31 March 2021 (E90003, E90018). A trade publication reports that Lindqvist founded the company in 2009 (E90001, S90004).

Five months before the appointment, Lindqvist contributed $2,500 to Desrosiers' campaign committee (E90015, S90013). The same campaign finance filing records two contributions totaling $10,000 from Bartholomew Ixworth (P90007), beginning on 30 September 2020. Ixworth is the founder and chief executive of Quillmere Capital Management LP (O90133), an investment adviser (E90074, E90060, E90061).

### A financial connection

Lindqvist's statement of financial interests (S90002) discloses an investment worth between $250,001 and $500,000 in Quillmere Capital Partners II LP (O90101). Lindqvist is a limited partner in the fund, which Quillmere Capital Management manages (E90004, E90055).

According to the fund's portfolio statement (S90012), Skerrowmere Terminals LLC (O90003) has been one of its investments since June 2022 (E90040).

Together, these records suggest that Lindqvist has an indirect financial interest in Skerrowmere. Neither document explicitly establishes that relationship. The toolkit therefore records the relationship as an inference and classifies it as **corroborated**, the highest tier an inference can receive (E90008).

### The Harbor Street concession

On 12 March 2024, the commission voted four to three to award Skerrowmere a thirty-year concession to operate the Harbor Street ferry terminal (O90091, S90006).

The official minutes show that Lindqvist voted in favor of the award. They contain no record of a recusal (E90007). Without Lindqvist's vote, the result would have been a three-to-three tie.

Three weeks before the vote, Lindqvist met with Ixworth, according to the commission's public calendar. The calendar does not specify what they discussed (E90009, S90017).

Commissioner Wilhelmina Aldergrove (P90010) voted against the award. Eight days later, Aldergrove wrote to the Northmarch Office of Public Ethics (O90204), alleging a conflict of interest (E90014, E90084, S90021).

Aldergrove's letter is the only record that explicitly alleges a conflict of interest. The ethics office has not published a ruling. The Northmarch Ledger (O90205) reports that the office began a preliminary review. Because only one article supports that claim, the toolkit classifies it as **tentative** (E90013, S90005).

### The agreement, lawsuit and financing

The regional authority published a notice valuing the concession at $412 million (E90035, D90001, S90007). Lindqvist signed the agreement on 2 April 2024 (E90010, S90008).

In May, the losing bidder, Harrow Mills Corp (O90138), filed a lawsuit and named Lindqvist in its complaint (O90092, E90012, S90009).

The court dismissed the lawsuit for lack of standing in February 2025. It did not rule on the merits of the concession award (E90072, S90010).

A financing statement filed in July 2024 names Skerrowmere as the debtor and Dunmore Quay Loan Fund III LP (O90122) as the secured party (E90043, S90018).

The filing does not disclose the value of the financing. The reported $140 million senior loan comes solely from the Ledger's reporting (E90045, D90002).

### Movement between the private and public sectors

Several former Quillmere executives reportedly moved into government roles.

According to the Ledger, Teodor Hale (P90003) led Quillmere's infrastructure team until the end of 2023 (E90063). The regional authority's April 2025 roster identifies Hale as director of its project finance unit (E90025, S90003).

The Ledger also reports that Marisol Okafor (P90002) left Quillmere in May 2024, where Okafor had served as a managing director (E90062). The newspaper identifies Okafor as deputy director of the concessions office, although the authority's roster does not list that position (E90026).

Ines Varga (P90004) is another former Quillmere managing director, according to the Ledger (E90064). No record confirms that Varga holds a government position.

### What the evidence establishes

Lindqvist disclosed an investment in a fund that holds the company that won the Harbor Street concession. Lindqvist met with the fund adviser's chief executive three weeks before the award, cast the deciding vote and signed the $412 million agreement.

These records establish a sequence of events and a set of financial and professional relationships. They do not establish what Lindqvist and Ixworth discussed, whether Lindqvist received a payment from Skerrowmere or whether a conflict of interest occurred.

## The people and organizations

### People

| ID | Name | Role |
|---|---|---|
| P90001 | Avery Lindqvist | Harbor Commission chair and the starting point for this investigation. |
| P90002 | Marisol Okafor | Former Quillmere managing director who reportedly joined the concessions office. |
| P90003 | Teodor Hale | Director of the project finance unit. Former head of infrastructure at Quillmere, according to the Ledger. Has two past foreign-agent registrations. |
| P90004 | Ines Varga | Former Quillmere managing director, according to the Ledger. No confirmed government role. |
| P90005 | Callum Desrosiers | Regional transport secretary who appointed Lindqvist. |
| P90007 | Bartholomew Ixworth | Founder and chief executive of Quillmere Capital Management. Trustee of the Pennant Hollow Fund. |
| P90008 | Perpetua Quennell | Legal counsel for the losing bidder. |
| P90009 | Odalys Penhaligon | Executive director of the regional authority. |
| P90010 | Wilhelmina Aldergrove | Commissioner who opposed the concession and submitted a letter to the ethics office. |
| P90012 | Tobias Wrenfield | Director of both the Ashgrove parent company and its subsidiary. |
| P90013 | Sunniva Lindqvist | Lindqvist's spouse, identified in the statement of financial interests. |

### Government and public institutions

| ID | Organization | Role |
|---|---|---|
| O90148 | Northmarch Regional Authority | Public owner of the harbor. |
| O90002 | Northmarch Harbor Commission | Government body responsible for awarding concessions. |
| O90150 | Eastvale Provincial Government | Government across the strait and a party to the ferry protocol (E90030, S90023). |
| O90203 | Northmarch Superior Court | Court that heard the challenge to the concession. |
| O90204 | Northmarch Office of Public Ethics | Office responsible for maintaining statements of financial interests. |

### Companies, funds and other organizations

| ID | Organization | Role |
|---|---|---|
| O90001 | Lindqvist Marine Engineering LLC | Engineering firm owned by Lindqvist. |
| O90003, O90004 | Skerrowmere Terminals LLC; Skerrowmere Ferry Operations Inc | Concession holder and its operating subsidiary. |
| O90133, O90132 | Quillmere Capital Management LP; Quillmere Capital Management, L.P. | Investment adviser and a superseded record of the same organization. |
| O90101, O90102 | Quillmere Capital Partners II LP; Quillmere Capital Partners III LP | Fund in which Lindqvist holds an interest and its successor fund. |
| O90168, O90169 | Quillmere GP LP; Quillmere GP LLC | General partner and the entity that serves as its general partner. |
| O90124, O90125 | Ashgrove Kiln Group Ltd; Ashgrove Kiln Services Ltd | Parent company and the subsidiary named in the subcontract award. |
| O90154, O90155 | Ashgrove Kiln Investors LP; Ashgrove Kiln Investors LLC | Two records with similar names and different legal structures. Neither has a unique identifier. |
| O90138, O90139 | Harrow Mills Corp; HARROW MILLS CORP /DE/ | Losing bidder and a second record containing the same CIK. |
| O90122, O90123 | Dunmore Quay Loan Fund III LP; Dunmore Quay Loan Fund IV LP | Secured party and a participant in a note associated with the same filing. |
| O90201, O90202 | Merrowgate Marine LLC; Merrowgate Marine LLC | Two distinct companies: a Delaware fuel supplier and a New York yacht broker. |
| O90156, O90157 | Pennant Hollow Policy Inc; Pennant Hollow Fund | Nonprofit that reportedly ran advertisements, according to the Ledger, and the nonprofit that funded it. |
| O90206, O90207 | Desrosiers for Northmarch Committee; Wraxall Thorne LLP | Desrosiers' campaign committee and the law firm representing the losing bidder. |

### Positions, accounts and financial instruments

| ID | Record type | Description |
|---|---|---|
| O90021–O90024 | Four government positions | Commission chair, project finance director, deputy director of concessions and executive director. |
| O90031, O90033 | Two investment accounts | Lindqvist Household Investment Account and Lindqvist Household Managed Portfolio Account, both identified in the statement of financial interests. |
| O90032, O90034–O90038 | Six financial instruments | A harbor bond, Harrow Mills stock, fund units, an Ashgrove bond, a Skerrowmere note and units in a loan fund. |

## What the example demonstrates

The Harbor Street dataset illustrates how the toolkit handles common challenges in investigative research. These include distinguishing organizations with similar names, tracing indirect financial relationships, evaluating sources and preserving uncertainty when the available evidence is incomplete.

### Identifying people and organizations

| Scenario | Records | Expected behavior |
|---|---|---|
| Distinguishing a parent company from its subsidiary | O90124, O90125, E90047, E90048, E90049 | The official award names the subsidiary, establishing the relationship at ground truth. A news headline attributes the award to the parent company, but that claim remains a lead (S90007, S90016). The companies have separate LEIs and remain distinct. |
| Identical company names with different identifiers | O90201, O90202, E90075, E90077, S90019 | Two companies share the name Merrowgate Marine LLC but have different LEIs. The yacht broker made the $1,000 donation. The fuel supplier received the fuel contract. The toolkit keeps their records separate. |
| Potential duplicate records with a shared identifier | O90138, O90139 | Both records contain the same CIK and carry the label `POSSIBLE_DUPLICATE`. A human researcher must review them before merging the records. |
| Similar company names with different legal structures | O90154, O90155, E90050, E90051 | One source identifies Ashgrove Kiln Investors as an LP, while another identifies it as an LLC. Neither provides a unique identifier. The toolkit retains both records until a filing establishes whether they represent the same organization. |
| Superseded records | O90132, O90133, E90065 | Two sources use slightly different punctuation for the same investment adviser's name. The superseded record points to the retained record. Only the relationship that redirects researchers to the retained record remains connected to the superseded record. |

### Representing relationships and events

| Scenario | Records | Expected behavior |
|---|---|---|
| Financial instruments within investment accounts | O90034, O90033, E90103 | The toolkit records a stock held in a sub-account of the household investment account in `edges_v2_leaf.csv`. The file contains twenty records, ten of which come from the statement of financial interests. All twenty remain classified as leads. |
| Events | O90091, O90092 | The commission vote and subsequent lawsuit are represented as individual events. The lawsuit record also contains a note explaining the court's disposition. |
| Government positions | O90021, E90002 | The commission chair is represented as a distinct position. The relationship connecting Lindqvist to that position identifies it through the `post` column. |
| Financial transactions | D90001, D90002, D90003 | The concession is classified as ground truth, the loan as corroborated and the fund's purchase of Skerrowmere as tentative. The purchase price remains unknown. |

### Evaluating evidence and preserving uncertainty

| Scenario | Records | Expected behavior |
|---|---|---|
| All four evidence tiers | E90002, E90001, E90013, E90032 | These records demonstrate the four classifications: ground truth, corroborated, tentative and lead, respectively. |
| Relationships inferred from primary documents | E90008 | Two primary records support an indirect financial relationship. Because neither establishes that relationship explicitly, the inference cannot receive a classification higher than corroborated, regardless of the strength of the individual sources. |
| Ground truth supported by a primary document | E90002, S90001 | The council's recorded vote confirms Lindqvist's appointment. The relationship has a confidence score of 0.719, exceeding the ground-truth threshold of 0.69. |
| Distinguishing an attribution from its underlying claims | E90082, S90005 | The Ledger's article establishes that the newspaper investigated the matter. That attribution qualifies as ground truth. Each factual claim within the article retains its own evidence classification. |
| Claims supported only by secondary sources | E90001, E90026, S90004, S90005 | The founding date of Lindqvist's company and Okafor's reported government position rely exclusively on press coverage. Neither can receive a classification higher than corroborated until a primary record is examined. |
| Unverified leads | E90032, S90020 | An anonymous forum post claims that Varga advises the commission. The toolkit preserves the claim as a lead for further research without presenting it as an established finding. |

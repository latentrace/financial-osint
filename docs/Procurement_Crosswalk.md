# Procurement crosswalk: USAspending, OCDS and FollowTheMoney

A US federal contract award, its fields named in two open standards: the Open Contracting Data Standard (OCDS) 1.1.5,
which governments use to publish contracting data, and FollowTheMoney (FtM), the model this toolkit exports its graph
in. Use it to read a USAspending award beside contract data from another country, or to put an award in a graph.

| File | What it holds |
|---|---|
| `inputs/crosswalks/usaspending_ocds_ftm.csv` | The table, one row per field and one per competition code |
| `inputs/codelists/ocds/1.1.5/` | Four OCDS codelists and the release schema as published, with address, read date and SHA-256 in `SOURCES.csv` |
| `wt/sources/usa/usa_ocds.py` | `map_award(record)` and `single_bid(mapped_record)`; no network |
| `wt/sources/usa/usa_client.py` | `UsaClient.award_detail(generated_id)`, which fetches the record; no key |

## Use it

```python
from wt.sources.usa.usa_client import UsaClient
from wt.sources.usa.usa_ocds import map_award, single_bid

record = UsaClient().award_detail("CONT_AWD_H907_9700_SPE2DX16D1500_9700")
mapped = map_award(record)
mapped["ocds"]["tender/procurementMethod"]   # 'open'
single_bid(mapped)                           # SingleBid(answer=False, reason='method open, offers received 4')
```

`mapped["ocds"]` is keyed by OCDS path, `mapped["ftm"]` holds the FtM properties of a `Contract` and its
`ContractAward`, and `mapped["kept"]` holds what neither standard has a place for. Pass `value_withheld=True` when the
agency has not disclosed the value: the figure on the record is then left out of both.

## What it may be called

The mapped record uses OCDS field names and codes. It is not OCDS data and not OCDS-compliant. A release needs an
`ocid`, which starts with a prefix registered to the publisher, and this record has none.

## The competition codes

USAspending carries the Extent Competed code from FPDS, the system US agencies report their contracts to. The OCDS
`method` codelist is closed, so a code that fits none of its values is left empty.

| Extent Competed | OCDS `method` | Why |
|---|---|---|
| A, full and open | `open` | All interested suppliers can submit |
| D, full and open after exclusion of sources | `selective` | Open only to the sources left in, such as a set-aside |
| CDO, competitive delivery order | `selective` | Open only to holders of the parent contract |
| B, C, E, G, NDO | `direct` | Not available for competition, not competed, or a follow-on under FAR 6.302-1 |
| F, competed under simplified acquisition | none | The code does not say who was invited. The description is kept |
| blank or unknown | none | Never guessed |

D and CDO are readings of two definitions, not an official mapping. The description the government printed always
stays beside the code, so a reader can judge the reading.

## Reading the result

- **The amount is a ceiling.** `ContractAward:amount` takes the base and all options value. What has been committed so
  far is `total_obligation`, a different quantity, and it stays under its own name. Neither is money paid.
- **An order carries its parent contract's competition fields.** An order marked full and open, with a count of
  offers, may be reporting the competition for the parent contract. Read the level where the competition took place
  before saying how many firms bid.
- **A count of 999 is not a count to quote.** It is the largest number three digits hold, and a record can print it.
  Report it as printed and look for the count elsewhere.
- **The parties stay as printed.** The record's supplier name and UEI are carried across and matched to nothing.
  Deciding which company a name is belongs to entity resolution.
- **The product codes are US codes.** They are written `PSC <code>` and `NAICS <code>`. FtM's `cpvCode` is for the
  European Union's vocabulary and is never used for them.

## Where this departs from `followthemoney-ocds`

OCCRP's [followthemoney-ocds](https://github.com/alephdata/followthemoney-ocds) turns OCDS releases into FtM, and this
table uses its choice of property wherever it has one. Its code was read on 2026-12-15 and none of it is copied here. There
are three departures.

1. It writes the id of any item classification into `cpvCode`. Here a code goes into `Contract:classification` with
   the name of its scheme.
2. It puts the tender's value and its budget into the one property `Contract:amount`. Here the award's ceiling goes on
   `ContractAward:amount`, and nothing is written to `Contract:amount`.
3. It means to write the procurement method details into `ContractAward:decisionReason`. As published that property
   stays empty, because the key has already been taken out of the record by the time the line runs. Here the
   details go into `Contract:method`, since they describe the procedure and not the reason for the award.

## In the graph export

An `AWARDED_TO` edge becomes a `Contract` and a `ContractAward` only when its notes name one federal award: exactly one
`piid=` value, and exactly one `/award/CONT_AWD_...` address whose id carries that PIID. Every other award, a contest
placing included, stays an `UnknownLink`. The export never writes an amount from the graph, because the amount an edge
holds is an obligation. FtM drops a reference that holds an underscore, so the award id is written with dots in the
entity id, and the address keeps the original.

## How it was tested

On 2026-12-15, on the example record in the USAspending API's published contract and on invented records for the other
codes. The same day the client fetched one live award with no key and the table read it. Every path in the table is
checked against the release schema, every code against the codelist, and every FtM property against the installed model
(followthemoney 4.9.2).

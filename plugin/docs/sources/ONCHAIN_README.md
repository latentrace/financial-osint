# Source family: public ledgers, bridges and chain analytics (operator guide)

> Catalogue rows: `CHAIN-01` to `CHAIN-11` in `docs/sources/data_catalogue.csv` (group CHAIN).
> Code: none yet; the identity side is `wt/graph/anchor_taxonomy.py` (the `wallet` anchor on the
> Security family) and the export side `wt/ftm_export/model_spec.py` (`CryptoWallet`). Fixture:
> `tests/fixtures/onchain_kalamaridi/` with `tests/test_onchain_fixture.py`. Built 2026-10-03.

## What it is

A public blockchain is a ledger every participant can read: each transfer records a sender
address, a receiver address, an amount, a block and a time, forever. The record layer inverts the
offshore problem. The transfer is visible and the controller is not,
so the discipline is attribution: a wallet is an address and never a person, control is an edge
with its own tier, and the records that tie an address to a legal identity (a court exhibit, a
forfeiture complaint, a sanctions designation, a KYC disclosure in an enforcement action, a
proof-of-reserves publication) are the legal desk's records, not the explorer's. The method here
is the C+J 2026 forensic snowball (Kalamaridi, Sotirakou and Mourlas) and the GIJN and ICIJ
guide's tracing rules, held to this repository's tiers.

## Access

Every source in the family is keyless at the browser. The ledger itself is reached through
explorers (Solscan for Solana, Etherscan and Arbiscan for EVM chains, Snowtrace for Avalanche,
Tronscan for TRON), which are mirrors of the public record: A-mirror under the source-tiering rule. Routescan's
API, the one behind Snowtrace, answers keyless in the Etherscan shape (CHAIN-12), so an Avalanche
read can run as a script; what a CCTP burn names as its destination is read against Circle's own
domain table (CHAIN-13), and Solana's public RPC is the candidate route for the minting side
(CHAIN-14). A bridge's order book (deBridge) is the
operator's own record of its orders: B, with each settlement leg verifiable at the explorers.
Analytics platforms (Arkham Intelligence, Bubblemaps) publish their own derived views and labels:
B for a label, C for a cluster or a ranking. Market-data sites (GMGN, Dexscreener) are C. The
Arkham platform is read by a registered person at the browser (its terms bar robots and
scraping) and its API is keyed and usage-based under a separate agreement (rows CHAIN-05 and CHAIN-11). No driver exists; a
driver is built with the first job that draws on a row (the velocity gate), and its first
probe is the one below.

Capture discipline: every page read is held as its URL, the date read, the transaction hash or
block it shows, and a dated capture of the page, hashed; the ledger row in a deliverable carries
all four. Nothing fetched runs (Tier D): a dataset's code, a bot's script and a wallet tool stay
unrun and uninstalled.

## Schema (what we take)

| Record | Canon | FtM (projector) |
|---|---|---|
| A wallet or exchange account held by a person or an entity (a 278e line, a court exhibit) | `Security` with `subtype_legacy = crypto_wallet`; the address as an `external_ids` token `EVM:0x…`, `SOL:…`, `BTC:…` or `TRON:…` | `CryptoWallet`: `publicKey` (identifier, matchable), `blockchain` (the namespace), `managingExchange` (a custodian label, when a record names one); a current ownership edge from a person or entity folds into `holder`, any other ownership tie becomes an `UnknownLink` (Schema Map §1a, amended 2026-10-04) |
| A held coin or token (a 278e holding of bitcoin) | `Security`, no subtype | `Asset` fallback with the review flag, until a record says more |
| An address a record attributes to an organization or a person without making it a node | the token on that node's `external_ids` | `registrationNumber` (bare) plus an `Identification` whose `recordId` is the chain |
| Who controls a wallet | an edge (`OWNS`, `CONTROLS`, `BENEFICIAL_OWNER`, `HOLDS_ASSET`) with its own tier and source | `Ownership` or the mapped edge; never a property of the address |
| A transfer between two wallets | not modelled as an edge today; held in the deliverable's ledger with hash, block and capture | none |

The chain namespaces: every EVM chain (Ethereum, Arbitrum, Base, BSC, Polygon, Optimism) is one
key space, so `ETH:`, `ARBITRUM:` and `EVM:` canonicalize to `EVM`; Solana, Bitcoin and TRON are
their own. The anchor's checks: a mixed-case EVM address must pass its EIP-55 checksum (Keccak-256,
written out in the module), a Solana address must decode from base58 to 32 bytes, a TRON address
is base58check with version 0x41, a Bitcoin address is base58check or a bech32 shape. A
lower-case hex or base58 address one character off a valid one is a second valid address to the
check, which is why the explorer and never the prose is the record.

## Coverage

Nothing hydrated.

## Join keys

| Ours | Theirs | Class |
|---|---|---|
| `external_ids` `EVM:` / `SOL:` / `BTC:` / `TRON:` token on a Security node | an address in a court exhibit, a forfeiture complaint, an OFAC SDN entry's digital-currency address field, an enforcement action's KYC disclosure | deterministic on the address, within one namespace; the tie to a holder is an edge graded by its own record |
| the same token | an explorer page (Solscan, Etherscan, Tronscan) | deterministic; the page is the record of the transfers, never of the controller |
| the same token | an analytics platform's entity label | lead only (`exchange_label` anchor); never a merge or a holder claim |
| a canon Person or Organization | a wallet a filing attributes to them | the edge's source is the filing; entity resolution runs on the Person or Organization, not on the address |

VERIFY-BEFORE-STATING: the OFAC SDN list carries digital-currency address fields on designated
entries, and whether the LEGAL-04 driver (`wt/sources/sanctions/`) parses them is not yet checked;
the consolidated-screening-list parser keeps an `ids` string per entry that may carry them.

## The method (the five stages, held to our tiers)

1. **Seed.** A launch or an address named by a record: a filing, a complaint, a sanctions entry, a
   278e line, a court exhibit. A social post is a seed for inquiry and never a source.
2. **Holder clusters.** Bubblemaps or any cluster view is a Tier C lead. Sample one wallet per
   visible cluster and trace it; the cluster itself is never cited.
3. **Funding source.** Each sample wallet's oldest inbound transfer, read at the explorer; through
   a transparent bridge (deBridge) back to the EVM sender; through a mixer-like venue (FixedFloat,
   SideShift) only by the correlation contract below, and then as an inferred edge.
4. **Cash-out.** Proceeds forward through intermediaries to where they consolidate or re-enter a
   later launch; through an exchange, one direction only and never what went in to what came out,
   because exchanges pool deposits (the GIJN and ICIJ rule).
5. **Expansion.** To a second token or address set only on a direct on-chain lead: the same
   funded wallet reused as a later buyer, or the same upstream funder behind the next deployer or
   first buyer. Resemblance is never a reason.

## The grade table: their rubric on our ladder

| What is held | Their grade | Our tier and chip | Rule |
|---|---|---|---|
| A wallet-to-wallet transfer with hash, block and dated capture held | Strong | the transfer is a fact about the ledger and can reach `ground_truth` as that fact, chipped [Primary] (A-mirror) | any claim about who holds either wallet is a separate edge |
| A shared funding source, a deployer-to-funder path, proceeds returning to the funder, each leg held | Strong | `corroborated` for the relationship between the wallets; `ground_truth` only when every leg is held and read | the artifact rule; hashes recovered from an explorer are held, not pointed at |
| A time-and-value match through a mixer-like venue | Strong-to-moderate | `tentative`, `extraction_method` inferred; `corroborated` only when a second independent indicator agrees (a common sender behind several deposits plus same-day payouts that act) | inferred edges cap at `corroborated` |
| A recurring operational pattern (the same bridge again, similar timing, comparable amounts) | Moderate | `tentative` | a pattern is a lead with a shape, not a link |
| Early buying alone; a common bridge alone | Weak | `lead` | the MELT base rate: coordinated supply is routine, so unusual needs the population |
| An analytics platform's entity label | Label lead | `lead`, chipped [Secondary] with the platform, the label text and the date read | the GIJN and ICIJ case of an address labelled one exchange's and used by another |
| A legal-identity bridge: a court exhibit, a forfeiture complaint, a sanctions designation, a KYC disclosure | not in their rubric | the only route by which a holder claim rises above `corroborated`; the filing's existence is Tier A, its allegation stays an allegation | the status-verb rule: canon says the authority said so, never that the allegation is true |

## The correlation-match sweep contract (the six lines)

The FixedFloat match in the published reproduction package, written as the terminal-jobs sweep contract, so any
time-and-value match (SideShift included) runs under the same lines:

- **Baseline reads:** the Solana-side credit's time and USD value; the venue's labelled deposit
  and hot-wallet addresses at the explorer.
- **Definition:** a deposit on the same calendar day whose USD value lies in the band the credits
  show, with hot-wallet sweeps allowed minutes after the
  credit; a common EVM sender behind several deposits; matching payouts that act the same day.
- **Near-miss:** five candidates in band, three kept (Arbitrum origin, one sender), two discarded
  and why.
- **Out-of-scope value:** a deposit in band from a chain the case never used, or from a sender
  with no second deposit; it is reported as "in band, not linked", never dropped silently.
- **Costlier error:** a false link names an innocent sender; prefer the miss.
- **Negatives sample:** the discarded candidates, read and recorded.

## Known-answer probes

Any client built against this family reproduces the counts and funders in the reproduction package's own
CSV before its zero means anything. The frozen package is `tests/fixtures/onchain_kalamaridi/`.

## Prepublication clauses (for the review and the deliverable)

- R1: a wallet is an address. "The wallet labelled X received" is the sentence; "X received" is
  not, until a legal-identity bridge is held.
- R2: "security" and "unregistered offering" follow the SEC staff statement on meme coins (staff
  views, no legal force, fact-specific) and the pleadings; a token label never decides it.
- R3: an analytics label is a third party's attribution, named with its date; a complaint's wallet
  exhibit is an allegation, reported as what the plaintiffs filed.
- R12: a designated party's address is checked against the OFAC SDN list; reporting about a
  designated party is not a transaction with one.
- Flows: through an exchange, one direction and an "at least" figure; never a net, never a total
  across hops.

## Quality caveats

Explorer indexes lag and rate-limit; an address's case and chain namespace each produce a false
zero (a zero is a hypothesis). Analytics labels change and err. Base58 has no checksum. A vanity
address (`…NETH`) is still a 32-byte key. The package's own prose and its frozen CSV disagree on
three addresses by one or two characters (`near_miss_cases.csv`), which is the reason the record
is the CSV and the explorer, never a transcription.

## Legal / licensing

Ledger data is public. Each explorer's and platform's terms govern bulk use. The reproduction
package is CC BY 4.0 (attribution in the fixture). The MELT dataset is CC BY-NC-SA 4.0 and its
code is Tier D.

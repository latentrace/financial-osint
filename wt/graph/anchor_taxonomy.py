"""Identity-anchor taxonomy per FtM schema, and the grade a pair of records can carry.

The taxonomy is data: for
each FtM schema family a ranked list of anchors with what agreement and disagreement on each
may prove, the tie vocabulary (how an identifier was tied to a name), and the encoding map
(every scheme key and identifier column canon holds, to one anchor).

grade() takes two observation sets and returns a direction (same, distinct, none, conflict)
and a strength (decisive, corroboration, lead). It is deterministic, uses no model, reads no
canon and returns no merge decision: a same-at-decisive grade is what the verify tier of the
entity-resolution procedure may carry, and nothing merges on a grade (the autonomy boundary; the procedure
is skills/lt-entity-resolution). near_miss reads its identifier list, its encodings
and its LINK-capable anchors from here (the near-miss check).

docs/ER_Anchor_Taxonomy.md is rendered from this module (``--write`` regenerates it) and
tests/test_anchor_taxonomy.py fails when the two differ. No followthemoney import: the
verifier checks every Schema:property here against docs/ftm_model_reference.md.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from wt.sources._base import names

# --- strengths and directions ------------------------------------------------

DECISIVE, CORROBORATION, LEAD, NOTHING = 3, 2, 1, 0
STRENGTH_NAMES = {DECISIVE: "decisive", CORROBORATION: "corroboration", LEAD: "lead",
                  NOTHING: "none"}
SAME, DISTINCT, NONE, CONFLICT = "same", "distinct", "none", "conflict"

FAMILIES = ("Person", "LegalEntity", "Security", "Airplane", "Position", "Event")
# canon storage label (or FtM schema) -> family
SCHEMA_FAMILY = {
    "Person": "Person", "Organization": "LegalEntity", "Company": "LegalEntity",
    "PublicBody": "LegalEntity", "LegalEntity": "LegalEntity", "Security": "Security",
    "Airplane": "Airplane", "Position": "Position", "Event": "Event",
}

DOC_PATH = Path(__file__).resolve().parents[2] / "docs" / "ER_Anchor_Taxonomy.md"

# --- the tie: how an identifier was tied to a name -----------------------------
# The rank is one ceiling; the tie is the second; the grade on an anchor takes the lowest.

CANON_COLUMN = "canon_column"
# a printed number belongs to the name it sits beside on MAJORITY_MIN or more separate
# records when exactly one printing sits beside one other name
MAJORITY_MIN = 2

TIES = {
    "issuer_lookup": DECISIVE,
    "registry_mirror_dated": DECISIVE,
    "registry_mirror_undated": CORROBORATION,
    "printed_every": DECISIVE,
    "printed_majority": DECISIVE,
    "printed_minority": NOTHING,
    "printed_two_names": NOTHING,
    "printed_once": CORROBORATION,
    "aggregator": CORROBORATION,
    "name_search": LEAD,
    "notes": NOTHING,
    CANON_COLUMN: DECISIVE,
}
TIE_TEXT = {
    "issuer_lookup": "the issuer's own register, queried by the number, returns this name",
    "registry_mirror_dated": "a dated third-party copy of the issuer's register, queried by the number",
    "registry_mirror_undated": "an undated copy of the issuer's register",
    "printed_every": "every printing of the number in the corpus read is listed; two or more, on "
                     "separate records, sit beside this name and none beside another",
    "printed_majority": "as printed_every, except exactly one printing sits beside one other name; "
                        "the number belongs to this name (MAJORITY_MIN = %d)" % MAJORITY_MIN,
    "printed_minority": "the single printing beside a name when two or more other printings of "
                        "the number sit beside one different name",
    "printed_two_names": "any other split between names, until resolved",
    "printed_once": "one printing, or a tie by position in a signature block",
    "aggregator": "a third party's own resolution: a cluster id, LittleSis, Wikidata, a GLEIF name hit",
    "name_search": "the id was found by searching a register or a mirror for the name; lead until "
                   "the near-neighbour check is done",
    "notes": "lifted from a free-text field; never",
    CANON_COLUMN: "a value in a canon identifier column, which records no tie per value",
}


# --- anchors -----------------------------------------------------------------

@dataclass(frozen=True)
class Anchor:
    key: str
    family: str
    schema: str        # FtM schema the property is read on; "" when the model has none
    prop: str          # FtM property; "" when the model has none
    rank: int
    agree: int         # ceiling when the values agree
    disagree: int      # ceiling when the values differ
    kind: str          # identifier | date | country | string | address | name | entity | url
    scope: str
    canon: str
    case: str
    rule: str = ""


def _a(key, family, schema, prop, rank, agree, disagree, kind, scope, canon, case, rule=""):
    return Anchor(key, family, schema, prop, rank, agree, disagree, kind, scope, canon, case, rule)


D, C, L, N = DECISIVE, CORROBORATION, LEAD, NOTHING
_AGG_CANON = "none in a native column; `littlesis:` tokens in `external_ids`"

ANCHORS = (
    # ---- Person ----
    _a("idnumber", "Person", "Person", "idNumber", 1, D, D, "identifier",
       "one issuing state, for life; the person", "the `idNumber` column as SCHEME:value (the national-ID rule), filled by tools/ftm/fill_id_numbers.py",
       "one signer on eight gazette notices; two numbers beside one name (F1 to F4)",
       "the value passes the issuing state's check digit first"),
    _a("inn", "Person", "Person", "innCode", 1, D, D, "identifier", "Russia; 12 digits for a person",
       "`innCode` on 13 Person nodes", "none for a person"),
    _a("ssn", "Person", "Person", "socialSecurityNumber", 1, D, D, "identifier", "the United States",
       "nowhere", "none"),
    _a("tax", "Person", "Person", "taxNumber", 1, D, C, "identifier",
       "one country and scheme; a person can hold numbers in two", "nowhere", "none"),
    _a("passport", "Person", "Person", "passportNumber", 2, D, N, "identifier",
       "the issuing state and the document", "nowhere", "none",
       "a renewed passport changes the number, so disagreement proves nothing"),
    _a("reg_role", "Person", "Person", "registrationNumber", 2, D, N, "identifier",
       "the registration inside its scheme; names the person only when the person is the registrant",
       "`registrationNumber` FARA, 4 tokens on 3 Person nodes",
       "P90003 holds two FARA registrations", "compared within one scheme"),
    _a("license", "Person", "Person", "licenseNumber", 2, D, N, "identifier", "the licence",
       "nowhere", "none", "compared within one scheme"),
    _a("npi", "Person", "Person", "npiCode", 2, D, N, "identifier", "the US provider registry",
       "nowhere", "none"),
    _a("birthdate", "Person", "Person", "birthDate", 3, C, C, "date", "", "nowhere", "none",
       "full dates only; a year alone proves nothing"),
    _a("address", "Person", "Person", "address", 3, C, N, "address", "", "9 nodes", "F5, F6, F7",
       "counts only when the names already agree and the class is premises or a controller's "
       "office; disagreement proves nothing, people move"),
    _a("birthplace", "Person", "Person", "birthPlace", 3, C, N, "string", "", "nowhere", "none"),
    _a("nationality", "Person", "Person", "nationality", 4, N, N, "country", "", "78 nodes",
       "one signer carries one nationality on one notice and another on others that print "
       "the same ID"),
    _a("citizenship", "Person", "Person", "citizenship", 4, N, N, "country", "", "nowhere", "none"),
    _a("country", "Person", "Person", "country", 4, N, N, "country", "", "130 nodes",
       "One sweep (2026-09-08): country=us credited as agreement made two namesakes screen hits"),
    _a("jurisdiction", "Person", "Person", "jurisdiction", 4, N, N, "country", "", "153 nodes", "none"),
    _a("wikidata", "Person", "Person", "wikidataId", 5, C, N, "identifier", "the aggregator's own cluster",
       "`wikidataId` 9", "none"),
    _a("sayari", "Person", "Person", "sayariId", 5, C, N, "identifier", "the aggregator's own cluster",
       "nowhere", "none"),
    _a("bvd", "Person", "Person", "bvdId", 5, C, N, "identifier", "the aggregator's own cluster",
       "nowhere", "none"),
    _a("aggregator", "Person", "", "", 5, C, N, "identifier",
       "a LittleSis or OpenSanctions id; no FtM property", "`littlesis:` 21",
       "the same-name aggregator cluster"),
    _a("name", "Person", "Person", "name", 6, L, N, "name", "", "every node",
       "the evidence standard: a name match alone is never sufficient",
       "equal cores, or one core inside the other; a numeral, series, legal-form or role "
       "token difference is no agreement"),
    # ---- Company, Organization, PublicBody ----
    _a("lei", "LegalEntity", "LegalEntity", "leiCode", 1, D, D, "identifier",
       "one record per legal entity; a branch has its own", "`leiCode` 504 (1 on a Security)",
       "14 golden pairs grade distinct on LEI; a bank's branch record (F11b)",
       "a record whose category is BRANCH identifies the branch and is excluded (flag branch_lei)"),
    _a("cik", "LegalEntity", "Company", "cikCode", 2, D, C, "identifier",
       "the EDGAR filer; a qualified CIK (CIK_GP, CIK_Group, CIK_TechMgmt) is a related entity's",
       "`cikCode` 98; qualified tokens on O90071 and O90072", "GP-006 (O90073); F11a",
       "disagreement stays at corroboration until the suspect legacy CIK on O90074 is checked"),
    _a("tax", "LegalEntity", "LegalEntity", "taxNumber", 3, D, D, "identifier",
       "the United States (EIN) or the scheme named; the entity",
       "`taxNumber` 94 bare and 1 `EIN:`; `TX_TAXPAYER=` 1", "GP-029, two nonprofits with near-identical names and two EINs",
       "compared within one scheme; EIN is the default"),
    _a("irs", "LegalEntity", "Company", "irsCode", 3, D, D, "identifier", "the United States",
       "nowhere", "none"),
    _a("inn", "LegalEntity", "LegalEntity", "innCode", 3, D, D, "identifier",
       "Russia; 10 digits for an organization", "`innCode` 22",
       "a same-name pair with two INNs inside one aggregator cluster"),
    _a("ogrn", "LegalEntity", "LegalEntity", "ogrnCode", 3, D, D, "identifier", "Russia; 13 digits",
       "`ogrnCode` 20", "a same-name pair with two OGRNs inside one aggregator cluster"),
    _a("vat", "LegalEntity", "LegalEntity", "vatCode", 3, D, C, "identifier", "one country",
       "`vatCode` 1", "none"),
    _a("reg_company", "LegalEntity", "LegalEntity", "registrationNumber", 4, D, D, "identifier",
       "the company register named by the scheme", "`registrationNumber` and `external_ids` (encoding map)",
       "O90075, a lender found by name on the register (F11f1)",
       "compared within one scheme; a USCC, JCN or KR_BRN value must pass its check digit, else it is "
       "dropped"),
    _a("reg_role", "LegalEntity", "LegalEntity", "registrationNumber", 4, D, C, "identifier",
       "the role register named by the scheme; one holder can carry two registrations",
       "`registrationNumber` and `external_ids` (encoding map)", "the Person FARA case (P90003)",
       "compared within one scheme"),
    _a("reg_bare", "LegalEntity", "LegalEntity", "registrationNumber", 5, L, N, "identifier",
       "unknown", "44 bare tokens; near_miss labelled every one CIK before this job", "probe 5",
       "never labelled CIK"),
    _a("office_client", "LegalEntity", "LegalEntity", "registrationNumber", 5, C, N, "identifier",
       "a client account at a registered-office provider, not a register", "`ManagedOffice` 1, `ManagedOffice_KY` 1",
       "none"),
    _a("uei", "LegalEntity", "LegalEntity", "uniqueEntityId", 6, D, C, "identifier",
       "the SAM registrant; a record's parent field is no anchor at all", "`uniqueEntityId` 57",
       "O90076, whose parent field names a prior owner (the 2026-06-17 ER guard); F11c"),
    _a("cage", "LegalEntity", "Organization", "cageCode", 6, D, C, "identifier", "the SAM registrant",
       "`cageCode` 1", "none"),
    _a("duns", "LegalEntity", "LegalEntity", "dunsCode", 6, D, C, "identifier", "the registrant",
       "nowhere", "none"),
    _a("giin", "LegalEntity", "Organization", "giiNumber", 6, D, C, "identifier", "the FATCA registrant",
       "nowhere", "none"),
    _a("ticker", "LegalEntity", "Company", "ticker", 7, C, N, "identifier",
       "a listing, not the issuer", "`ticker` 5", "none"),
    _a("isin", "LegalEntity", "Company", "isinCode", 7, C, N, "identifier",
       "a security, not the issuer", "nowhere", "none"),
    _a("jurisdiction", "LegalEntity", "LegalEntity", "jurisdiction", 8, N, C, "country", "",
       "1668 on Organization, 224 of them Yes, No or Inactive", "GP-006, GP-029",
       "both values parse to a code first; a country against its own subdivision is no disagreement"),
    _a("country", "LegalEntity", "LegalEntity", "country", 8, N, N, "country", "",
       "350 on Organization",
       "One sweep (2026-09-08): country=us credited as agreement made two namesakes screen hits",
       "an operating country is not the jurisdiction; neither direction counts"),
    _a("legalform", "LegalEntity", "LegalEntity", "legalForm", 8, N, C, "string", "",
       "659 on Organization, 118 distinct values", "the LP and LLC golden pairs; the hold tier",
       "compared within one encoding (ELF code against ELF code, mapped word against mapped word)"),
    _a("incdate", "LegalEntity", "LegalEntity", "incorporationDate", 8, C, C, "date", "", "50",
       "a same-name pair with two incorporation dates in one record showed the conflation",
       "full dates only; conversion and redomiciliation change it"),
    _a("address", "LegalEntity", "LegalEntity", "address", 9, C, C, "address", "", "1293",
       "a sponsor's office floor (111 nodes); O90075; O90077; GP-007",
       "agreement counts only when the names already agree and the class is premises or a "
       "controller's office; disagreement counts only for registered offices at one as_of date; "
       "a shared controller's office ties each entity to the controller, an edge outside the grade"),
    _a("wikidata", "LegalEntity", "Thing", "wikidataId", 10, C, N, "identifier",
       "the aggregator's own cluster", "`wikidataId` 43", "none"),
    _a("permid", "LegalEntity", "Organization", "permId", 10, C, N, "identifier",
       "the aggregator's own cluster", "nowhere", "none"),
    _a("sayari", "LegalEntity", "LegalEntity", "sayariId", 10, C, N, "identifier",
       "the aggregator's own cluster", "nowhere", "none"),
    _a("bvd", "LegalEntity", "LegalEntity", "bvdId", 10, C, N, "identifier",
       "the aggregator's own cluster", "nowhere", "none"),
    _a("opencorporates", "LegalEntity", "LegalEntity", "opencorporatesUrl", 10, C, N, "url",
       "the aggregator's own record", "nowhere", "none"),
    _a("aggregator", "LegalEntity", "", "", 10, C, N, "identifier",
       "a LittleSis or OpenSanctions id; no FtM property", "`littlesis:` 31", "the same-name aggregator cluster"),
    _a("name", "LegalEntity", "Thing", "name", 11, L, N, "name", "", "every node",
       "the evidence standard",
       "equal cores, or one core inside the other; a numeral, series, legal-form or role "
       "token difference is no agreement"),
    # ---- Security ----
    _a("isin", "Security", "Security", "isin", 1, D, D, "identifier", "one issue",
       "nowhere (the `isin` column is empty on every Security)", "none"),
    _a("figi", "Security", "Security", "figiCode", 2, D, N, "identifier", "", "nowhere", "none",
       "disagreement proves nothing until the FIGI's level is recorded"),
    _a("ticker", "Security", "Security", "ticker", 3, C, N, "identifier", "an exchange at a date",
       "nowhere on Security", "none"),
    _a("issuer", "Security", "Security", "issuer", 4, C, C, "entity",
       "an entity, resolved by its own anchors", "edges", "none"),
    _a("maturity", "Security", "Security", "maturityDate", 4, C, C, "date", "", "nowhere", "none"),
    _a("issuedate", "Security", "Security", "issueDate", 4, C, C, "date", "", "nowhere", "none"),
    _a("name", "Security", "Security", "name", 5, L, C, "name", "", "every node",
       "the ER skill's securities exception: token-set clustering once made 159 false clusters",
       "exact after normalization; a tranche or series token difference is corroboration for distinct"),
    _a("reg_bare", "Security", "Security", "registrationNumber", 5, L, N, "identifier", "",
       "the 5 bare values are aircraft N-numbers", ""),
    # a crypto wallet or exchange account is a held account, so it lives in canon's Security
    # bucket and projects to FtM CryptoWallet
    _a("wallet", "Security", "CryptoWallet", "publicKey", 1, D, D, "identifier",
       "one chain namespace (EVM, SOL, BTC, TRON); the wallet, never its holder",
       "nowhere; the seven wallet-shaped nodes carry no address (the kickoff document)",
       "a published reproduction package, 25 key addresses",
       "compared within one namespace, and an EVM address is one key on every EVM chain; a mixed-case EVM "
       "value must pass its EIP-55 checksum and a Solana value must decode to 32 bytes, else it is dropped "
       "(one character off a valid value is `ocr_variant`); who controls the wallet is an edge "
       "(CryptoWallet:holder) with its own tier, never this grade"),
    _a("exchange_label", "Security", "CryptoWallet", "managingExchange", 5, L, N, "string",
       "a label an explorer or analytics platform attaches to an address", "nowhere",
       "the package's explorer label on three addresses",
       "a third-party attribution is a lead; it never grades same or distinct"),
    # ---- Airplane ----
    _a("serial", "Airplane", "Airplane", "serialNumber", 1, D, D, "identifier", "one airframe",
       "nowhere", "none"),
    _a("n_number", "Airplane", "Airplane", "registrationNumber", 2, D, N, "identifier",
       "a register at a date; the N-number is reused after deregistration (FAA_README.md)",
       "5, bare, on Security nodes O90081 to O90085", "none beyond the README",
       "decisive only when both as_of dates are equal; corroboration without dates"),
    _a("icao", "Airplane", "Airplane", "icaoCode", 3, N, C, "identifier",
       "the aircraft type designator, never the airframe", "nowhere",
       "the model reference; corrects the brief, which listed it as an airframe anchor"),
    _a("name", "Airplane", "Thing", "name", 4, L, N, "name", "", "every node", "none"),
    # ---- Position ----
    _a("position_org", "Position", "Position", "organization", 1, C, D, "entity",
       "the organization; with the title, decisive for the post", "`key_identifier` org=O### 306; org=P### 28",
       "none", "same organization and same title grade same at decisive, for the post, never its holder"),
    _a("position_title", "Position", "Position", "name", 2, C, C, "string", "the title under one organization",
       "every node", "none", "titles get reworded, so a different title alone is corroboration"),
    _a("wikidata", "Position", "Position", "wikidataId", 3, C, N, "identifier",
       "the aggregator's own cluster", "nowhere", "none"),
    # ---- Event ----
    _a("docket", "Event", "CourtCase", "caseNumber", 1, D, D, "identifier",
       "the court's own case number, with the court", "nowhere", "none", "compared within one court"),
    _a("date", "Event", "Event", "date", 2, N, C, "date", "", "every node", "none"),
    _a("aggregator", "Event", "", "", 3, C, N, "identifier",
       "a CourtListener docket id; no FtM property", "`courtlistener:` 2", "none"),
    _a("wikidata", "Event", "Event", "wikidataId", 3, C, N, "identifier",
       "the aggregator's own cluster", "nowhere", "none"),
    _a("name", "Event", "Event", "name", 4, L, N, "name", "", "every node", "none"),
)

# anchors the installed model has no property for (recorded, never invented)
NO_PROPERTY = ("aggregator",)


def anchors_for(family):
    if family not in FAMILIES:
        raise ValueError("unknown family %r; one of %s" % (family, ", ".join(FAMILIES)))
    return [a for a in ANCHORS if a.family == family]


def anchor(family, key):
    for a in anchors_for(family):
        if a.key == key:
            return a
    return None


# --- encodings: every scheme key and identifier column canon holds, to one anchor --------

COMPANY_REGISTERS = ("PFID", "CH", "KVK", "CRO", "RCS_VIA_CSSF", "FL-DOC", "FL-SOS", "LA-SOS",
                     "MS-SOS", "TX_SOS_FILE", "ZEFIX", "DIFC", "ANTALYA_TRADE_REGISTRY",
                     "USCC", "JCN", "KR_BRN")
# USCC, JCN and KR_BRN: China's Unified Social Credit Code, Japan's
# corporate number and Korea's business registration number. The name fold keeps Chinese,
# Japanese and Korean names as written, so these numbers are the route across scripts; each
# is checked by its own check digit below.
ROLE_REGISTERS = ("CRD", "SEC#", "FEC", "FARA", "DFSA", "NYSDFS_CHARTER", "SENATE_LDA")
OFFICE_CLIENTS = ("MANAGED_OFFICE", "MANAGED_OFFICE_KY")
AGGREGATORS = ("LITTLESIS", "OPENSANCTIONS", "COURTLISTENER")
TICKER_KEYS = ("TICKER", "NASDAQ", "NYSE", "NYSE_AMERICAN", "AMEX")

SCHEMES = {
    "LEI": "lei", "CIK": "cik", "EIN": "tax", "TX_TAXPAYER": "tax", "UEI": "uei", "VAT": "vat",
    "CAGE": "cage", "DUNS": "duns", "GIIN": "giin", "WIKIDATA": "wikidata", "ISIN": "isin",
    "INN": "inn", "OGRN": "ogrn",
}
SCHEMES.update({k: "reg_company" for k in COMPANY_REGISTERS})
SCHEMES.update({k: "reg_role" for k in ROLE_REGISTERS})
SCHEMES.update({k: "office_client" for k in OFFICE_CLIENTS})
SCHEMES.update({k: "aggregator" for k in AGGREGATORS})
SCHEMES.update({k: "ticker" for k in TICKER_KEYS})
# chain namespaces for a wallet address. Every EVM chain shares one
# key space, so Ethereum, Arbitrum, Base, BSC and Polygon all canonicalize to EVM; Solana,
# Bitcoin and TRON are their own namespaces.
WALLET_CHAINS = {
    "EVM": "EVM", "ETH": "EVM", "ETHEREUM": "EVM", "ARB": "EVM", "ARBITRUM": "EVM", "BASE": "EVM",
    "BSC": "EVM", "POLYGON": "EVM", "OPTIMISM": "EVM",
    "SOL": "SOL", "SOLANA": "SOL",
    "BTC": "BTC", "BITCOIN": "BTC",
    "TRON": "TRON", "TRX": "TRON",
}
SCHEMES.update({k: "wallet" for k in WALLET_CHAINS})

UNMAPPED = {
    "CIK_GP": "a related entity's CIK (the GP's), never this node's; flagged qualified_cik",
    "CIK_GROUP": "a related entity's CIK (the group's), never this node's; flagged qualified_cik",
    "CIK_TECHMGMT": "a related entity's CIK, never this node's; flagged qualified_cik",
}
_QUALIFIED_CIK = re.compile(r"^CIK[_-]", re.IGNORECASE)

# canon identifier columns -> anchor key
COLUMNS = {
    "leiCode": "lei", "cikCode": "cik", "taxNumber": "tax", "uniqueEntityId": "uei",
    "wikidataId": "wikidata", "ticker": "ticker", "vatCode": "vat", "cageCode": "cage",
    "giiNumber": "giin", "isin": "isin", "isinCode": "isin", "dunsCode": "duns",
    "innCode": "inn", "ogrnCode": "ogrn", "idNumber": "idnumber", "key_identifier": "position_org",
}
# columns holding ';'-separated KEY:VALUE or KEY=VALUE tokens (both separators parse)
TOKEN_COLUMNS = ("registrationNumber", "external_ids")
# anchors whose key carries the scheme (two schemes never compare)
SCHEME_KEYED = {"tax", "reg_company", "reg_role", "office_client", "aggregator", "idnumber",
                "passport", "license", "npi", "docket", "wallet"}
DEFAULT_SCHEME = {"tax": "EIN"}

_SEP = re.compile(r"[;\n]+")


def parse_token(tok):
    """('SCHEME', 'value') from one KEY:VALUE or KEY=VALUE token; ('', value) when bare."""
    tok = (tok or "").strip()
    ci, ei = tok.find(":"), tok.find("=")
    idx = min([i for i in (ci, ei) if i >= 0], default=-1)
    if idx < 0:
        return "", tok
    return tok[:idx].strip().upper(), tok[idx + 1:].strip()


def split_tokens(raw):
    return [t.strip() for t in _SEP.split(raw or "") if t.strip()]


# --- observations -------------------------------------------------------------

@dataclass(frozen=True)
class Obs:
    """One observation of one property on one record.

    prop   -- the FtM property name (``leiCode``, ``idNumber``, ``address``, ``name``), a canon
              identifier column, or ``registrationNumber`` / ``external_ids`` with the scheme
              in ``scheme``.
    scheme -- the issuing scheme where one matters (EIN, CH, FARA, TR for a national id).
    tie    -- how the value was tied to the name (TIES); canon columns record none.
    as_of  -- ISO date the value was read at, where a rule needs one.
    meta   -- an address ``class``, an LEI ``category``, a UEI ``parent``.
    """
    prop: str
    value: str
    scheme: str = ""
    tie: str = CANON_COLUMN
    source: str = ""
    as_of: str = ""
    meta: dict = field(default_factory=dict)


@dataclass(frozen=True)
class AnchorResult:
    key: str
    scheme: str
    direction: str
    strength: int
    a: str
    b: str


@dataclass(frozen=True)
class Grade:
    direction: str
    strength: int
    anchors: tuple
    flags: tuple


# --- the tie from printings (the national-ID rule, 2026-10-02) ------------------------------------

def printing_tie(printings, name, number):
    """The tie for `number` on `name` from every printing in the corpus read, or None when the
    number is never printed beside the name. `printings` is an iterable of (name, number,
    record); one record counts once however often it prints the pair. A number printed in
    another script's digits is the same number."""
    own, other = set(), {}
    number = ascii_form(number)
    for n, num, rec in printings:
        if ascii_form(num) != number:
            continue
        if n == name:
            own.add(rec)
        else:
            other.setdefault(n, set()).add(rec)
    if not own:
        return None
    if not other:
        return "printed_every" if len(own) >= 2 else "printed_once"
    counts = sorted(len(r) for r in other.values())
    if counts == [1] and len(own) >= MAJORITY_MIN:
        return "printed_majority"
    if len(own) == 1 and len(counts) == 1 and counts[0] >= MAJORITY_MIN:
        return "printed_minority"
    return "printed_two_names"


# --- the per-identifier provenance cell ----------------
# canon's `id_provenance` column records, per identifier value, how it was tied to the name,
# by which job and on what date. One entry per value, ';'-separated:
#     <column>:<value as the cell holds it> tie=<TIES key> job=<JOB> date=<YYYY-MM-DD> [src=S###]
# A value with no entry keeps the canon_column tie.

PROVENANCE_COLUMN = "id_provenance"


@dataclass(frozen=True)
class Tie:
    tie: str
    job: str
    date: str
    source: str = ""


def parse_provenance(cell):
    """{(column, value): Tie} from one `id_provenance` cell; ValueError on a malformed entry."""
    out = {}
    for entry in split_tokens(cell):
        head, *fields = entry.split()
        column, sep, value = head.partition(":")
        if not (sep and column and value):
            raise ValueError("provenance entry %r: first field must be column:value" % entry)
        kv = {}
        for f in fields:
            k, eq, v = f.partition("=")
            if not eq:
                raise ValueError("provenance entry %r: field %r is not key=value" % (entry, f))
            kv[k] = v
        if "tie" not in kv:
            raise ValueError("provenance entry %r: no tie" % entry)
        if kv["tie"] not in TIES or kv["tie"] == CANON_COLUMN:
            raise ValueError("provenance entry %r: unknown tie %r" % (entry, kv["tie"]))
        if not kv.get("job"):
            raise ValueError("provenance entry %r: no job" % entry)
        if not _ISO_DATE.match(kv.get("date", "")):
            raise ValueError("provenance entry %r: date must be YYYY-MM-DD" % entry)
        out[(column, value)] = Tie(kv["tie"], kv["job"], kv["date"], kv.get("src", ""))
    return out


def row_observations(row):
    """Observations from one canon node row: the name, every identifier column and every
    token in the token columns, each carrying the tie its `id_provenance` entry records
    (canon_column where none is recorded)."""
    prov = parse_provenance(row.get(PROVENANCE_COLUMN, "") or "")
    obs = []
    name = (row.get("name") or "").strip()
    if name:
        obs.append(Obs(prop="name", value=name))
    for col in tuple(COLUMNS) + TOKEN_COLUMNS:
        for tok in split_tokens(str(row.get(col, "") or "")):
            scheme, value = parse_token(tok)
            t = prov.get((col, tok))
            if t is None:
                obs.append(Obs(prop=col, value=value, scheme=scheme))
            else:
                obs.append(Obs(prop=col, value=value, scheme=scheme, tie=t.tie, source=t.source,
                               as_of=t.date, meta={"job": t.job}))
    return obs


# --- normalization ------------------------------------------------------------

FORM_TOKENS = {
    "lp", "llp", "lllp", "llc", "pllc", "ltd", "limited", "inc", "incorporated", "corp",
    "corporation", "co", "company", "plc", "sa", "sas", "ag", "gmbh", "nv", "bv", "sarl", "kk",
    "oy", "ab", "asa", "spa", "srl", "kg", "ldc", "lc", "pc",
}
GENERIC = {"the", "of", "and", "a", "an", "for", "de", "la", "el"}
ROLE_TOKENS = {
    "gp", "management", "mgmt", "managers", "manager", "advisor", "advisors", "adviser",
    "advisers", "associates", "holdings", "holdco", "holding", "aiv", "spv", "issuer",
}
# words that do not, on their own, make a smaller core distinctive (near_miss.STOPLIST)
STOPLIST = {
    "group", "groups", "financial", "finance", "technologies", "technology", "tech", "global",
    "labs", "lab", "laboratories", "us", "usa", "american", "department", "dept", "capital",
    "partners", "ventures", "holdings", "holding", "fund", "funds", "trust", "company",
    "international", "national", "systems", "solutions", "services", "industries", "industry",
    "associates", "management",
}
ADDRESS_CLASSES = ("premises", "controller_office", "commodity", "unresolved")
_COUNTING_CLASSES = ("premises", "controller_office")
_LEGAL_FORM_WORDS = {
    "llc": "LLC", "limited_liability_company": "LLC", "limited_partnership": "LP", "lp": "LP",
    "c_corp": "CORP", "corporation": "CORP", "trust": "TRUST", "non-profit corporation": "NONPROFIT",
}
_GLEIF_CATEGORIES = {"FUND", "GENERAL", "BRANCH", "SOLE_PROPRIETOR"}
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# The years an ISO-shaped date is read as Gregorian in. A Solar or lunar Hijri year of living memory
# is in the 1300s or 1400s and a Buddhist Era year in the 2400s or 2500s, so a date outside this range
# is a day in another calendar. The ceiling sits above 2100 because a hundred-year bond matures there.
_GREGORIAN_YEARS = range(1700, 2200)


def ascii_form(s):
    """A number or a date as ASCII prints it: full-width characters and any script's decimal digits
    to ASCII, direction marks and other format characters dropped, everything else as it is. Python's
    \\d and \\D count a Persian or a full-width digit as a digit, so a value has to pass here before it
    is stripped or compared."""
    out = []
    for c in s or "":
        if c.isascii():
            out.append(c)
        elif unicodedata.category(c) == "Nd":
            out.append(str(unicodedata.decimal(c)))
        elif 0xFF01 <= ord(c) <= 0xFF5E:
            out.append(chr(ord(c) - 0xFEE0))
        elif unicodedata.category(c) != "Cf":
            out.append(c)
    return "".join(out)


def _digits(s):
    return re.sub(r"\D", "", s or "")


# A printed mask (one vendor's model files masked and partial ids as
# weak). Stars, bullets, an ellipsis, or a run of X in a digit-type number show only some of its
# digits. The digit-type anchors strip every non-digit before comparing, so a masked value
# stripped that way would compare as whole: two people sharing the printed digits would grade same at
# decisive, and a number against its own masked print distinct. A masked value is never compared here; it is
# flagged and read by hand at the digits printed (the registry kit's "same on printed digits").
# Chinese, Japanese and Korean pages also mask with a multiplication sign or a white circle, and
# Russian ones with the Cyrillic letter that looks like X (2026-12-29).
_MASK_ANY = re.compile("[*•●○…×]")
_MASK_X = re.compile("[xXхХ]{2,}")
_DIGIT_ANCHORS = ("cik", "tax", "inn", "ogrn", "idnumber", "npi", "ssn", "irs")


def masked(a, value):
    """Is this identifier value printed with a mask? Only identifier anchors carry one; X counts
    only as a run, and only in a digit-type number (an LEI or a Spanish NIE uses the letter)."""
    if a.kind != "identifier":
        return False
    v = ascii_form(value)
    return bool(_MASK_ANY.search(v)) or (a.key in _DIGIT_ANCHORS and bool(_MASK_X.search(v)))


def other_calendar(a, value):
    """Is this an ISO-shaped date whose year no Gregorian date here would carry? 1360-01-01 in the
    Solar Hijri calendar is 1981-03-21, so the two are one day and never evidence of two people. The
    value is flagged and read by hand; this check converts nothing."""
    v = ascii_form(value).strip()
    return a.kind == "date" and bool(_ISO_DATE.match(v)) and int(v[:4]) not in _GREGORIAN_YEARS


def _norm_value(a, scheme, value):
    """The comparable form of one value, or None when it cannot be compared."""
    v = (ascii_form(value) if a.kind in ("identifier", "date") else value or "").strip()
    if not v:
        return None
    k, kind = a.key, a.kind
    if k == "cik":
        d = _digits(v)
        return str(int(d)) if d else None
    if k in ("tax", "inn", "ogrn", "idnumber", "npi", "ssn", "irs"):
        return _digits(v) or None
    if k == "reg_company" and scheme == "USCC":
        return re.sub(r"[^0-9A-Za-z]", "", v).upper() or None
    if k == "reg_company" and scheme in ("JCN", "KR_BRN"):
        return _digits(v) or None
    if k == "reg_company" and scheme == "ANTALYA_TRADE_REGISTRY":
        m = re.match(r"\d+", v)
        return m.group(0) if m else None
    if k == "position_org":
        m = re.match(r"^(?:org=)?([OP]\d+)$", v)
        return m.group(1) if m else None
    if k in ("jurisdiction", "country", "nationality", "citizenship"):
        if v.casefold() in ("yes", "no", "inactive", "active") or not re.match(r"^[A-Za-z]{2}(\b|-)", v):
            return None
        country = v[:2].upper()
        sub = ""
        m = re.match(r"^[A-Za-z]{2}-([A-Z0-9]{2,3})$", v)
        if m:
            sub = m.group(1).upper()
        return country if k != "jurisdiction" else (country, sub)
    if k == "legalform":
        if v.upper() in _GLEIF_CATEGORIES:
            return None
        if re.fullmatch(r"[A-Z0-9]{4}", v):
            return ("elf", v)
        w = _LEGAL_FORM_WORDS.get(v.casefold())
        return ("word", w) if w else None
    if kind == "date":
        return v if _ISO_DATE.match(v) else None
    if kind == "address":
        return re.sub(r"\s+", " ", v.casefold()).strip(" ,")
    if kind == "name":
        p = names.parse(v, form_tokens=FORM_TOKENS, generic=GENERIC, role_tokens=ROLE_TOKENS)
        return (frozenset(p["core"]), frozenset(p["forms"]), frozenset(p["numerals"]),
                frozenset(p["role"]))
    if k == "position_title":
        return re.sub(r"\s+", " ", v.casefold())
    if k == "aggregator":
        return v
    if k == "wallet":
        return _norm_wallet(scheme, v)
    if k == "exchange_label":
        return re.sub(r"\s+", " ", v.casefold())
    return v.upper()


def _norm_wallet(scheme, v):
    """The comparable form of a wallet address in its namespace. An EVM address compares in
    lower case, so its two encodings (checksummed and lower) are one key; a mixed-case value
    that FAILS its EIP-55 checksum keeps its case, so `valid` rejects it and `_drop_invalid`
    records it (`ocr_variant` when one character off the other side's valid value). Other
    namespaces are case-sensitive and compare as written."""
    if scheme == "EVM":
        if not re.fullmatch(r"0x[0-9a-fA-F]{40}", v):
            return v
        hexpart = v[2:]
        if hexpart != hexpart.lower() and hexpart != hexpart.upper() and not _eip55_ok(v):
            return v
        return v.lower()
    return v


def _infer_chain(v):
    """The namespace a bare wallet address belongs to, from its shape; '' when unknown."""
    v = (v or "").strip()
    if re.fullmatch(r"0x[0-9a-fA-F]{40}", v):
        return "EVM"
    if re.fullmatch(r"T[1-9A-HJ-NP-Za-km-z]{33}", v):
        return "TRON"
    if re.fullmatch(r"(bc1[02-9ac-hj-np-z]{11,71}|[13][1-9A-HJ-NP-Za-km-z]{25,34})", v):
        return "BTC"
    if re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", v) and _b58_len(v) == 32:
        return "SOL"
    return ""


def _resolve(obs, family, flags):
    """(anchor, scheme) for one observation, or None (with the reason flagged where one is owed)."""
    prop, scheme = obs.prop, (obs.scheme or "").strip().upper()
    scheme = WALLET_CHAINS.get(scheme, scheme)
    if (prop in ("publicKey", "cryptoAddress") or SCHEMES.get(scheme) == "wallet") and not scheme:
        scheme = _infer_chain(obs.value)
        if not scheme:
            flags.append("wallet_chain_unknown")
            return None
    if prop in TOKEN_COLUMNS or (prop == "registrationNumber"):
        if not scheme:
            if prop == "external_ids":
                return None
            key = "n_number" if family == "Airplane" else "reg_bare"
            a = anchor(family, key)
            return (a, "") if a else None
        if _QUALIFIED_CIK.match(scheme):
            flags.append("qualified_cik")
            return None
        if scheme in UNMAPPED:
            flags.append("unmapped:" + scheme)
            return None
        key = SCHEMES.get(scheme)
        if key is None:
            # an unknown scheme on registrationNumber is a register this map does not know
            flags.append("unmapped:" + scheme)
            return None
        a = anchor(family, key)
        if a is None:
            flags.append("no_anchor:%s:%s" % (family, key))
            return None
        return (a, scheme if key in SCHEME_KEYED else "")
    if prop in COLUMNS:
        key = COLUMNS[prop]
        a = anchor(family, key)
        if a is None:
            flags.append("no_anchor:%s:%s" % (family, key))
            return None
        if key in SCHEME_KEYED:
            return (a, scheme or DEFAULT_SCHEME.get(key, ""))
        return (a, "")
    for a in anchors_for(family):
        if a.prop == prop and a.key not in ("reg_company", "reg_role", "reg_bare",
                                            "office_client", "n_number"):
            return (a, scheme if a.key in SCHEME_KEYED else "")
    flags.append("no_anchor:%s:%s" % (family, prop))
    return None


def normalize(obs, family):
    """(anchor key, scheme, comparable value) for one observation; one key per identifier
    from each of its encodings. None when the observation resolves to no anchor or no
    comparable value."""
    flags = []
    r = _resolve(obs, family, flags)
    if r is None:
        return None
    a, scheme = r
    if masked(a, obs.value) or other_calendar(a, obs.value):
        return None
    v = _norm_value(a, scheme, obs.value)
    if v is None:
        return None
    return (a.key, scheme, v)


# --- validity: the scheme's own check digit ------------------------------------

def _tckn_ok(s):
    if not re.fullmatch(r"[1-9]\d{10}", s):
        return False
    d = [int(c) for c in s]
    d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    return d[9] == d10 and d[10] == sum(d[:10]) % 10


def _lei_ok(s):
    if not re.fullmatch(r"[A-Z0-9]{18}\d{2}", s):
        return False
    return int("".join(str(int(c, 36)) for c in s)) % 97 == 1


def _inn_ok(s):
    d = [int(c) for c in s] if s.isdigit() else []
    if len(d) == 10:
        w = (2, 4, 10, 3, 5, 9, 4, 6, 8)
        return (sum(a * b for a, b in zip(w, d)) % 11) % 10 == d[9]
    if len(d) == 12:
        w1 = (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
        w2 = (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
        return ((sum(a * b for a, b in zip(w1, d)) % 11) % 10 == d[10]
                and (sum(a * b for a, b in zip(w2, d)) % 11) % 10 == d[11])
    return False


def _ogrn_ok(s):
    if not s.isdigit():
        return False
    if len(s) == 13:
        return int(s[:12]) % 11 % 10 == int(s[12])
    if len(s) == 15:
        return int(s[:14]) % 13 % 10 == int(s[14])
    return False


# China's Unified Social Credit Code (GB 32100-2015): 18 characters over 31 symbols (no I, O,
# S, V or Z); the last is the check character for weights 3^(i-1) mod 31.
_USCC_CHARS = "0123456789ABCDEFGHJKLMNPQRTUWXY"
_USCC_WEIGHTS = tuple(pow(3, i, 31) for i in range(17))


def _uscc_ok(s):
    if len(s) != 18 or any(c not in _USCC_CHARS for c in s):
        return False
    total = sum(_USCC_CHARS.index(c) * w for c, w in zip(s, _USCC_WEIGHTS))
    return _USCC_CHARS[(31 - total % 31) % 31] == s[17]


def _jcn_ok(s):
    """Japan's corporate number: 13 digits, the FIRST the check digit, 9 minus the sum of the
    other twelve weighted 1 and 2 alternately from the right, mod 9."""
    if not re.fullmatch(r"\d{13}", s):
        return False
    total = sum(int(d) * (1 if n % 2 else 2) for n, d in enumerate(reversed(s[1:]), start=1))
    return int(s[0]) == 9 - total % 9


def _kr_brn_ok(s):
    """Korea's business registration number: 10 digits, weights 1 3 7 1 3 7 1 3 5 and the
    carry of the ninth digit times 5."""
    if not re.fullmatch(r"\d{10}", s):
        return False
    d = [int(c) for c in s]
    total = sum(a * b for a, b in zip(d, (1, 3, 7, 1, 3, 7, 1, 3, 5))) + d[8] * 5 // 10
    return (10 - total % 10) % 10 == d[9]


# --- wallet addresses: each namespace's own check ------------------------------
# EVM: 20 bytes as 0x + 40 hex; a mixed-case value carries an EIP-55 checksum (the case of each
# hex letter follows the Keccak-256 hash of the lower-case address). Solana: a 32-byte Ed25519
# public key in base58, no checksum, so the whole test is the decode length. TRON: base58check,
# version byte 0x41 and a double-SHA-256 checksum. Bitcoin: base58check (legacy) or a bech32
# shape check. None of these needs a dependency; Keccak-f[1600] is the one piece the standard
# library lacks, so it is written out below (checked against the EIP-55 test vectors).

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_B58_INDEX = {c: i for i, c in enumerate(_B58)}
_KECCAK_RC = (
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
)
_KECCAK_ROT = (
    (0, 36, 3, 41, 18), (1, 44, 10, 45, 2), (62, 6, 43, 15, 61), (28, 55, 25, 21, 56),
    (27, 20, 39, 8, 14),
)
_MASK64 = (1 << 64) - 1


def _rol64(x, n):
    n %= 64
    return ((x << n) | (x >> (64 - n))) & _MASK64 if n else x


def _keccak_f(lanes):
    for rc in _KECCAK_RC:
        c = [lanes[x][0] ^ lanes[x][1] ^ lanes[x][2] ^ lanes[x][3] ^ lanes[x][4] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rol64(c[(x + 1) % 5], 1) for x in range(5)]
        lanes = [[lanes[x][y] ^ d[x] for y in range(5)] for x in range(5)]
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                b[y][(2 * x + 3 * y) % 5] = _rol64(lanes[x][y], _KECCAK_ROT[x][y])
        lanes = [[b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y]) for y in range(5)]
                 for x in range(5)]
        lanes[0][0] ^= rc
    return lanes


def keccak256(data):
    """Keccak-256 (the pre-standard padding Ethereum uses), as 32 bytes."""
    rate = 136
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate:
        padded.append(0x00)
    padded[-1] |= 0x80
    lanes = [[0] * 5 for _ in range(5)]
    for off in range(0, len(padded), rate):
        block = padded[off:off + rate]
        for i in range(rate // 8):
            x, y = i % 5, i // 5
            lanes[x][y] ^= int.from_bytes(block[8 * i:8 * i + 8], "little")
        lanes = _keccak_f(lanes)
    out = bytearray()
    for i in range(4):
        out += lanes[i % 5][i // 5].to_bytes(8, "little")
    return bytes(out)


def _eip55_ok(addr):
    """True when a mixed-case EVM address carries the checksum its hex letters encode."""
    hexpart = addr[2:]
    digest = keccak256(hexpart.lower().encode("ascii")).hex()
    for ch, nib in zip(hexpart, digest):
        if ch.isalpha() and (ch.upper() if int(nib, 16) >= 8 else ch.lower()) != ch:
            return False
    return True


def _b58_decode(s):
    n = 0
    for ch in s:
        i = _B58_INDEX.get(ch)
        if i is None:
            return None
        n = n * 58 + i
    body = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    return b"\x00" * (len(s) - len(s.lstrip("1"))) + body


def _b58_len(s):
    b = _b58_decode(s)
    return -1 if b is None else len(b)


def _b58check_ok(s, version):
    import hashlib
    b = _b58_decode(s)
    if b is None or len(b) != 25 or b[0] != version:
        return False
    return hashlib.sha256(hashlib.sha256(b[:21]).digest()).digest()[:4] == b[21:]


def _evm_ok(s):
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", s):
        return False
    hexpart = s[2:]
    if hexpart == hexpart.lower() or hexpart == hexpart.upper():
        return True
    return _eip55_ok(s)


def _sol_ok(s):
    return bool(re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", s)) and _b58_len(s) == 32


def _tron_ok(s):
    return s.startswith("T") and _b58check_ok(s, 0x41)


def _btc_ok(s):
    if re.fullmatch(r"bc1[02-9ac-hj-np-z]{11,71}", s):
        return True
    return bool(re.fullmatch(r"[13][1-9A-HJ-NP-Za-km-z]{25,34}", s)) and (
        _b58check_ok(s, 0x00) or _b58check_ok(s, 0x05))


VALIDATORS = {
    ("idnumber", "TR"): _tckn_ok,
    ("lei", ""): _lei_ok,
    ("inn", ""): _inn_ok,
    ("ogrn", ""): _ogrn_ok,
    ("reg_company", "USCC"): _uscc_ok,
    ("reg_company", "JCN"): _jcn_ok,
    ("reg_company", "KR_BRN"): _kr_brn_ok,
    ("cik", ""): lambda s: bool(s) and s.isdigit(),
    ("tax", "EIN"): lambda s: bool(re.fullmatch(r"\d{9}", s)),
    ("uei", ""): lambda s: bool(re.fullmatch(r"[A-Z0-9]{12}", s)),
    ("wallet", "EVM"): _evm_ok,
    ("wallet", "SOL"): _sol_ok,
    ("wallet", "TRON"): _tron_ok,
    ("wallet", "BTC"): _btc_ok,
}


def valid(key, scheme, value):
    """Does a normalized value pass its scheme's own check? Schemes without a check pass on
    a non-empty value."""
    f = VALIDATORS.get((key, scheme))
    if f is None:
        return bool(value)
    return f(value)


def _hamming(a, b):
    return sum(x != y for x, y in zip(a, b)) if len(a) == len(b) else 99


# --- the grade --------------------------------------------------------------

def _collect(obs_list, family, flags):
    """{(anchor key, scheme): [(value, tie ceiling, obs)]} for one side."""
    out = {}
    for o in obs_list:
        if o.tie not in TIES:
            raise ValueError("unknown tie %r; one of %s" % (o.tie, ", ".join(TIES)))
        r = _resolve(o, family, flags)
        if r is None:
            continue
        a, scheme = r
        if a.key == "lei" and (o.meta.get("category") or "").upper() == "BRANCH":
            flags.append("branch_lei")
            continue
        if masked(a, o.value):
            flags.append("masked:" + a.key)
            continue
        if other_calendar(a, o.value):
            flags.append("calendar:" + a.key)
            continue
        v = _norm_value(a, scheme, o.value)
        if v is None:
            continue
        out.setdefault((a.key, scheme), []).append((v, TIES[o.tie], o))
    return out


def _drop_invalid(side, other, flags):
    """Values that fail their check are dropped; one a digit off a valid value on the other
    side is an OCR variant (flagged, never a second identity)."""
    for (key, scheme), vals in list(side.items()):
        kept = []
        for v, ceil, o in vals:
            if not isinstance(v, str) or valid(key, scheme, v):
                kept.append((v, ceil, o))
                continue
            others = [ov for ov, _, _ in other.get((key, scheme), []) if isinstance(ov, str)
                      and valid(key, scheme, ov)]
            fold = (lambda s: s.lower()) if key == "wallet" and scheme == "EVM" else (lambda s: s)
            if any(_hamming(fold(v), fold(ov)) == 1 for ov in others):
                flags.append("ocr_variant")
            else:
                flags.append("invalid:" + key)
        if kept:
            side[(key, scheme)] = kept
        else:
            del side[(key, scheme)]


def _names_agree(nk_a, nk_b, family):
    if family == "Security":
        return nk_a == nk_b
    core_a, forms_a, num_a, role_a = nk_a
    core_b, forms_b, num_b, role_b = nk_b
    if forms_a and forms_b and forms_a != forms_b:
        return False
    if num_a != num_b or role_a != role_b:
        return False
    if core_a == core_b:
        return bool(core_a)
    small, big = (core_a, core_b) if len(core_a) < len(core_b) else (core_b, core_a)
    return bool(small) and small < big and bool(small - STOPLIST)


def _name_grade(a_vals, b_vals, family, anc):
    """(direction, strength, a, b) for the name anchor, or None."""
    for va, ca, _ in a_vals:
        for vb, cb, _ in b_vals:
            if _names_agree(va, vb, family):
                return (SAME, min(anc.agree, ca, cb), va, vb)
    if family == "Security" and anc.disagree:
        va, ca, _ = a_vals[0]
        vb, cb, _ = b_vals[0]
        if va[1] != vb[1] or va[2] != vb[2]:
            return (DISTINCT, min(anc.disagree, ca, cb), va, vb)
    return None


def _address_grade(a_vals, b_vals, family, anc, names_agree):
    if not names_agree:
        return None
    a_ok = [(v, c, o) for v, c, o in a_vals if (o.meta.get("class") or "") in _COUNTING_CLASSES]
    b_ok = [(v, c, o) for v, c, o in b_vals if (o.meta.get("class") or "") in _COUNTING_CLASSES]
    if not a_ok or not b_ok:
        return None
    for va, ca, oa in a_ok:
        for vb, cb, ob in b_ok:
            if va == vb:
                return (SAME, min(anc.agree, ca, cb), va, vb)
    if family == "LegalEntity":
        for va, ca, oa in a_ok:
            for vb, cb, ob in b_ok:
                if oa.as_of and oa.as_of == ob.as_of:
                    return (DISTINCT, min(anc.disagree, ca, cb), va, vb)
    return None


def _jurisdiction_grade(a_vals, b_vals, anc):
    for (ca_, sa), ta, _ in a_vals:
        for (cb_, sb), tb, _ in b_vals:
            if ca_ == cb_ and (not sa or not sb or sa == sb):
                return (SAME, min(anc.agree, ta, tb), ca_ + ("-" + sa if sa else ""),
                        cb_ + ("-" + sb if sb else "")) if anc.agree else None
    (ca_, sa), ta, _ = a_vals[0]
    (cb_, sb), tb, _ = b_vals[0]
    return (DISTINCT, min(anc.disagree, ta, tb), ca_ + ("-" + sa if sa else ""),
            cb_ + ("-" + sb if sb else ""))


def _legalform_grade(a_vals, b_vals, anc):
    for (ea, va), ta, _ in a_vals:
        for (eb, vb), tb, _ in b_vals:
            if ea != eb:
                continue
            if va == vb:
                return (SAME, min(anc.agree, ta, tb), va, vb) if anc.agree else None
            return (DISTINCT, min(anc.disagree, ta, tb), va, vb)
    return None


def _n_number_grade(a_vals, b_vals, anc):
    for va, ca, oa in a_vals:
        for vb, cb, ob in b_vals:
            if va == vb:
                dated = bool(oa.as_of) and oa.as_of == ob.as_of
                return (SAME, min(anc.agree if dated else CORROBORATION, ca, cb), va, vb)
    return None


def _plain_grade(a_vals, b_vals, anc):
    for va, ca, _ in a_vals:
        for vb, cb, _ in b_vals:
            if va == vb:
                s = min(anc.agree, ca, cb)
                return (SAME, s, va, vb) if s else None
    va, ca, _ = a_vals[0]
    vb, cb, _ = b_vals[0]
    s = min(anc.disagree, ca, cb)
    return (DISTINCT, s, va, vb) if s else None


def _fmt(v):
    if isinstance(v, tuple) and len(v) == 4 and isinstance(v[0], frozenset):
        return " ".join(sorted(v[0]))
    return str(v)


def grade(obs_a, obs_b, family):
    """Grade what two records' anchors can support: a direction (same, distinct, none,
    conflict) and a strength (decisive, corroboration, lead). Never a merge decision."""
    if family not in FAMILIES:
        raise ValueError("unknown family %r; one of %s" % (family, ", ".join(FAMILIES)))
    flags = []
    side_a = _collect(list(obs_a), family, flags)
    side_b = _collect(list(obs_b), family, flags)
    _drop_invalid(side_a, side_b, flags)
    _drop_invalid(side_b, side_a, flags)

    results = []
    names_agree = False
    name_key = ("name", "")
    if name_key in side_a and name_key in side_b:
        r = _name_grade(side_a[name_key], side_b[name_key], family, anchor(family, "name"))
        if r:
            results.append(AnchorResult("name", "", r[0], r[1], _fmt(r[2]), _fmt(r[3])))
            names_agree = r[0] == SAME

    for key in sorted(set(side_a) & set(side_b)):
        k, scheme = key
        if k == "name":
            continue
        anc = anchor(family, k)
        a_vals, b_vals = side_a[key], side_b[key]
        if k == "address":
            r = _address_grade(a_vals, b_vals, family, anc, names_agree)
        elif k == "jurisdiction":
            r = _jurisdiction_grade(a_vals, b_vals, anc)
        elif k == "legalform":
            r = _legalform_grade(a_vals, b_vals, anc)
        elif k == "n_number":
            r = _n_number_grade(a_vals, b_vals, anc)
        else:
            r = _plain_grade(a_vals, b_vals, anc)
        if r and r[1]:
            results.append(AnchorResult(k, scheme, r[0], r[1], _fmt(r[2]), _fmt(r[3])))

    # a post is the organization plus the title: both agreeing is decisive for the post
    if family == "Position":
        got = {(r.key, r.direction) for r in results}
        if ("position_org", SAME) in got and ("position_title", SAME) in got:
            results.append(AnchorResult("position_org+position_title", "", SAME, DECISIVE, "", ""))

    same = max((r.strength for r in results if r.direction == SAME), default=NOTHING)
    dist = max((r.strength for r in results if r.direction == DISTINCT), default=NOTHING)
    if same == DECISIVE and dist >= CORROBORATION:
        direction, strength = CONFLICT, DECISIVE
    elif dist == DECISIVE:
        direction, strength = DISTINCT, DECISIVE
    elif same and dist and same == dist:
        direction, strength = CONFLICT, same
    elif same > dist:
        direction, strength = SAME, same
    elif dist > same:
        direction, strength = DISTINCT, dist
    else:
        direction, strength = NONE, NOTHING
    return Grade(direction, strength, tuple(results), tuple(sorted(set(flags))))


# --- near_miss's view: which tokens index, and which may LINK --------------------

def column_anchor(family, column):
    """The anchor a canon identifier column feeds in a family, or None."""
    key = COLUMNS.get(column)
    return anchor(family, key) if key else None


def token_anchor(family, column, scheme):
    """The anchor a KEY:VALUE token in a token column feeds, or None (bare, qualified, unmapped)."""
    flags = []
    r = _resolve(Obs(prop=column, value="x", scheme=scheme), family, flags)
    return r[0] if r else None


def id_key(family, column, scheme, value):
    """One index key per identifier from any of its encodings: ``(anchor key, scheme, value)``
    or None. ``column`` is a canon identifier column or a token column with ``scheme``."""
    return normalize(Obs(prop=column, value=value, scheme=scheme), family)


def can_link(family, key):
    """Only an anchor whose agreement is decisive may LINK (the near-miss check hard-ID rule)."""
    a = anchor(family, key)
    return bool(a) and a.agree == DECISIVE and a.kind == "identifier"


# --- the rendered doc -----------------------------------------------------------

def _esc(s):
    return (s or "").replace("|", "\\|")


def render():
    out = []
    w = out.append
    w("# Identity anchors per FtM schema")
    w("")
    w("<!-- Generated by wt/graph/anchor_taxonomy.py (py -3.13 -m wt.graph.anchor_taxonomy --write). "
      "Edit the module, then regenerate; tests/test_anchor_taxonomy.py fails when this file differs. -->")
    w("")
    w("The ranked list of identifiers that resolve each kind of entity, what agreement and disagreement on "
      "each may prove, and how an identifier's tie to a name caps that. "
      "The "
      "entity-resolution procedure reads its verify-tier anchors and their ceilings from here; "
      "`wt/graph/near_miss.py` reads its identifier list, encodings and LINK-capable anchors from here. "
      "A grade is what a pair's anchors can support. It is never a merge decision: a name match alone "
      "is never merge evidence, no merge happens outside the entity-resolution procedure, spine-family "
      "pairs are presumed distinct until a filing proves otherwise, and adjudication is never automatic "
      "(the autonomy boundary).")
    w("")
    w("## The grade")
    w("")
    w("| Strength | Meaning |")
    w("|---|---|")
    w("| decisive | on its own, enough to carry the verify tier of the procedure; near_miss turns a "
      "same-at-decisive grade into LINK only when the names agree |")
    w("| corroboration | supports a call that a decisive anchor or a primary filing carries; never carries one |")
    w("| lead | a reason to look; proves nothing |")
    w("")
    w("Directions: same, distinct, none, conflict. For each anchor both records carry, the grade is the "
      "lowest of three ceilings, the rank's ceiling for that direction and the tie ceiling of each side. "
      "Over the pair: a value that fails its scheme's check digit is dropped, and one a digit off a valid "
      "value on the other side is an OCR variant (`ocr_variant`), never a second identity; a decisive "
      "agreement with any disagreement at corroboration or above grades conflict; a decisive disagreement "
      "grades distinct whatever agrees below it; otherwise the strongest grade wins, and same against "
      "distinct at equal strength is conflict at that strength; with nothing comparable, none.")
    w("")
    w("Names enter at lead: equal cores, or one core inside the other, agree; a numeral, series, "
      "legal-form or role token difference is no agreement; disagreement proves nothing. Name agreement "
      "gates address.")
    w("")
    w("## The tie")
    w("")
    w("| Tie | Meaning | Ceiling |")
    w("|---|---|---|")
    for tie, ceil in TIES.items():
        w("| %s | %s | %s |" % (tie, _esc(TIE_TEXT[tie]), STRENGTH_NAMES[ceil]))
    w("")
    w("A number printed beside one name on %d or more separate records, and beside one other name exactly "
      "once, belongs to the first name (`printed_majority`) and proves nothing for the second "
      "(`printed_minority`); any other split stays unresolved. \"Every printing\" is scoped to the corpus "
      "read; `printing_tie()` computes it from a key table. A canon value with an `id_provenance` entry is "
      "graded at its recorded tie; one without an entry is graded decisive, and the exception the repo "
      "already names, an id assigned by exact-name match, rides on the procedure's near-neighbour check "
      "until its entry is written." % MAJORITY_MIN)
    w("")
    w("## Address")
    w("")
    w("An address answers two questions. Same entity: for two records whose names already agree, a shared "
      "address at building level or finer is corroboration, unless it is a commodity address; it never grades "
      "same when the names disagree, and five businesses at one address are five businesses. Tied to whom: an "
      "entity registered at a person's home or a controller's office is tied to that person or controller, "
      "and the tie grows with each of the controller's entities found there; that is evidence for an edge, "
      "recorded beside the grade and never folded into it. The count of nodes at an address does not decide "
      "its weight; who shares it does.")
    w("")
    w("| Class | Example | Same entity (names agree) | Tie to a controller |")
    w("|---|---|---|---|")
    w("| premises | a residence or the entity's own office, building level or finer | corroboration | corroboration |")
    w("| controller_office | a sponsor's headquarters; a corporate-services office; a prolific owner's office | corroboration | corroboration, stronger with each entity found there |")
    w("| commodity | a registered agent or registered-office provider, a virtual office, a mail drop | nothing | nothing |")
    w("| unresolved | a street with no number, a city alone | nothing | lead |")
    w("")
    for fam in FAMILIES:
        title = {"LegalEntity": "Company, Organization, PublicBody"}.get(fam, fam)
        w("## %s" % title)
        w("")
        w("| Rank | Anchor | Schema:property | Agree | Disagree | Unique within; what it identifies | Canon today | Worked case | Rule |")
        w("|---|---|---|---|---|---|---|---|---|")
        for a in anchors_for(fam):
            sp = "`%s:%s`" % (a.schema, a.prop) if a.prop else "(no FtM property)"
            w("| %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                a.rank, a.key, sp, STRENGTH_NAMES[a.agree], STRENGTH_NAMES[a.disagree],
                _esc(a.scope), _esc(a.canon), _esc(a.case), _esc(a.rule)))
        w("")
    w("## Encodings")
    w("")
    w("Both separators parse everywhere (`KEY:VALUE` and `KEY=VALUE`); keys case-fold. One identifier "
      "parses to one key from each of its encodings. A bare `registrationNumber` token is lead and never "
      "labelled CIK (an N-number on an aircraft). A scheme the map does not know is no anchor "
      "(`unmapped`), so a number that repeats across issuers, such as a German HRB number without its "
      "register court, compares only once the court is part of the scheme. A value printed with a mask "
      "(stars, bullets, an ellipsis, or a run of X in a digit-type number) is never compared and gives "
      "near_miss no index key: it is flagged `masked` and read by hand at the digits printed.")
    w("")
    w("| Canon column | Anchor |")
    w("|---|---|")
    for col, key in COLUMNS.items():
        w("| `%s` | %s |" % (col, key))
    w("")
    w("| Scheme key | Anchor |")
    w("|---|---|")
    for s in sorted(SCHEMES):
        w("| `%s` | %s |" % (s, SCHEMES[s]))
    w("")
    w("| Unmapped scheme | Reason |")
    w("|---|---|")
    for s in sorted(UNMAPPED):
        w("| `%s` | %s |" % (s, _esc(UNMAPPED[s])))
    w("")
    w("## Per-identifier provenance")
    w("")
    w("Canon's `%s` column records how each identifier value was tied to the name, by which job "
      "and on what date. One entry per value, `;`-separated: `<column>:<value as the cell holds it> "
      "tie=<tie> job=<JOB> date=<YYYY-MM-DD> [src=S###]`. The tie is one of the vocabulary above "
      "(never `%s`); `row_observations()` reads it, so the grade on that value takes the tie's "
      "ceiling. A value with no entry keeps `%s`." % (PROVENANCE_COLUMN, CANON_COLUMN, CANON_COLUMN))
    w("")
    return "\n".join(out) + "\n"


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--write"]:
        DOC_PATH.write_text(render(), encoding="utf-8", newline="\n")
        print("wrote %s" % DOC_PATH)
        return 0
    if argv == ["--check"]:
        same = DOC_PATH.exists() and DOC_PATH.read_text(encoding="utf-8") == render()
        print("docs/ER_Anchor_Taxonomy.md %s" % ("is a fresh render" if same else "DIFFERS from render()"))
        return 0 if same else 1
    print("usage: py -3.13 -m wt.graph.anchor_taxonomy --write | --check")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

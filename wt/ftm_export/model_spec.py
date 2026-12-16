"""The SIGNED canon->FtM schema map as data (docs/FtM_Schema_Map_2026-06-15.md).

This is the design intent transcribed to code; the INSTALLED followthemoney model
is the source of truth at validate time (live_gate + validate re-check every term).
PURE DATA + small deterministic helpers -- no `followthemoney` import, so the
projector runs on plain `py -3.13` and offline tests need no FtM env.

Every FtM term below is also collected in GATE_SCHEMATA / GATE_PROPS /
GATE_EDGE_ENDPOINTS so the live gate validates the whole map in one pass.
"""
from __future__ import annotations

import re

# --- node schema split (map section 1) ---------------------------------------
# CIK present => Company ; classification=government => PublicBody ; else Organization.
# (gov set mirrors wt.dossier.classify.GOV_CLASSIFICATIONS, canon's live values.)
GOV_CLASSIFICATIONS = frozenset(
    {"gov_entity", "government", "government_body", "foreign_gov_entity"})
# Organizations that stay Organization even when canon carries an ownership edge into them
# the installed model describes Organization as an entity that
# "cannot be owned by another", naming charities and foundations; political bodies and
# unions are the same kind. Their ownership edges project as UnknownLink, never Ownership.
UNOWNABLE_CLASSIFICATIONS = frozenset({
    "nonprofit", "nonprofit_501c", "political_committee", "political_party",
    "political_org", "labor_union", "advocacy_ngo"})

# --- security tri-split (map section 1a) -------------------------------------
# Deterministic, first match wins; ambiguous -> Asset + review=1.
_BANKACCT_RE = re.compile(
    r"\b(bank|brokerage|cash|ira|401\s*\(?k\)?|checking|savings|"
    r"money\s*market)\b|account\b", re.IGNORECASE)
_SECURITY_RE = re.compile(
    r"\b(common\s*stock|shares?|bond|notes?|pfd|preferred|fund|"
    r"units?|class\s+[a-z]\b|etf|trust\s+units)\b", re.IGNORECASE)
# the share-class suffix is the UPPERCASE token " COM" (e.g. "MSFT CORP COM");
# case-sensitive so dotcom company names ("Example com Inc") do not false-match.
_COM_SUFFIX_RE = re.compile(r"\bCOM\b")
_REALESTATE_RE = re.compile(
    r"\b(real\s*estate|property|land|residence|acres?|parcel|ranch|farm|"
    r"realty|llc[- ]held)\b", re.IGNORECASE)


# FtM schemas canon stores in the Security bucket by an explicit subtype_legacy, never by a name
# regex, each checked ahead of the account and keyword regexes (first match wins):
#   aircraft: a physical asset, as RealEstate is, so no Security
#     node such as an aircraft maker's BOND is mis-routed; the N-number rides the native
#     `registrationNumber` (identifier) key.
#   crypto_wallet (map 1a amended): a held account, ahead of the account
#     regex so "Exchange Account" lands on CryptoWallet (publicKey, blockchain, managingExchange).
#   license (map 1a amended): a licence, FtM `License` (extends Contract,
#     extends Asset); the exact value, so an Organization typed `licensing` never matches.
# wt/questions reads the same map, so a question's `schema:License` need is a type canon holds.
SUBTYPE_SCHEMAS = {"aircraft": "Airplane", "crypto_wallet": "CryptoWallet", "license": "License"}


def security_schema(name: str, subtype: str, has_ticker: bool):
    """canon Security -> (FtM schema, review_flag). first match wins."""
    blob = f"{name or ''} {subtype or ''}"
    by_subtype = SUBTYPE_SCHEMAS.get((subtype or "").strip().lower())
    if by_subtype:
        return by_subtype, False
    if _BANKACCT_RE.search(blob):
        return "BankAccount", False
    if has_ticker or _SECURITY_RE.search(blob) or _COM_SUFFIX_RE.search(name or ""):
        return "Security", False
    if _REALESTATE_RE.search(blob):
        return "RealEstate", False
    return "Asset", True       # generic fallback, flagged


# --- office-holding classifier (map section 3, decision #4) -------------------
# Order: post node -> Occupancy ; director role -> Directorship ;
#        employment role -> Employment ; named-office role -> Occupancy ;
#        else -> Membership(+review). Matching is case-insensitive substring.
DIRECTOR_ROLE_TOKENS = (
    "director", "board", "trustee", "chair of the board", "chairman",
    "chairwoman", "board member")
EMPLOYMENT_ROLE_TOKENS = (
    "ceo", "cfo", "coo", "president", "managing director", "partner",
    "principal", "counsel", "analyst", "employee", "officer", "executive",
    "manager", "vice president", "general counsel")
NAMED_OFFICE_TOKENS = (
    "secretary", "deputy secretary", "under secretary", "administrator",
    "commissioner", "director of", "chair of", "senate_confirmed",
    "officeholder", "overseer")


def office_edge_schema(role: str, has_post_node: bool):
    """(FtM edge schema, review_flag) for an office-holding canon edge.

    has_post_node: the edge's `post` column references a canon Position node.
    """
    if has_post_node:
        return "Occupancy", False
    r = (role or "").strip().lower()
    if not r:
        return "Membership", True            # role-less hotspot -> flagged
    if any(t in r for t in DIRECTOR_ROLE_TOKENS):
        return "Directorship", False
    if any(t in r for t in EMPLOYMENT_ROLE_TOKENS):
        return "Employment", False
    if any(t in r for t in NAMED_OFFICE_TOKENS):
        return "Occupancy", False            # materialize Position from role
    return "Membership", True


# Deal -> Event (map section 1b, decision #7). Incoming PARTICIPATED_IN / SIGNED /
# FACILITATED edges fold into the Event's `involved` list instead of projecting as
# separate FtM edge entities; the deal node itself becomes one Event.
DEAL_INVOLVE_VERBS = frozenset({"PARTICIPATED_IN", "SIGNED", "FACILITATED"})

OFFICE_VERBS = frozenset(
    {"HELD_POSITION_AT", "HOLDS_POSITION", "RESIGNED", "FIRED"})
# HELD_POSITION_AT / RESIGNED / FIRED are FORMER (endDate semantics); HOLDS is current.
# FIRED joined on an earlier job, whose vocabulary row names the office-holding route.
FORMER_OFFICE_VERBS = frozenset({"HELD_POSITION_AT", "RESIGNED", "FIRED"})

# FtM edge endpoint props per schema (verified against installed model).
EDGE_ENDPOINTS = {
    "Ownership": ("owner", "asset"),
    "Directorship": ("director", "organization"),
    "Employment": ("employee", "employer"),
    "Occupancy": ("holder", "post"),
    "Membership": ("member", "organization"),
    "Payment": ("payer", "beneficiary"),
    "Representation": ("agent", "client"),
    "UnknownLink": ("subject", "object"),
    "Succession": ("predecessor", "successor"),
    # each read from docs/ftm_model_reference.md (v4.9.2)
    "Family": ("person", "relative"),
    "Associate": ("person", "associate"),
    "Documentation": ("document", "entity"),
    # read from docs/ftm_model_reference.md (v4.9.2)
    "Debt": ("debtor", "creditor"),
    "CourtCaseParty": ("party", "case"),
    # read from docs/ftm_model_reference.md (v4.9.2) and the installed model
    "ContractAward": ("contract", "supplier"),
}

# Which edge schemas carry status / role in the INSTALLED model (verified via
# tools/ftm/schema_lookup.py against followthemoney==4.9.2, 2026-06-20).
# Payment (Interval,Value) carries NEITHER. Occupancy carries status but NOT role
# (its status is emitted in the Occupancy branch; the role survives as the
# materialized Position name). UnknownLink carries both, but its role already holds
# the verb, so it is excluded from the role-from-column emit.
# Documentation extends Interest and carries both; Family and
# Associate carry neither, and the kin or association word rides
# Family/Associate:relationship instead.
# CourtCaseParty extends Interest and carries both; Debt (Interval, Value) carries neither
# (docs/ftm_model_reference.md). ContractAward extends Interest and
# Value and carries both.
EDGE_STATUS_SCHEMAS = frozenset({
    "Ownership", "Directorship", "Employment", "Membership", "Representation",
    "UnknownLink", "Occupancy", "Documentation", "CourtCaseParty", "ContractAward"})
EDGE_ROLE_SCHEMAS = frozenset({
    "Ownership", "Directorship", "Employment", "Membership", "Representation",
    "Documentation", "CourtCaseParty", "ContractAward"})

# --- verb -> edge map + polarity (map section 3) -----------------------------
# polarity FORWARD: ftm_source = canon source ; INVERT: ftm_source = canon target.
OWNERSHIP_VERBS = frozenset({
    "FORMER_BENEFICIAL_OWNER", "HOLDS_ASSET", "HOLDS_INTEREST_IN",
    "SPOUSE_HOLDS_ASSET", "OWNS", "CONTROLS", "HOLDS", "ACQUIRED",
    # section 4 rule (a): the vocabulary rows name Ownership,
    # owner -> asset as stored
    "BENEFICIAL_OWNER", "FORMERLY_OWNED", "LIMITED_PARTNER_OF"})
# FORMER/DIVESTED set Interval:endDate (former ownership).
FORMER_OWNERSHIP_VERBS = frozenset({"FORMER_BENEFICIAL_OWNER", "FORMERLY_OWNED"})
# canon stores the owned end first (company -> fund): owner = target (the vocabulary row's ftm_direction is `invert`). SUBSIDIARY_OF (child -> parent
# stored, the parent owns the child) joined on an earlier job, finding F-canary.
OWNERSHIP_INVERT_VERBS = frozenset({"PORTFOLIO_COMPANY_OF", "SUBSIDIARY_OF"})
# leaf "X UNDERLYING_ASSET_OF Y" => Y owns X => owner=target, asset=source (INVERT)
LEAF_OWNERSHIP_VERBS = frozenset({"UNDERLYING_ASSET_OF"})

# Monetary: donor->committee is FORWARD (payer=source); RECEIVED_COMPENSATION is
# INVERT (our recipient is the beneficiary). DONATED_TO is now NAMED in the signed
# map (amendment #6, 2026-06-16): DONATED_TO -> Payment, donor=payer, no invert,
# amount/currency typed -- map-sanctioned, no longer a gap.
PAYMENT_FORWARD_VERBS = frozenset(
    {"DONATED_TO", "CONTRIBUTED_TO", "MADE_CONTRIBUTION"})
PAYMENT_INVERT_VERBS = frozenset({"RECEIVED_COMPENSATION"})
# Donation verbs map-sanctioned by amendment #6 (audit-trail flag, not a gap).
MAP_GAP_VERBS = frozenset({"DONATED_TO", "CONTRIBUTED_TO", "MADE_CONTRIBUTION"})

REPRESENTATION_INVERT_VERBS = frozenset({"REPRESENTED_BY"})
# agent -> client as stored (section 4 rule (a)). REGISTERED_FARA_FOR
# (registrant -> foreign principal stored) joined on an earlier job, F-canary.
REPRESENTATION_FORWARD_VERBS = frozenset({"LOBBIED_FOR", "REGISTERED_AGENT", "REGISTERED_FARA_FOR"})

# Debt: debtor -> creditor as stored. The edge's role
# (`borrower`) has no home: Debt carries no role in the installed model.
DEBT_VERBS = frozenset({"HAS_LIABILITY_WITH"})

# Court parties: party -> case as stored (decided under
# Lock 6). A canon Event node is a case node, projected as CourtCase, when its subtype_legacy
# is in CASE_SUBTYPES or it is the target of one of these verbs from a non-Event source
# (project.py). An edge whose target is no CourtCase keeps UnknownLink by the range guard.
COURT_PARTY_VERBS = frozenset({"DEFENDANT", "PLAINTIFF", "PARTY_TO", "ARGUED_IN"})
CASE_SUBTYPES = frozenset({"litigation"})

# Licences (map 1a and 3 amended, under North Star Lock 6). The issuer
# (issuer -> licence as stored) folds into `License:authority` (range LegalEntity), as a current
# wallet owner folds into CryptoWallet:holder; the edge's startDate becomes `License:contractDate`
# and its endDate, which License cannot carry in 4.9.2, degrades into `License:description`. An
# issuer edge that misses (target not a License, source outside LegalEntity) is an UnknownLink.
LICENSE_ISSUER_VERBS = frozenset({"LICENSOR_OF"})
# The holder (holder -> licence as stored) is a ContractAward, whose declared endpoints run
# contract -> supplier, so the route inverts: contract = canon target, supplier = canon source.
LICENSE_HOLDER_VERBS = frozenset({"LICENSEE_OF"})
# Contract awards. Canon holds no Contract node, so an
# awarder -> recipient edge becomes a ContractAward only when its notes name one federal award: one
# `piid=` value and one /award/CONT_AWD_... address whose id carries that PIID (project.federal_award).
# The Contract is then materialized once per award id. The verb alone never opens the route, and
# CONTRACTED_WITH is not routed.
AWARD_VERBS = frozenset({"AWARDED_TO"})
# an organizer of an event (organizer -> event as stored)
# folds into the target Event's own `organizer` property (range LegalEntity), as an issuer
# folds into License:authority. A miss is an UnknownLink: a source outside LegalEntity is
# flagged RANGE_TO_UNKNOWNLINK:Event:organizer, and any other target, a CourtCase included,
# takes the plain UnknownLink. ORGANIZER_OF, the formation-filing sense, is not one of these.
EVENT_ORGANIZER_VERBS = frozenset({"ORGANIZED_EVENT"})

# Directorship: director -> organization (rule (a)). MANAGED_BY is
# stored fund -> manager, so the manager (target) is the director.
DIRECTORSHIP_VERBS = frozenset({"GENERAL_PARTNER_OF", "TRUSTEE_OF"})
DIRECTORSHIP_INVERT_VERBS = frozenset({"MANAGED_BY"})

# Documentation: FtM document -> entity, canon stores entity -> document, so the document
# (target) is the FtM source. Only an edge whose target projects as a Document takes the
# route; the range guard sends any other target to UnknownLink.
DOCUMENTATION_INVERT_VERBS = frozenset(
    {"NAMED_IN", "REFERENCED_IN", "AUTHORED", "CONTRIBUTING_AUTHOR", "INCLUDED_IN"})

# Person-to-person kinship and association: Person at both ends; the edge's role (the kin term or the association word) rides
# the schema's `relationship` property. FAMILY_OF exports INVERT (the canon target is
# Family:person, the canon source Family:relative), because the kin term names what the
# subject is to the target and FtM reads it from the person's side; ASSOCIATE_OF stays
# forward.
FAMILY_VERBS = frozenset({"FAMILY_OF"})
ASSOCIATE_VERBS = frozenset({"ASSOCIATE_OF"})

# Accountability / no-native-schema verbs -> UnknownLink (verb in role). Anything
# not classified anywhere else also falls here as [VERB_UNMAPPED].
UNKNOWNLINK_VERBS = frozenset({
    "ORGANIZED_EVENT",          # its UnknownLink when the target is not an Event
    "HAS_AGREEMENT_WITH", "TRANSACTED_WITH", "HAS_CONFLICT_WITH", "INVESTIGATED",
    "PARTICIPATED_IN", "ADVOCATED_FOR", "REFERENCED_IN", "CRITICIZED", "ADVISES",
    "SUPPORTED", "OPPOSED", "ACTED_AGAINST", "FACILITATED", "CAUSED",
    "TRADED_AHEAD_OF", "DEFENDED", "RULED_ON", "FOUNDED", "DIVESTED_TO",
    "APPOINTED", "CONTRACTED_WITH", "RELATED_TO", "NOMINATED",
    # a formation filing's organizer or incorporator; the reference's Directorship has no
    # description and names governance props only, so no FtM edge fits
    "ORGANIZER_OF"})

# Verbs flagged as a known map ambiguity (carried as UnknownLink in v1).
AMBIGUOUS_VERBS = {
    "DIVESTED_TO": "MAP_AMBIG_consider_Succession",
    "FOUNDED": "MAP_AMBIG_founding_not_modeled",
    "CONTRACTED_WITH": "MAP_Contract_is_node_not_edge",
    "APPOINTED": "MAP_appointment_person_to_person",
    "NOMINATED": "MAP_appointment_person_to_person",
}

# --- identity field -> FtM property (map section 2) ---------------------------
# Used by the validator's term list; project.py applies the Company/else split.
IDENTITY_PROPS = {
    "leiCode": ("LegalEntity", "leiCode"),
    "jurisdiction": ("LegalEntity", "jurisdiction"),
    "incorporationDate": ("LegalEntity", "incorporationDate"),
    "name": ("Thing", "name"),
    "alias": ("Thing", "alias"),
}

# --- authority-issued ids with NO dedicated FtM property -> native `Identification`
# (decision #5, 2026-06-20). The BARE value rides registrationNumber
# (matchable); the scheme is preserved on Identification.type + .authority so a consumer
# needs zero custom parsing. scheme token (uppercased) -> (type label, authority, country ISO).
# country populates the featured matchable Identification.country ("" = omit).
SCHEME_AUTHORITY = {
    "PFID": ("Private Fund ID (Form ADV 805-)", "U.S. Securities and Exchange Commission", "us"),
    "CRD": ("CRD number", "FINRA", "us"),
    "SEC#": ("Investment Adviser Registration (IARD 801-)", "U.S. Securities and Exchange Commission", "us"),
    "FEC": ("FEC Committee ID", "U.S. Federal Election Commission", "us"),
    "FARA": ("FARA Registration", "U.S. Department of Justice (FARA Unit)", "us"),
    "FL-DOC": ("Business registration (document number)", "Florida Secretary of State", "us"),
    "CRO": ("Company registration", "Companies Registration Office (Ireland)", "ie"),
    "KVK": ("KvK number", "Netherlands Chamber of Commerce", "nl"),
    "RCS_VIA_CSSF": ("RCS registration", "Luxembourg Registre de Commerce et des Societes", "lu"),
    "NYSDFS_CHARTER": ("Charter number", "New York State Department of Financial Services", "us"),
    "MANAGED_OFFICE": ("Registered-office client number", "a registered-office provider (Cayman)", "ky"),
    "MANAGED_OFFICE_KY": ("Registered-office client number", "Cayman registered office", "ky"),
    "TR": ("Turkish national identification number (T.C. Kimlik No)",
           "Republic of Turkey, General Directorate of Population and Citizenship Affairs", "tr"),
    "TICKER": ("Ticker symbol", "", ""),   # a ticker on a non-Security/non-Company entity
    # a wallet address on a node that is NOT a CryptoWallet (an Organization said to use the
    # address): the chain namespace is the "authority", the ledger has no country
    # On a CryptoWallet node the same token rides publicKey instead.
    "EVM": ("Blockchain address (EVM: Ethereum, Arbitrum, Base, BSC, Polygon)", "", ""),
    "SOL": ("Blockchain address (Solana)", "", ""),
    "BTC": ("Blockchain address (Bitcoin)", "", ""),
    "TRON": ("Blockchain address (TRON)", "", ""),
}

# ---------------------------------------------------------------------------
# Live-gate term universe: every FtM schema / property / edge endpoint the map
# uses. live_gate.py asserts each exists in the INSTALLED model; any miss is a
# recorded finding (design-intent vs live model), never a silent drop.
GATE_SCHEMATA = (
    # nodes
    "Company", "PublicBody", "Organization", "Person", "Position", "Security",
    "BankAccount", "RealEstate", "Asset", "Airplane", "Event", "LegalEntity", "Thing",
    "Document",
    "CryptoWallet",   # a held wallet or exchange account (map 1a)
    # authority-issued id as a native qualified entity
    "Identification",
    # edges
    "Ownership", "Directorship", "Employment", "Occupancy", "Membership",
    "Payment", "Representation", "Contract", "ContractAward", "UnknownLink",
    "Succession", "CourtCase", "CourtCaseParty", "Interval", "Interest", "Value",
    "Family", "Associate", "Documentation",
    "Debt",
    "License",
)
GATE_PROPS = (
    ("LegalEntity", "leiCode"), ("LegalEntity", "registrationNumber"),
    ("LegalEntity", "taxNumber"), ("LegalEntity", "uniqueEntityId"),
    ("LegalEntity", "jurisdiction"), ("LegalEntity", "incorporationDate"),
    ("LegalEntity", "abbreviation"),
    # native identifier props with a dedicated 1:1 home
    ("LegalEntity", "vatCode"), ("LegalEntity", "dunsCode"),
    ("Organization", "cageCode"), ("Organization", "giiNumber"),
    ("Thing", "wikidataId"), ("Company", "isinCode"),
    ("LegalEntity", "innCode"), ("LegalEntity", "ogrnCode"),
    ("LegalEntity", "idNumber"),                                # the national-ID rule
    ("Company", "cikCode"), ("Company", "irsCode"), ("Company", "capital"),
    ("Thing", "name"), ("Thing", "alias"), ("Thing", "previousName"),
    ("Thing", "proof"),
    # descriptive LegalEntity props
    ("LegalEntity", "classification"), ("LegalEntity", "legalForm"),
    ("LegalEntity", "status"),
    # Tier C (4 staged columns -> typed props):
    # C1 country, C2 amountUsd (Asset/Value-derived), C3 sharesValue (Ownership),
    # C4 contentHash (Document checksum).
    ("LegalEntity", "country"), ("Company", "amountUsd"),
    ("Ownership", "sharesValue"), ("Document", "contentHash"),
    # aircraft asset: N-number on the native identifier
    ("Airplane", "registrationNumber"),
    ("Interval", "proof"), ("Interval", "startDate"), ("Interval", "endDate"),
    ("Interval", "date"),
    ("Ownership", "owner"), ("Ownership", "asset"), ("Ownership", "endDate"),
    ("Payment", "payer"), ("Payment", "beneficiary"), ("Payment", "amount"),
    ("Payment", "currency"),
    ("Representation", "agent"), ("Representation", "client"),
    ("Directorship", "director"), ("Directorship", "organization"),
    ("Occupancy", "holder"), ("Occupancy", "post"),
    ("Position", "organization"),
    ("Employment", "employee"), ("Employment", "employer"),
    ("Membership", "member"), ("Membership", "organization"),
    ("UnknownLink", "subject"), ("UnknownLink", "object"),
    ("UnknownLink", "role"),
    # typed edge status/role coverage
    ("Ownership", "status"), ("Ownership", "role"),
    ("Directorship", "status"), ("Directorship", "role"),
    ("Employment", "status"), ("Employment", "role"),
    ("Membership", "status"), ("Membership", "role"),
    ("Representation", "status"), ("Representation", "role"),
    ("UnknownLink", "status"), ("Occupancy", "status"),
    ("Interest", "summary"),
    ("Security", "ticker"), ("Security", "isin"), ("Company", "ticker"),
    ("Document", "title"), ("Document", "sourceUrl"),
    # native Identification entity for authority-issued ids (decision #5)
    ("Identification", "holder"), ("Identification", "number"),
    ("Identification", "type"), ("Identification", "authority"),
    ("Identification", "country"), ("Identification", "recordId"),
    # Deal -> Event (decision #7). `category` is the signed-map target for deal_type;
    # the live gate proves whether the installed model carries it (EVENT_DEAL_TYPE_PROP).
    ("Event", "name"), ("Event", "date"), ("Event", "startDate"),
    ("Event", "description"), ("Event", "involved"), ("Event", "category"),
    ("Event", "proof"),
    # CryptoWallet: the address is the matchable key, the chain
    # namespace rides blockchain, an explorer's custodian label rides managingExchange.
    ("CryptoWallet", "publicKey"), ("CryptoWallet", "blockchain"),
    ("CryptoWallet", "managingExchange"), ("CryptoWallet", "holder"),
    # the new edge routes' endpoints and the kin/association word
    ("Family", "person"), ("Family", "relative"), ("Family", "relationship"),
    ("Associate", "person"), ("Associate", "associate"), ("Associate", "relationship"),
    ("Documentation", "document"), ("Documentation", "entity"),
    ("Documentation", "role"), ("Documentation", "status"),
    # Debt, and the case node with its parties (F-court)
    ("Debt", "debtor"), ("Debt", "creditor"),
    ("CourtCase", "name"), ("CourtCase", "alias"), ("CourtCase", "proof"),
    ("CourtCaseParty", "party"), ("CourtCaseParty", "case"),
    ("CourtCaseParty", "role"), ("CourtCaseParty", "status"),
    # the licence node, its issuer fold and its holder's award
    ("License", "authority"), ("License", "contractDate"), ("License", "status"),
    ("License", "classification"), ("License", "description"),
    ("ContractAward", "contract"), ("ContractAward", "supplier"),
    ("ContractAward", "status"), ("ContractAward", "role"),
    # the organizer fold
    ("Event", "organizer"),
    # the materialized contract and its award, with every term of
    # inputs/crosswalks/usaspending_ocds_ftm.csv
    ("Contract", "name"), ("Contract", "authority"), ("Contract", "contractDate"),
    ("Contract", "classification"), ("Contract", "sourceUrl"), ("Contract", "method"),
    ("Contract", "procedureNumber"),
    ("ContractAward", "date"), ("ContractAward", "startDate"), ("ContractAward", "endDate"),
    ("ContractAward", "amount"), ("ContractAward", "currency"),
)

# Identifier-TYPE assertion set. live_gate proves each
# of these (schema, prop) not only EXISTS but has PropertyType `identifier` in the
# INSTALLED model -- the formal UEI-match discipline (match on a matchable identifier,
# never on name). A wrong-typed prop is a recorded finding, never a silent pass.
GATE_IDENTIFIER_PROPS = (
    ("LegalEntity", "leiCode"), ("LegalEntity", "registrationNumber"),
    ("LegalEntity", "taxNumber"), ("LegalEntity", "uniqueEntityId"),
    ("LegalEntity", "vatCode"), ("LegalEntity", "dunsCode"),
    ("LegalEntity", "innCode"), ("LegalEntity", "ogrnCode"), ("LegalEntity", "idNumber"),
    ("Company", "cikCode"), ("Company", "irsCode"), ("Company", "isinCode"),
    ("Organization", "cageCode"), ("Organization", "giiNumber"),
    ("Security", "ticker"), ("Security", "isin"), ("Company", "ticker"),
    ("Thing", "wikidataId"),
    ("Airplane", "registrationNumber"),   # N-number = matchable aircraft KEY
    ("Identification", "number"),   # the bare authority-issued value (matchable)
    ("CryptoWallet", "publicKey"),  # the wallet address = matchable wallet KEY
)

# Which Event property carries the canon `deal_type` (decision #7 = "category").
# The projector emits deal_type under this prop ONLY when the live gate confirms the
# installed model carries it; otherwise deal_type degrades into the description note
# (record drift, never emit an invalid Schema:property). The CLI passes the gate's
# verdict in; this constant is the design-intent default the map signed off on.
EVENT_DEAL_TYPE_PROP = "category"
GATE_EDGE_ENDPOINTS = {
    "Ownership": ("owner", "asset"),
    "Directorship": ("director", "organization"),
    "Employment": ("employee", "employer"),
    "Occupancy": ("holder", "post"),
    "Membership": ("member", "organization"),
    "Payment": ("payer", "beneficiary"),
    "Representation": ("agent", "client"),
    "UnknownLink": ("subject", "object"),
    "Succession": ("predecessor", "successor"),
    "Family": ("person", "relative"),
    "Associate": ("person", "associate"),
    "Documentation": ("document", "entity"),
    "Debt": ("debtor", "creditor"),
    "CourtCaseParty": ("party", "case"),
    "ContractAward": ("contract", "supplier"),
}

# --- which FtM node schema accepts which identity prop ------------------------
# Verified against the installed model (followthemoney==4.9.2, 2026-06-15):
# the LegalEntity family carries jurisdiction/lei/tax/uei/etc.; Asset-like
# schemata (Security/BankAccount/RealEstate/Asset) do NOT -- they are Thing/Value,
# not LegalEntity. A canon field that the target schema cannot carry is a faithful
# LOSS (recorded), never emitted as an invalid Schema:property.
LEGALENTITY_SCHEMAS = frozenset({"Company", "Organization", "PublicBody", "Person"})

# --- endpoint ranges -----------------
# The installed model's range for every entity-typed property the projector emits, read
# from followthemoney 4.9.2 on 2026-10-04; the live gate re-checks each (`range:` terms).
# An edge whose endpoint misses its range projects as an UnknownLink instead (project.py).
ENDPOINT_RANGES = {
    ("Ownership", "owner"): "LegalEntity", ("Ownership", "asset"): "Asset",
    ("Directorship", "director"): "LegalEntity", ("Directorship", "organization"): "Organization",
    ("Employment", "employee"): "Person", ("Employment", "employer"): "Organization",
    ("Membership", "member"): "LegalEntity", ("Membership", "organization"): "Organization",
    ("Occupancy", "holder"): "Person", ("Occupancy", "post"): "Position",
    ("Position", "organization"): "Organization",
    ("Payment", "payer"): "LegalEntity", ("Payment", "beneficiary"): "LegalEntity",
    ("Representation", "agent"): "LegalEntity", ("Representation", "client"): "LegalEntity",
    ("UnknownLink", "subject"): "Thing", ("UnknownLink", "object"): "Thing",
    ("CryptoWallet", "holder"): "LegalEntity", ("Identification", "holder"): "LegalEntity",
    ("Event", "involved"): "LegalEntity",
    # ranges as followthemoney 4.9.2 declares them; the reference
    # dump lists properties without ranges, so live_gate's `range:` terms confirm these at
    # the keyboard.
    ("Family", "person"): "Person", ("Family", "relative"): "Person",
    ("Associate", "person"): "Person", ("Associate", "associate"): "Person",
    ("Documentation", "document"): "Document", ("Documentation", "entity"): "Thing",
    # read from the installed followthemoney 4.9.2 in a scratch
    # venv the same day, and confirmed by live_gate's `range:` terms there.
    ("Debt", "debtor"): "LegalEntity", ("Debt", "creditor"): "LegalEntity",
    ("CourtCaseParty", "party"): "Thing", ("CourtCaseParty", "case"): "CourtCase",
    # read from the installed followthemoney 4.9.2 in a scratch venv
    # the same day (brief P8), and re-checked by live_gate's `range:` terms.
    ("License", "authority"): "LegalEntity",
    ("Contract", "authority"): "LegalEntity",     # License inherits it
    # Event.yaml in followthemoney 4.9.2 ranges `organizer` on
    # LegalEntity; the reference lists the property without its range, so live_gate re-checks it
    ("Event", "organizer"): "LegalEntity",
    ("ContractAward", "contract"): "Contract", ("ContractAward", "supplier"): "LegalEntity",
}
# Which schemas sit in each range the table names: the Extends chains of the installed
# model (tests re-derive them from docs/ftm_model_reference.md). Company is both an
# Organization and an Asset; a plain Organization and a PublicBody are not Assets.
ASSET_SCHEMAS = frozenset({"Airplane", "Asset", "BankAccount", "Company", "Contract",
                           "License", "RealEstate", "Security", "Vehicle", "Vessel"})
ORGANIZATION_SCHEMAS = frozenset({"Company", "Organization", "PublicBody"})
RANGE_MEMBERS = {
    "Asset": ASSET_SCHEMAS,
    "Organization": ORGANIZATION_SCHEMAS,
    "LegalEntity": LEGALENTITY_SCHEMAS | {"LegalEntity"},
    "Person": frozenset({"Person"}),
    "Position": frozenset({"Position"}),
    "Document": frozenset({"Document"}),   # the only Document-family schema the projector emits
    "CourtCase": frozenset({"CourtCase"}),
    "Contract": frozenset({"Contract", "License"}),   # License extends Contract (reference 1853)
}


def in_range(schema: str, prop: str, endpoint_schema) -> bool:
    """True when `endpoint_schema` may fill `schema:prop` in the installed model. A prop
    the table does not name, a `Thing` range, or an endpoint of unknown schema passes."""
    rng = ENDPOINT_RANGES.get((schema, prop))
    if rng is None or rng == "Thing" or not endpoint_schema:
        return True
    members = RANGE_MEMBERS.get(rng)
    return True if members is None else endpoint_schema in members
# WT-internal node-status markers that are NOT FtM entity statuses (a redirect is a
# tombstone; unknown is a placeholder) -- never emitted.
NODE_STATUS_SKIP = frozenset({"redirect", "unknown"})
_PROP_SCHEMAS = {
    "jurisdiction": LEGALENTITY_SCHEMAS,
    "incorporationDate": LEGALENTITY_SCHEMAS,
    "leiCode": LEGALENTITY_SCHEMAS,
    "taxNumber": LEGALENTITY_SCHEMAS,
    "uniqueEntityId": LEGALENTITY_SCHEMAS,
    "abbreviation": LEGALENTITY_SCHEMAS,
    # License carries classification and status too (reference 1853):
    # general or specific, and active, expired, revoked or suspended.
    "classification": LEGALENTITY_SCHEMAS | {"License"},
    "legalForm": LEGALENTITY_SCHEMAS,
    "status": LEGALENTITY_SCHEMAS | {"License"},
    # Tier C node props:
    #   C1 country -> LegalEntity family (Asset-like schemas record a loss).
    #   C2 amountUsd -> the Asset/Value-derived schemas ONLY (a GAV node routed to
    #   Organization/PublicBody/Person cannot carry it -> recorded PROP_DROPPED loss).
    "country": LEGALENTITY_SCHEMAS,
    "amountUsd": frozenset({"Company", "Security", "BankAccount", "RealEstate", "Asset",
                            "CryptoWallet"}),
    "registrationNumber": LEGALENTITY_SCHEMAS | {"Security", "RealEstate", "Airplane", "Vehicle"},
    # CryptoWallet-only props (verified against the committed
    # reference docs/ftm_model_reference.md: publicKey identifier, blockchain and
    # managingExchange string). A wallet token on any other schema rides registrationNumber
    # plus an Identification naming the chain (project.py).
    "publicKey": frozenset({"CryptoWallet"}),
    "blockchain": frozenset({"CryptoWallet"}),
    "managingExchange": frozenset({"CryptoWallet"}),
    "cikCode": frozenset({"Company"}),
    "irsCode": frozenset({"Company"}),
    "ticker": frozenset({"Security", "Company"}),   # both carry ticker in the model
    "isin": frozenset({"Security"}),
    "issuer": frozenset({"Security"}),
    # native identifier props with a dedicated 1:1 home.
    # Schema membership verified against the INSTALLED model (followthemoney==4.9.2):
    # vatCode/dunsCode are LegalEntity-wide; cageCode is org-only (NOT base LegalEntity
    # nor Person); wikidataId is a Thing prop (every schema) so it is left out of this
    # table (node_accepts treats an absent prop as accept-all).
    "vatCode": LEGALENTITY_SCHEMAS,
    "dunsCode": LEGALENTITY_SCHEMAS,
    "cageCode": frozenset({"Company", "Organization", "PublicBody"}),
    "giiNumber": frozenset({"Company", "Organization", "PublicBody"}),
    "isinCode": frozenset({"Company"}),
    # LegalEntity-wide in docs/ftm_model_reference.md
    # (Company, LegalEntity, Organization, Person, PublicBody).
    "innCode": LEGALENTITY_SCHEMAS,
    "ogrnCode": LEGALENTITY_SCHEMAS,
    "idNumber": LEGALENTITY_SCHEMAS,
}


def node_accepts(schema: str, prop: str) -> bool:
    """True if FtM `schema` carries `prop`. name/alias/previousName/proof are
    Thing props (every schema); identity props are restricted per the table."""
    allowed = _PROP_SCHEMAS.get(prop)
    return True if allowed is None else schema in allowed


ENTITY_ID_PREFIX = "wt-"


def entity_id(canon_id: str) -> str:
    return f"{ENTITY_ID_PREFIX}{canon_id}"

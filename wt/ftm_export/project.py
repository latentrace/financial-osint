"""The canon -> FtM projector (pure; no followthemoney import).

`build_export(anchor, source)` pulls the exact-id subgraph (via wt.dossier.loader
-- ID-join only, no name-matching, so the parent/subsidiary trap is not
re-imported on export) and projects it to FtM entity dicts per the signed schema
map (model_spec). Returns an ExportResult: the entities, an audit sheet (one row
per canon edge -> FtM edge, with polarity + flags), a node-type table, and the
running findings list. Writes nothing; the CLI stages.

Each emitted entity is a plain dict {"id", "schema", "properties": {prop:[vals]}}
-- the followthemoney JSON shape. followthemoney is needed only to VALIDATE
(validate.py), never to project.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

try:
    from wt.dossier.loader import CanonSource, Subgraph, load_subgraph, _read, split_ids
except ModuleNotFoundError as _absent:
    # A tree that holds wt.dossier back still imports this module. Only
    # the loader's own absence is excused: any other missing module is a real failure. Whatever
    # reads a graph needs the loader and says so when it is called.
    if _absent.name not in ("wt.dossier", "wt.dossier.loader"):
        raise
    CanonSource = Subgraph = None

    def _needs_loader(*_args, **_kwargs):
        raise ModuleNotFoundError(
            "wt.ftm_export.project reads a graph through wt.dossier.loader, and this tree does not carry it",
            name="wt.dossier.loader")

    load_subgraph = _read = split_ids = _needs_loader
from wt.ftm_export import idfields, model_spec
from wt.ftm_export.model_spec import entity_id

_SRC_DOC = re.compile(r"\bsrc=(S\d+)", re.IGNORECASE)
# deals_v2 has no source_ids column; the cited doc rides the notes as `source_id=S###`
# (the ENRICHED tag form) or `src=S###`.
_DEAL_SRC = re.compile(r"\b(?:src|source_id)=(S\d+)", re.IGNORECASE)
# one federal award named in an edge's notes. `parent_piid=` is not `piid=`.
_PIID = re.compile(r"\bpiid=([A-Za-z0-9\-]+)", re.IGNORECASE)
_AWARD_URL = re.compile(r"https?://[^\s;\]]*/award/(CONT_AWD_[A-Za-z0-9_.\-]+)")
_AWARD_TAG = re.compile(r"\b(action_date|pop_end|naics|psc)=([^;\s\]]+)")
_AMOUNT = re.compile(r"total=\$([0-9][0-9,]*)")
_US_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_ISO_OK = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")


@dataclass
class ExportResult:
    anchor: str
    entities: list                       # list[dict] FtM entities
    audit: list                          # list[dict] one row per canon edge
    node_types: dict                     # canon node id -> FtM schema
    findings: list                       # list[str]
    stats: dict
    subgraph: object = None              # the dossier Subgraph (canon side)


def normalize_date(s: str):
    """canon date -> ISO (yyyy / yyyy-mm / yyyy-mm-dd) or ('', flag).

    Handles US m/d/yyyy (the dominant canonical slash form -- prefixdate fails on
    it, ftm-toolchain-eval). Returns (iso, None) or ('', 'UNPARSEABLE_DATE:<s>')."""
    s = (s or "").strip()
    if not s:
        return "", None
    if _ISO_OK.match(s):
        return s, None
    m = _US_DATE.match(s)
    if m:
        mo, da, yr = m.groups()
        return f"{yr}-{int(mo):02d}-{int(da):02d}", None
    return "", f"UNPARSEABLE_DATE:{s}"


def _addp(props: dict, key: str, val):
    """Append a non-empty value to an FtM multi-value property."""
    if val is None:
        return
    val = str(val).strip()
    if val:
        props.setdefault(key, [])
        if val not in props[key]:
            props[key].append(val)


def _node_proof_ids(node: dict, sg: Subgraph) -> list[str]:
    """src=S### tokens in a node's notes that resolve to a cited document."""
    ids = []
    for sid in _SRC_DOC.findall(node.get("notes") or ""):
        if sid in sg.documents and entity_id(sid) not in ids:
            ids.append(entity_id(sid))
    return ids


# --------------------------------------------------------------------------- #
# nodes
# --------------------------------------------------------------------------- #
def project_node(node: dict, sg: Subgraph, findings: list):
    """canon node -> (FtM entity dict, FtM schema). None schema => skip (handled
    elsewhere, e.g. Position nodes materialized by the Occupancy path)."""
    sch = node["schema"]
    ids = idfields.parse_node_ids(node)

    if sch == "Person":
        ftm = "Person"
    elif sch == "Event":
        ftm = "Event"
    elif sch == "Position":
        return None, None, []        # materialized by the Occupancy edge path
    elif sch == "Security":
        ftm, review = model_spec.security_schema(
            node.get("name", ""), node.get("subtype_legacy", ""), bool(ids["ticker"]))
        if review:
            findings.append(
                f"SECURITY_ASSET_FALLBACK {node['id']} '{_a(node.get('name'))}' "
                f"-> Asset (no account-type/ticker/keyword)")
    elif sch == "Organization":
        if ids["cik"]:
            ftm = "Company"
        elif (node.get("classification") or "").strip() in model_spec.GOV_CLASSIFICATIONS:
            ftm = "PublicBody"
        else:
            ftm = "Organization"
    else:
        ftm = "Organization"
        findings.append(f"UNKNOWN_NODE_SCHEMA {node['id']} schema={sch!r} -> Organization")

    is_company = ftm == "Company"
    props: dict = {}

    def addp_id(key, val):
        """Add an identity prop ONLY if the target FtM schema carries it; a
        canon value the schema cannot hold is a faithful LOSS (recorded)."""
        if val is None or not str(val).strip():
            return
        if model_spec.node_accepts(ftm, key):
            _addp(props, key, val)
        else:
            findings.append(f"PROP_DROPPED {ftm}:{key} on {node['id']} "
                            f"(schema does not carry it)")

    _addp(props, "name", node.get("name"))                  # Thing prop (always)
    for al in re.split(r"\|\||;", node.get("alias") or ""):
        _addp(props, "alias", al)                           # Thing prop (always)
    addp_id("jurisdiction", node.get("jurisdiction"))
    iso, dflag = normalize_date(node.get("incorporationDate"))
    addp_id("incorporationDate", iso)

    # descriptive LegalEntity props. addp_id applies the
    # node_accepts gate, so a value an Asset-like schema cannot carry is a
    # recorded PROP_DROPPED loss, never an invalid Schema:property.
    cls = (node.get("classification") or "").strip()
    if cls and not cls.startswith("["):          # skip "[GAP: ...]" sentinels
        addp_id("classification", cls)
    addp_id("legalForm", node.get("legalForm"))
    st = (node.get("status") or "").strip().lower()
    if st and st not in model_spec.NODE_STATUS_SKIP:
        addp_id("status", st)

    addp_id("country", node.get("country"))      # LegalEntity:country (FtM-SCHEMA-COVERAGE C1)
    addp_id("amountUsd", node.get("amountUsd"))  # node money value (GAV); Company/Asset-like only (C2)

    # identity tokens (map section 2)
    addp_id("leiCode", ids["lei"])
    if ids["cik"]:
        addp_id("cikCode", ids["cik"])          # only Company carries cikCode
    addp_id("uniqueEntityId", ids["uei"])
    if ids["ein"]:
        addp_id("irsCode" if is_company else "taxNumber", ids["ein"])
    idents_out: list = []
    if ids["ticker"]:
        if ftm in ("Security", "Company"):
            addp_id("ticker", ids["ticker"])          # native ticker (Security or Company)
        else:
            # a ticker identifies a Security, not this entity -> carry as a native
            # Identification (bare number, type "Ticker symbol"), never a prefixed regNum.
            idents_out.append(
                _identification_entity(node["id"], "TICKER", ids["ticker"]))
            findings.append(
                f"TICKER_ON_NONSECURITY {node['id']} ticker={ids['ticker']} "
                f"(FtM ticker is Security/Company-only; carried as Identification)")
    # native-FtM-property identifiers (1:1): vatCode/cageCode/wikidataId/dunsCode/
    # giiNumber/isin. addp_id applies the schema-accepts gate, so a key the target schema
    # cannot carry is a recorded faithful LOSS. ISIN routes Security:isin, but a Company's
    # ISIN rides the Company-only Company:isinCode.
    for prop, val in ids.get("native", {}).items():
        if prop == "isin" and is_company:
            addp_id("isinCode", val)
        else:
            addp_id(prop, val)
    # authority-issued ids with NO dedicated FtM property (CRD/SEC#/FEC/PFID/FARA/SoS):
    # the BARE value rides registrationNumber (multi-valued, matchable -> a counterparty's
    # clean value matches; no KEY: prefix for a consumer to parse), AND each scheme-bearing
    # id also emits a native FtM `Identification` entity (number=bare, type=scheme, authority)
    # so the scheme is preserved with zero custom parsing (decision #5).
    # a person's national ID number: the bare number on the native idNumber
    # property, and an Identification entity carrying the issuing state.
    for it in ids["id_numbers"]:
        addp_id("idNumber", it["value"])
        ident = _identification_entity(node["id"], it["scheme"], it["value"])
        if ident is not None:
            idents_out.append(ident)
    for it in ids["idents"]:
        addp_id("registrationNumber", it["value"])
        ident = _identification_entity(node["id"], it["scheme"], it["value"])
        if ident is not None:
            idents_out.append(ident)
    # a wallet address. On a CryptoWallet node it is the native
    # matchable key, publicKey, with the chain namespace on blockchain. On any other schema
    # (an Organization said to use the address) the bare value rides registrationNumber and an
    # Identification names the chain, the same path as an authority id with no dedicated
    # property, so the address is never lost and never asserted as the entity's own identity.
    for w in ids.get("wallets", []):
        if ftm == "CryptoWallet":
            addp_id("publicKey", w["address"])
            addp_id("blockchain", w["chain"])
        else:
            addp_id("registrationNumber", w["address"])
            ident = _identification_entity(node["id"], w["chain"], w["address"])
            if ident is not None:
                idents_out.append(ident)
    for f in ids["flags"]:
        findings.append(f"IDFIELD {f} on {node['id']}")

    for pid in _node_proof_ids(node, sg):
        _addp(props, "proof", pid)

    return {"id": entity_id(node["id"]), "schema": ftm, "properties": props}, ftm, idents_out


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", (s or "").strip()).strip("-") or "x"


def _identification_entity(node_id: str, scheme: str, value: str):
    """A native FtM `Identification` (holder + number + type + authority) for an
    authority-issued id with no dedicated FtM identifier property. `number` is the
    BARE value (matchable); `type`/`authority` preserve the scheme so nothing is lost
    and a consumer needs no custom parsing. Returns None for a scheme-less bare value
    (it rides registrationNumber only -- there is no scheme to record)."""
    if not scheme:
        return None
    label, authority, country = model_spec.SCHEME_AUTHORITY.get(scheme, (scheme, "", ""))
    # recordId carries a short STABLE scheme token (PFID/CRD/FEC/...) for downstream
    # grouping; `type` keeps the human-readable label; `country` is a matchable signal.
    props = {"holder": [entity_id(node_id)], "number": [value], "type": [label],
             "recordId": [scheme]}
    if authority:
        props["authority"] = [authority]
    if country:
        props["country"] = [country]
    ident_id = (f"{model_spec.ENTITY_ID_PREFIX}ident-{node_id}-"
                f"{_slug(scheme)}-{_slug(value)}")
    return {"id": ident_id, "schema": "Identification", "properties": props}


# --------------------------------------------------------------------------- #
# deals (decision #7: Deal -> Event)
# --------------------------------------------------------------------------- #
def project_deal(deal: dict, sg: Subgraph, involved: list, findings: list,
                 event_category_ok: bool = True):
    """canon Deal (deals_v2 row) -> one FtM `Event` entity (map section 1b).

    `involved` is the ordered, deduped list of participant FtM entity ids folded in
    from this deal's PARTICIPATED_IN / SIGNED / FACILITATED edges. deal_type rides
    `Event:category` ONLY when the installed model carries it (event_category_ok);
    otherwise it degrades into the description note (record drift, never emit an
    invalid Schema:property). value/authority/status flatten into description -- the
    accepted v1 loss (the typed-transaction classifier is deferred to v2).
    """
    props: dict = {}
    # deals_v2 `label`->`name`, `effective_date`->`date` (FtM-verbatim).
    _addp(props, "name", deal.get("name") or deal.get("id"))

    iso, dflag = normalize_date(deal.get("date"))
    if iso:
        _addp(props, "date", iso)
    elif dflag and (deal.get("date") or "").strip():
        findings.append(f"{dflag} on deal {deal['id']} date")

    dtype = (deal.get("deal_type") or "").strip()
    if dtype and event_category_ok:
        _addp(props, "category", dtype)          # signed-map target for deal_type

    # description note = the v1 flattening of deal_type(if degraded)/value/authority/status
    desc: list = []
    if dtype and not event_category_ok:
        desc.append(f"deal_type={dtype}")
        findings.append(
            f"DEAL_TYPE_DEGRADED {deal['id']} deal_type={dtype!r} -> description "
            "(installed model has no Event:category; map design intent not honored)")
    lo = (deal.get("value_usd_low") or "").strip()
    hi = (deal.get("value_usd_high") or "").strip()
    if lo or hi:
        desc.append(f"value_usd={lo or '?'}-{hi or '?'}")
    for col in ("legal_authority", "cfius_status", "status", "instrument_legacy"):
        v = (deal.get(col) or "").strip()
        if v:
            desc.append(f"{col}={v}")
    if (deal.get("type") or "").strip().lower() == "settlement_fund" \
            or dtype == "settlement_fund":
        findings.append(f"DEAL_SETTLEMENT_FUND {deal['id']} '{_a(deal.get('name'))}'"
                        " (settlement_fund flagged per map 1b)")
    if desc:
        _addp(props, "description", "; ".join(desc))

    for pid in involved:                          # hub participants -> Event:involved
        _addp(props, "involved", pid)
    if not involved:
        findings.append(f"DEAL_NO_INVOLVED {deal['id']} (no PARTICIPATED_IN/SIGNED/"
                        "FACILITATED edge in the subgraph)")

    for sid in _DEAL_SRC.findall(deal.get("notes") or ""):
        if sid in sg.documents:
            _addp(props, "proof", entity_id(sid))

    return {"id": entity_id(deal["id"]), "schema": "Event", "properties": props}


# --------------------------------------------------------------------------- #
# edges
# --------------------------------------------------------------------------- #
def _edge_proof(edge: dict, sg: Subgraph, props: dict):
    for sid in split_ids(edge.get("source_ids", "")):
        if sid in sg.documents:
            _addp(props, "proof", entity_id(sid))


def federal_award(edge: dict):
    """The one federal award an AWARDED_TO edge names, or None. The gate is exactly one `piid=` value and exactly
    one /award/CONT_AWD_... address in the notes, with that PIID in the address's id. A contest placing, a second
    PIID, a second address or an address for another award all return None, and the edge stays an UnknownLink."""
    if edge["relationship_canonical"] not in model_spec.AWARD_VERBS:
        return None
    notes = edge.get("notes") or ""
    piids, urls = set(_PIID.findall(notes)), {m.group(1): m.group(0) for m in _AWARD_URL.finditer(notes)}
    if len(piids) != 1 or len(urls) != 1:
        return None
    piid, (award_id, url) = piids.pop(), next(iter(urls.items()))
    if not award_id.startswith(f"CONT_AWD_{piid}_"):
        return None
    tags = dict(_AWARD_TAG.findall(notes))
    return {"id": award_id, "piid": piid, "url": url, "tags": tags,
            "withheld": "value_disclosed=false" in notes.lower()}


def _wallet_route(edge: dict, is_leaf: bool, node_types: dict):
    """An ownership-routed edge that touches a CryptoWallet -> ('HOLDER'|'LINK', owner, asset);
    any other edge -> (None, owner, asset).

    Map 1a, amended 2026-10-04: the installed model's `Ownership:asset` takes an `Asset` and
    `CryptoWallet` is not one, while `CryptoWallet:holder` takes a `LegalEntity` (live gate). So a current ownership edge from a LegalEntity into a wallet folds
    into the wallet's `holder` (HOLDER). A former or ended one, or one that would put a wallet
    on the owner end or a non-LegalEntity owner on a wallet, keeps its verb and dates as an
    `UnknownLink` (LINK): `holder` carries no dates, so folding those would assert a current
    holder the record does not show."""
    verb = edge["relationship_canonical"]
    s, t = edge["source"], edge["target"]
    if verb in model_spec.OWNERSHIP_VERBS:
        owner, asset = s, t
    elif ((is_leaf and verb in model_spec.LEAF_OWNERSHIP_VERBS)
          or verb in model_spec.OWNERSHIP_INVERT_VERBS):
        owner, asset = t, s
    else:
        return None, "", ""
    if "CryptoWallet" not in (node_types.get(owner), node_types.get(asset)):
        return None, owner, asset
    if (node_types.get(asset) == "CryptoWallet"
            and node_types.get(owner) in model_spec.LEGALENTITY_SCHEMAS
            and verb not in model_spec.FORMER_OWNERSHIP_VERBS
            and not (edge.get("endDate") or "").strip()):
        return "HOLDER", owner, asset
    return "LINK", owner, asset


def _license_fold(edge: dict, node_types: dict) -> bool:
    """True when an issuer edge folds into its licence's `License:authority` (map 1a amended): the verb is an issuer verb, the canon target projects as a
    License, and the source sits in the property's LegalEntity range."""
    return (edge["relationship_canonical"] in model_spec.LICENSE_ISSUER_VERBS
            and node_types.get(edge["target"]) == "License"
            and model_spec.in_range("License", "authority", node_types.get(edge["source"])))


def _event_organizer_fold(edge: dict, node_types: dict) -> bool:
    """True when an organizer edge folds into its event's `Event:organizer`: the verb is an event-organizer verb, the canon target projects as an Event (a
    case node projects as CourtCase and does not), and the source sits in the property's
    LegalEntity range."""
    return (edge["relationship_canonical"] in model_spec.EVENT_ORGANIZER_VERBS
            and node_types.get(edge["target"]) == "Event"
            and model_spec.in_range("Event", "organizer", node_types.get(edge["source"])))


def _fold_license_issuer(edge: dict, licence: dict, findings: list):
    """Fold an issuer edge into its licence entity: the issuer on `authority`, the edge's start
    on `contractDate`, and its end, which License cannot carry in followthemoney 4.9.2, into
    `description` (recorded, the Event:category precedent; never an invalid property)."""
    props = licence["properties"]
    _addp(props, "authority", entity_id(edge["source"]))
    start, sflag = normalize_date(edge.get("startDate"))
    if start:
        _addp(props, "contractDate", start)
    elif sflag and (edge.get("startDate") or "").strip():
        findings.append(f"{sflag} on edge {edge['edge_id']} startDate")
    end, eflag = normalize_date(edge.get("endDate"))
    if end:
        _addp(props, "description", f"ends {end}")
        findings.append(f"LICENSE_END_DEGRADED {edge['target']} endDate={end} -> description "
                        f"(edge {edge['edge_id']}; the installed model has no License:endDate)")
    elif eflag and (edge.get("endDate") or "").strip():
        findings.append(f"{eflag} on edge {edge['edge_id']} endDate")


def project_edge(edge: dict, sg: Subgraph, position_nodes: dict, is_leaf: bool,
                 findings: list, wallet_link: bool = False, schema_of: dict | None = None):
    """canon edge -> (list[FtM entity dict], audit row).

    The list is usually [edge_entity], plus a materialized Position entity for the
    Occupancy path or a materialized Contract for a named award. Polarity is applied per model_spec; every flag lands in the
    audit row so the verify pass can spot-check routing + direction. `wallet_link`
    (from _wallet_route) sends an ownership edge Ownership cannot carry to UnknownLink.
    `schema_of` (FtM entity id -> schema) arms the range guard: an endpoint outside the
    installed model's range for its property sends the edge to UnknownLink.
    """
    verb = edge["relationship_canonical"]
    cs, ct = edge["source"], edge["target"]
    src_e, tgt_e = entity_id(cs), entity_id(ct)
    eid = entity_id(edge["edge_id"])
    out: list = []
    flags: list = []
    props: dict = {}
    known = schema_of or {}

    def link(flag):
        """The edge as an UnknownLink in canon direction, keeping the verb, the edge's own
        role and its dates; every typed prop the original schema carried is dropped."""
        kept = {k: props[k] for k in ("startDate", "endDate") if k in props}
        props.clear()
        props.update(kept)
        _addp(props, "role", verb)
        _addp(props, "role", (edge.get("role") or "").strip())
        flags.append(flag)
        sp, tp = model_spec.EDGE_ENDPOINTS["UnknownLink"]
        return finish("UnknownLink", sp, tp, src_e, tgt_e, "FORWARD")

    def finish(schema, sp, tp, s_ent, t_ent, polarity):
        # range guard
        for p, ent in ((sp, s_ent), (tp, t_ent)):
            if not model_spec.in_range(schema, p, known.get(ent)):
                return link(f"RANGE_TO_UNKNOWNLINK:{schema}:{p}")
        props2 = props
        _addp(props2, sp, s_ent)
        _addp(props2, tp, t_ent)
        # typed edge status/role, gated to the schemas the INSTALLED model carries
        # (model_spec sets, verified via schema_lookup). Payment -> neither;
        # UnknownLink:role already holds the verb so it is excluded from EDGE_ROLE.
        if schema in model_spec.EDGE_STATUS_SCHEMAS:
            est = (edge.get("status") or "").strip().lower()
            if est:
                _addp(props2, "status", est)
        if schema in model_spec.EDGE_ROLE_SCHEMAS:
            erole = (edge.get("role") or "").strip()
            if erole:
                _addp(props2, "role", erole)
        if schema == "Ownership":
            sv = (edge.get("sharesValue") or "").strip()
            if sv:
                _addp(props2, "sharesValue", sv)     # Ownership:sharesValue (C3)
        _edge_proof(edge, sg, props2)
        ent = {"id": eid, "schema": schema, "properties": props2}
        out.append(ent)
        audit = {
            "edge_id": edge["edge_id"], "verb": verb, "ftm_schema": schema,
            "ftm_id": eid, "src": s_ent, "tgt": t_ent, "polarity": polarity,
            "tier": edge.get("tier", ""), "leaf": str(is_leaf),
            "source_ids": ";".join(split_ids(edge.get("source_ids", ""))),
            "flags": ";".join(flags),
        }
        return out, audit

    # --- an ownership edge a wallet cannot sit in (map 1a amended 2026-10-04) -
    if wallet_link:
        _interval_props_inline(edge, props, findings)
        _addp(props, "role", verb)
        if verb in model_spec.FORMER_OWNERSHIP_VERBS:
            flags.append("FORMER_OWNERSHIP")
        flags.append("WALLET_OWNERSHIP_TO_UNKNOWNLINK")
        sp, tp = model_spec.EDGE_ENDPOINTS["UnknownLink"]
        return finish("UnknownLink", sp, tp, src_e, tgt_e, "FORWARD")

    # --- office-holding (Occupancy / Directorship / Employment / Membership) --
    if verb in model_spec.OFFICE_VERBS:
        post_id = (edge.get("post") or "").strip()
        has_post = post_id in position_nodes
        schema, review = model_spec.office_edge_schema(edge.get("role", ""), has_post)
        _interval_props_inline(edge, props, findings)
        if verb in model_spec.FORMER_OFFICE_VERBS and not props.get("endDate"):
            flags.append("FORMER_NO_ENDDATE")   # FtM can't encode former w/o a date
        if schema == "Occupancy":
            # the holder must be a Person and the Position's organization an Organization
            # (an edge whose "reports_to" post pointed at a Person was the live case)
            if not model_spec.in_range("Occupancy", "holder", known.get(src_e)):
                return link("RANGE_TO_UNKNOWNLINK:Occupancy:holder")
            if not model_spec.in_range("Position", "organization", known.get(tgt_e)):
                return link("RANGE_TO_UNKNOWNLINK:Position:organization")
            # materialize the Position entity (holder -> post ; post -> org)
            if has_post:
                pos = position_nodes[post_id]
                pos_eid = entity_id(post_id)
                pos_name = pos.get("name") or "position"
            else:
                pos_eid = f"{model_spec.ENTITY_ID_PREFIX}pos-{edge['edge_id']}"
                pos_name = edge.get("role") or "position"
                flags.append("POSITION_MATERIALIZED_FROM_ROLE")
            out.append({"id": pos_eid, "schema": "Position",
                        "properties": {"name": [pos_name],
                                       "organization": [tgt_e]}})
            sp, tp = model_spec.EDGE_ENDPOINTS["Occupancy"]
            _addp(props, sp, src_e)          # holder = person (canon source)
            _addp(props, tp, pos_eid)        # post   = the Position entity
            _edge_proof(edge, sg, props)
            if "Occupancy" in model_spec.EDGE_STATUS_SCHEMAS:
                est = (edge.get("status") or "").strip().lower()
                if est:
                    _addp(props, "status", est)   # Occupancy carries status, not role
            ent = {"id": eid, "schema": "Occupancy", "properties": props}
            out.append(ent)
            audit = _audit(edge, "Occupancy", eid, src_e, pos_eid, "FORWARD",
                           is_leaf, flags)
            return out, audit
        if review:
            flags.append("OFFICE_MEMBERSHIP_FALLBACK")
        if schema in ("Directorship", "Employment", "Membership"):
            # the verb leads `role` and says current from former where no endDate can
            # (for Directorship; an earlier job for Employment and Membership,
            # the role-less fallback included); finish adds the edge role
            _addp(props, "role", verb)
        sp, tp = model_spec.EDGE_ENDPOINTS[schema]
        return finish(schema, sp, tp, src_e, tgt_e, "FORWARD")

    # --- ownership ----------------------------------------------------------
    # the verb leads `role` on every Ownership, so OWNS, FORMERLY_OWNED, HOLDS_ASSET and
    # SPOUSE_HOLDS_ASSET no longer export alike; finish adds
    # the edge role, and link() rebuilds `role` itself if the range guard fires
    if verb in model_spec.OWNERSHIP_VERBS:
        _interval_props_inline(edge, props, findings)
        _addp(props, "role", verb)
        if verb in model_spec.FORMER_OWNERSHIP_VERBS:
            flags.append("FORMER_OWNERSHIP")
        sp, tp = model_spec.EDGE_ENDPOINTS["Ownership"]
        return finish("Ownership", sp, tp, src_e, tgt_e, "FORWARD")
    if is_leaf and verb in model_spec.LEAF_OWNERSHIP_VERBS:
        _interval_props_inline(edge, props, findings)
        _addp(props, "role", verb)
        sp, tp = model_spec.EDGE_ENDPOINTS["Ownership"]
        flags.append("LEAF_INVERT")
        return finish("Ownership", sp, tp, tgt_e, src_e, "INVERT")
    if verb in model_spec.OWNERSHIP_INVERT_VERBS:
        _interval_props_inline(edge, props, findings)
        _addp(props, "role", verb)
        sp, tp = model_spec.EDGE_ENDPOINTS["Ownership"]
        return finish("Ownership", sp, tp, tgt_e, src_e, "INVERT")

    # --- payments (monetary) -------------------------------------------------
    if verb in model_spec.PAYMENT_FORWARD_VERBS or verb in model_spec.PAYMENT_INVERT_VERBS:
        _interval_props_inline(edge, props, findings)
        # the amount now lives in the typed `amountUsd`/`currency`
        # columns (migrate_align_v2 promoted it out of the freetext notes tag).
        # Read the typed columns; fall back to the legacy notes regex ONLY when the
        # column is absent (pre-migration fixtures) so goldens stay green. `notes`
        # keeps the tag as append-only provenance, but is no longer the store.
        # Money-representation invariant (PROPOSED): amounts stay
        # integer-valued *strings* paired with an explicit currency, never a float
        # and never a bare number -- pass `amt` through as text; `cur` defaults to
        # USD only because `amountUsd` is the USD-normalized column.
        amt = (edge.get("amountUsd") or "").strip()
        cur = (edge.get("currency") or "").strip()
        if not amt and "amountUsd" not in edge:
            m = _AMOUNT.search(edge.get("notes") or "")
            if m:
                amt = m.group(1).replace(",", "")
        if amt:
            _addp(props, "amount", amt)
            _addp(props, "currency", cur or "USD")
        else:
            flags.append("PAYMENT_NO_AMOUNT")
        if verb in model_spec.MAP_GAP_VERBS:
            # amendment #6 (2026-06-16): DONATED_TO -> Payment is map-sanctioned, not a
            # gap -- donor=payer (FORWARD), amount/currency typed. Flag kept for the
            # audit trail, reworded from the pre-amendment "MAP_GAP" wording.
            flags.append("PAYMENT_donation_map_sanctioned_amendment6")
        sp, tp = model_spec.EDGE_ENDPOINTS["Payment"]
        if verb in model_spec.PAYMENT_INVERT_VERBS:
            return finish("Payment", sp, tp, tgt_e, src_e, "INVERT")
        return finish("Payment", sp, tp, src_e, tgt_e, "FORWARD")

    # --- representation ------------------------------------------------------
    # The verb leads `role` on Representation and Directorship, so lobbying, a registered
    # agent, FARA and counsel export apart ("put the verb in
    # role on Representation and Directorship too"); finish adds the edge role after it.
    if verb in model_spec.REPRESENTATION_INVERT_VERBS:
        _interval_props_inline(edge, props, findings)
        _addp(props, "role", verb)
        sp, tp = model_spec.EDGE_ENDPOINTS["Representation"]
        return finish("Representation", sp, tp, tgt_e, src_e, "INVERT")
    if verb in model_spec.REPRESENTATION_FORWARD_VERBS:
        _interval_props_inline(edge, props, findings)
        _addp(props, "role", verb)
        sp, tp = model_spec.EDGE_ENDPOINTS["Representation"]
        return finish("Representation", sp, tp, src_e, tgt_e, "FORWARD")

    # --- directorship and documentation --------------
    if verb in model_spec.DIRECTORSHIP_VERBS or verb in model_spec.DIRECTORSHIP_INVERT_VERBS:
        _interval_props_inline(edge, props, findings)
        _addp(props, "role", verb)
        sp, tp = model_spec.EDGE_ENDPOINTS["Directorship"]
        if verb in model_spec.DIRECTORSHIP_INVERT_VERBS:
            return finish("Directorship", sp, tp, tgt_e, src_e, "INVERT")
        return finish("Directorship", sp, tp, src_e, tgt_e, "FORWARD")
    if verb in model_spec.DOCUMENTATION_INVERT_VERBS:
        _interval_props_inline(edge, props, findings)
        # the verb leads `role`, so an author is never read as a person only named in the
        # document; finish adds the edge role
        _addp(props, "role", verb)
        sp, tp = model_spec.EDGE_ENDPOINTS["Documentation"]
        return finish("Documentation", sp, tp, tgt_e, src_e, "INVERT")

    # --- debt and court parties -------------------
    if verb in model_spec.DEBT_VERBS:
        _interval_props_inline(edge, props, findings)
        sp, tp = model_spec.EDGE_ENDPOINTS["Debt"]
        return finish("Debt", sp, tp, src_e, tgt_e, "FORWARD")
    if verb in model_spec.COURT_PARTY_VERBS:
        _interval_props_inline(edge, props, findings)
        _addp(props, "role", verb)          # which side of the case; finish adds the edge role
        sp, tp = model_spec.EDGE_ENDPOINTS["CourtCaseParty"]
        return finish("CourtCaseParty", sp, tp, src_e, tgt_e, "FORWARD")

    # --- licences ----------------------------------
    # An issuer edge reaches here only when it did not fold into License:authority.
    if verb in model_spec.LICENSE_ISSUER_VERBS:
        _interval_props_inline(edge, props, findings)
        return link("LICENSOR_TO_UNKNOWNLINK")
    if verb in model_spec.LICENSE_HOLDER_VERBS:
        _interval_props_inline(edge, props, findings)
        sp, tp = model_spec.EDGE_ENDPOINTS["ContractAward"]
        return finish("ContractAward", sp, tp, tgt_e, src_e, "INVERT")

    # --- contract awards -------------------------
    award = federal_award(edge)
    if award is not None:
        _interval_props_inline(edge, props, findings)
        # both ends are checked before the Contract is made, so a miss leaves no orphan
        for sch, prop, ent in (("Contract", "authority", src_e), ("ContractAward", "supplier", tgt_e)):
            if not model_spec.in_range(sch, prop, known.get(ent)):
                return link(f"RANGE_TO_UNKNOWNLINK:{sch}:{prop}")
        tags = award["tags"]
        signed, ends = normalize_date(tags.get("action_date"))[0], normalize_date(tags.get("pop_end"))[0]
        contract: dict = {}
        _addp(contract, "name", award["piid"])
        _addp(contract, "authority", src_e)
        _addp(contract, "contractDate", signed)
        for scheme in ("psc", "naics"):
            if tags.get(scheme):
                _addp(contract, "classification", f"{scheme.upper()} {tags[scheme]}")
        _addp(contract, "sourceUrl", award["url"])
        # FtM entity ids take no underscore: a cleaning importer would drop the award's contract reference
        contract_eid = f"{model_spec.ENTITY_ID_PREFIX}award-{award['id'].replace('_', '.')}"
        out.append({"id": contract_eid, "schema": "Contract", "properties": contract})
        _addp(props, "date", signed)
        if "endDate" not in props:
            _addp(props, "endDate", ends)
        # canon's amountUsd holds obligations, never the award's value, so no amount is emitted
        flags.append("CONTRACT_MATERIALIZED_FROM_AWARD")
        if award["withheld"]:
            flags.append("AWARD_VALUE_WITHHELD")
        elif (edge.get("amountUsd") or "").strip():
            flags.append("AWARD_OBLIGATION_NOT_AMOUNT")
        sp, tp = model_spec.EDGE_ENDPOINTS["ContractAward"]
        return finish("ContractAward", sp, tp, contract_eid, tgt_e, "FORWARD")

    # --- event organizers ----------------
    # An organizer edge reaches here only when it did not fold into Event:organizer. Into an
    # Event, that means the source sits outside the property's range; into anything else it
    # takes the plain UnknownLink below.
    if verb in model_spec.EVENT_ORGANIZER_VERBS and known.get(tgt_e) == "Event":
        _interval_props_inline(edge, props, findings)
        return link("RANGE_TO_UNKNOWNLINK:Event:organizer")

    # --- kinship and association, Person to Person ---
    if verb in model_spec.FAMILY_VERBS or verb in model_spec.ASSOCIATE_VERBS:
        schema = "Family" if verb in model_spec.FAMILY_VERBS else "Associate"
        _interval_props_inline(edge, props, findings)
        _addp(props, "relationship", (edge.get("role") or "").strip())
        sp, tp = model_spec.EDGE_ENDPOINTS[schema]
        if verb in model_spec.FAMILY_VERBS:
            # the canon kin term names what the subject is to the target; FtM's Family reads
            # `relationship` from the primary person's side, so the target is the person and
            # the subject the relative. Associate terms are
            # symmetric and stay forward.
            return finish(schema, sp, tp, tgt_e, src_e, "INVERT")
        return finish(schema, sp, tp, src_e, tgt_e, "FORWARD")

    # --- UnknownLink (flatten; verb -> role) --------------------------------
    _interval_props_inline(edge, props, findings)
    _addp(props, "role", verb)
    if verb in model_spec.AMBIGUOUS_VERBS:
        flags.append(model_spec.AMBIGUOUS_VERBS[verb])
    if verb not in model_spec.UNKNOWNLINK_VERBS:
        flags.append("VERB_UNMAPPED")
    sp, tp = model_spec.EDGE_ENDPOINTS["UnknownLink"]
    return finish("UnknownLink", sp, tp, src_e, tgt_e, "FORWARD")


def route(verb: str, src_schema: str, tgt_schema: str, *, is_leaf: bool = False,
          role: str = "", has_post: bool = False, deal_end: bool = False):
    """The FtM schema the projector emits for a canon edge of `verb` between endpoints the
    projector has typed `src_schema` and `tgt_schema` (FtM schema names), or None when the
    edge is not projected.

    It runs the projector's own branches on a one-edge stand-in, so it cannot drift from
    `project_edge`: the deal fold of `project_subgraph` (`deal_end`: one endpoint is a canon
    deal, which projects as an Event), the licence-issuer fold of `_license_fold`, which
    returns "License:authority", the event-organizer fold of `_event_organizer_fold`, which
    returns "Event:organizer", the wallet fold of `_wallet_route`, then
    `project_edge` with its range guard. A deal endpoint returns "Event" for an involve verb
    and None for any other, since the projector skips those; a wallet fold returns
    "CryptoWallet:holder". `role` and `has_post` reach the office-holding classifier. Pass
    the schemas the projector gives the endpoints: an Organization owned by a LegalEntity
    is already a Company there."""
    if deal_end:
        return "Event" if verb in model_spec.DEAL_INVOLVE_VERBS else None
    edge = {"edge_id": "ROUTE", "source": "A", "target": "B",
            "relationship_canonical": verb, "role": role,
            "post": "POST" if has_post else "", "source_ids": ""}
    node_types = {"A": src_schema, "B": tgt_schema}
    if _license_fold(edge, node_types):
        return "License:authority"
    if _event_organizer_fold(edge, node_types):
        return "Event:organizer"
    how, _owner, _asset = _wallet_route(edge, is_leaf, node_types)
    if how == "HOLDER":
        return "CryptoWallet:holder"
    from types import SimpleNamespace
    positions = {"POST": {"id": "POST", "name": "post"}} if has_post else {}
    ents, _audit_row = project_edge(
        edge, SimpleNamespace(documents={}), positions, is_leaf, [],
        wallet_link=(how == "LINK"),
        schema_of={entity_id(k): v for k, v in node_types.items()})
    return [e["schema"] for e in ents if e["schema"] != "Position"][-1]


def _interval_props_inline(edge: dict, props: dict, findings: list):
    for col in ("startDate", "endDate"):
        iso, dflag = normalize_date(edge.get(col))
        if iso:
            _addp(props, col, iso)
        elif dflag and (edge.get(col) or "").strip():
            findings.append(f"{dflag} on edge {edge['edge_id']} {col}")


def _audit(edge, schema, eid, s, t, polarity, is_leaf, flags):
    return {
        "edge_id": edge["edge_id"], "verb": edge["relationship_canonical"],
        "ftm_schema": schema, "ftm_id": eid, "src": s, "tgt": t,
        "polarity": polarity, "tier": edge.get("tier", ""), "leaf": str(is_leaf),
        "source_ids": ";".join(split_ids(edge.get("source_ids", ""))),
        "flags": ";".join(flags),
    }


# --------------------------------------------------------------------------- #
# documents
# --------------------------------------------------------------------------- #
def project_document(doc: dict) -> dict:
    props: dict = {}
    _addp(props, "title", doc.get("name") or doc.get("id"))
    _addp(props, "sourceUrl", doc.get("sourceUrl"))
    iso, _ = normalize_date(doc.get("date"))
    _addp(props, "publishedAt", iso)
    _addp(props, "contentHash", doc.get("contentHash"))   # Document:contentHash (C4)
    return {"id": entity_id(doc["id"]), "schema": "Document", "properties": props}


# --------------------------------------------------------------------------- #
# orchestration
# --------------------------------------------------------------------------- #
def load_position_nodes(source: CanonSource, post_ids: set) -> dict:
    """Read-only pull of the Position nodes referenced by edges' `post` column
    (the Occupancy materialization inputs -- they are not edge endpoints, so the
    dossier loader does not include them)."""
    if not post_ids:
        return {}
    return {n["id"]: n for n in _read(source.nodes) if n["id"] in post_ids}


def project_subgraph(sg: Subgraph, position_nodes: dict,
                     event_category_ok: bool = True) -> ExportResult:
    findings: list = []
    entities: list = []
    audit: list = []
    node_types: dict = {}

    valid_endpoints = set(sg.nodes) | set(sg.documents) | set(sg.deals)
    deal_ids = set(sg.deals)
    ordered = ([(e, False) for e in sorted(sg.core_edges, key=lambda e: e["edge_id"])]
               + [(e, True) for e in sorted(sg.leaf_edges, key=lambda e: e["edge_id"])])

    # pre-pass (decision #7): fold each deal's PARTICIPATED_IN / SIGNED / FACILITATED
    # edges into the Event's `involved` list (ordered, deduped). Computed before the
    # deals are projected so the Event carries its participants.
    deal_involved: dict = {}
    folded_edge_ids: set = set()
    for edge, _is_leaf in ordered:
        s, t = edge["source"], edge["target"]
        if s not in deal_ids and t not in deal_ids:
            continue
        deal_id = s if s in deal_ids else t
        party = t if s in deal_ids else s
        if (edge["relationship_canonical"] in model_spec.DEAL_INVOLVE_VERBS
                and party in valid_endpoints and party not in deal_ids):
            lst = deal_involved.setdefault(deal_id, [])
            pe = entity_id(party)
            if pe not in lst:
                lst.append(pe)
            folded_edge_ids.add(edge["edge_id"])

    # nodes (endpoints) -- deterministic by id; plus any native Identification
    # entities (CRD/SEC#/FEC/PFID/... carried with their scheme) the node spawns.
    seen_ident: set = set()
    for nid in sorted(sg.nodes):
        ent, ftm, idents = project_node(sg.nodes[nid], sg, findings)
        if ent is not None:
            entities.append(ent)
            node_types[nid] = ftm
            for idn in idents:
                if idn["id"] in seen_ident:
                    continue
                seen_ident.add(idn["id"])
                entities.append(idn)
                node_types[idn["id"].replace(model_spec.ENTITY_ID_PREFIX, "", 1)] = \
                    "Identification"
    # deals -> Event (decision #7) -- deterministic by id
    for did in sorted(sg.deals):
        ent = project_deal(sg.deals[did], sg, deal_involved.get(did, []),
                           findings, event_category_ok)
        entities.append(ent)
        node_types[did] = "Event"
    # documents
    for sid in sorted(sg.documents):
        entities.append(project_document(sg.documents[sid]))

    # an Organization that is the asset of an ownership edge projects as Company. The
    # installed model's Organization "cannot be owned by another (see Company)", and its
    # Company "can be owned by other legal entities". Only the schema label changes: the identity props were gated
    # for Organization, and Company carries every one of them.
    org_ents = {e["id"]: e for e in entities if e["schema"] == "Organization"}
    for edge, is_leaf in ordered:
        s, t = edge["source"], edge["target"]
        if (s in deal_ids or t in deal_ids
                or s not in valid_endpoints or t not in valid_endpoints):
            continue
        verb = edge["relationship_canonical"]
        if verb in model_spec.OWNERSHIP_VERBS:
            owner, asset = s, t
        elif ((is_leaf and verb in model_spec.LEAF_OWNERSHIP_VERBS)
              or verb in model_spec.OWNERSHIP_INVERT_VERBS):
            owner, asset = t, s
        else:
            continue
        ent = org_ents.get(entity_id(asset))
        if (ent is None or ent["schema"] != "Organization"
                or node_types.get(owner) not in model_spec.LEGALENTITY_SCHEMAS
                or (sg.nodes[asset].get("classification") or "").strip()
                in model_spec.UNOWNABLE_CLASSIFICATIONS):
            continue
        ent["schema"] = "Company"
        node_types[asset] = "Company"
        findings.append(f"OWNED_ORG_AS_COMPANY {asset} '{_a(sg.nodes[asset].get('name'))}' "
                        f"(asset of {edge['edge_id']} {verb})")
    # a canon Event node that is a case projects as CourtCase (F-court, map section 1
    # amended 2026-11-29 under Lock 6): its subtype names litigation, or a court-party verb
    # runs into it from a non-Event source. Only the schema label changes: an Event and a
    # CourtCase take the same Thing props, and no other prop was emitted for the node.
    case_ids = {nid for nid, n in sg.nodes.items()
                if n.get("schema") == "Event"
                and (n.get("subtype_legacy") or "").strip() in model_spec.CASE_SUBTYPES}
    for edge, _is_leaf in ordered:
        s, t = edge["source"], edge["target"]
        if (edge["relationship_canonical"] in model_spec.COURT_PARTY_VERBS
                and t in sg.nodes and sg.nodes[t].get("schema") == "Event"
                and node_types.get(s) not in (None, "Event")):
            case_ids.add(t)
    ev_ents = {e["id"]: e for e in entities if e["schema"] == "Event"}
    for nid in sorted(case_ids):
        ent = ev_ents.get(entity_id(nid))
        if ent is None:
            continue
        ent["schema"] = "CourtCase"
        node_types[nid] = "CourtCase"
        findings.append(f"EVENT_AS_COURTCASE {nid} '{_a(sg.nodes[nid].get('name'))}'")
    schema_of = {e["id"]: e["schema"] for e in entities}

    # wallet entities, so an ownership edge into a wallet can fold into its holder (map 1a)
    wallet_ents = {e["id"]: e for e in entities if e["schema"] == "CryptoWallet"}
    # licence entities, so an issuer edge can fold into License:authority
    license_ents = {e["id"]: e for e in entities if e["schema"] == "License"}
    license_folded = 0
    # event entities, so an organizer edge can fold into Event:organizer
    event_ents = {e["id"]: e for e in entities if e["schema"] == "Event"}
    organizer_folded = 0

    # edges (core then leaf, each by edge_id).
    skipped = 0
    folded = 0
    wallet_folded = 0
    seen_pos = set()
    contract_ents: dict = {}      # one Contract per award id
    for edge, is_leaf in ordered:
        s, t = edge["source"], edge["target"]
        # deal-touching edges: involve verbs already folded into Event:involved;
        # any other verb on a deal endpoint is skipped (recorded) -- the signed map
        # only sanctions the involve verbs for the Event hub.
        if s in deal_ids or t in deal_ids:
            deal_id = s if s in deal_ids else t
            if edge["edge_id"] in folded_edge_ids:
                party = t if s in deal_ids else s
                audit.append({
                    "edge_id": edge["edge_id"], "verb": edge["relationship_canonical"],
                    "ftm_schema": "Event:involved", "ftm_id": entity_id(deal_id),
                    "src": entity_id(party), "tgt": entity_id(deal_id),
                    "polarity": "FOLDED", "tier": edge.get("tier", ""),
                    "leaf": str(is_leaf),
                    "source_ids": ";".join(split_ids(edge.get("source_ids", ""))),
                    "flags": "FOLDED_INTO_EVENT_INVOLVED"})
                folded += 1
            else:
                findings.append(
                    f"EDGE_SKIPPED_DEAL_NONINVOLVE {edge['edge_id']} "
                    f"{edge['relationship_canonical']} endpoint={deal_id} "
                    "(Event hub sanctions only involve verbs; not projected)")
                audit.append({
                    "edge_id": edge["edge_id"], "verb": edge["relationship_canonical"],
                    "ftm_schema": "SKIPPED", "ftm_id": "", "src": s, "tgt": t,
                    "polarity": "", "tier": edge.get("tier", ""), "leaf": str(is_leaf),
                    "source_ids": "", "flags": "SKIPPED_DEAL_NONINVOLVE"})
                skipped += 1
            continue
        if s not in valid_endpoints or t not in valid_endpoints:
            bad = s if s not in valid_endpoints else t
            findings.append(
                f"EDGE_SKIPPED_NONNODE_ENDPOINT {edge['edge_id']} "
                f"{edge['relationship_canonical']} endpoint={bad} "
                f"(no FtM node type in signed map; not projected)")
            audit.append({
                "edge_id": edge["edge_id"], "verb": edge["relationship_canonical"],
                "ftm_schema": "SKIPPED", "ftm_id": "", "src": s, "tgt": t,
                "polarity": "", "tier": edge.get("tier", ""), "leaf": str(is_leaf),
                "source_ids": "", "flags": "SKIPPED_NONNODE_ENDPOINT"})
            skipped += 1
            continue
        if _license_fold(edge, node_types):
            _fold_license_issuer(edge, license_ents[entity_id(t)], findings)
            audit.append({
                "edge_id": edge["edge_id"], "verb": edge["relationship_canonical"],
                "ftm_schema": "License:authority", "ftm_id": entity_id(t),
                "src": entity_id(s), "tgt": entity_id(t),
                "polarity": "FOLDED", "tier": edge.get("tier", ""), "leaf": str(is_leaf),
                "source_ids": ";".join(split_ids(edge.get("source_ids", ""))),
                "flags": "FOLDED_INTO_LICENSE_AUTHORITY"})
            license_folded += 1
            continue
        if _event_organizer_fold(edge, node_types):
            _addp(event_ents[entity_id(t)]["properties"], "organizer", entity_id(s))
            audit.append({
                "edge_id": edge["edge_id"], "verb": edge["relationship_canonical"],
                "ftm_schema": "Event:organizer", "ftm_id": entity_id(t),
                "src": entity_id(s), "tgt": entity_id(t),
                "polarity": "FOLDED", "tier": edge.get("tier", ""), "leaf": str(is_leaf),
                "source_ids": ";".join(split_ids(edge.get("source_ids", ""))),
                "flags": "FOLDED_INTO_EVENT_ORGANIZER"})
            organizer_folded += 1
            continue
        route, owner, asset = _wallet_route(edge, is_leaf, node_types)
        if route == "HOLDER":
            _addp(wallet_ents[entity_id(asset)]["properties"], "holder", entity_id(owner))
            audit.append({
                "edge_id": edge["edge_id"], "verb": edge["relationship_canonical"],
                "ftm_schema": "CryptoWallet:holder", "ftm_id": entity_id(asset),
                "src": entity_id(owner), "tgt": entity_id(asset),
                "polarity": "FOLDED", "tier": edge.get("tier", ""), "leaf": str(is_leaf),
                "source_ids": ";".join(split_ids(edge.get("source_ids", ""))),
                "flags": "FOLDED_INTO_WALLET_HOLDER"})
            wallet_folded += 1
            continue
        ents, arow = project_edge(edge, sg, position_nodes, is_leaf, findings,
                                  wallet_link=(route == "LINK"), schema_of=schema_of)
        for e in ents:
            if e["schema"] == "Position":
                if e["id"] in seen_pos:      # dedup materialized positions
                    continue
                seen_pos.add(e["id"])
                node_types.setdefault(e["id"].replace(model_spec.ENTITY_ID_PREFIX, ""),
                                      "Position")
            elif e["schema"] == "Contract":
                if e["id"] in contract_ents:     # a second edge on the same award adds, never repeats
                    for prop, vals in e["properties"].items():
                        for val in vals:
                            _addp(contract_ents[e["id"]]["properties"], prop, val)
                    continue
                contract_ents[e["id"]] = e
                node_types.setdefault(e["id"].replace(model_spec.ENTITY_ID_PREFIX, "", 1), "Contract")
            entities.append(e)
        audit.append(arow)

    from collections import Counter
    ftm_mix = Counter(e["schema"] for e in entities)
    stats = {
        "core_edges": len(sg.core_edges), "leaf_edges": len(sg.leaf_edges),
        "canon_nodes": len(sg.nodes), "canon_docs": len(sg.documents),
        "canon_deals": len(sg.deals),
        "ftm_entities": len(entities), "ftm_schema_mix": dict(ftm_mix),
        "edges_skipped": skipped, "edges_folded": folded,
        "edges_folded_wallet_holder": wallet_folded,
        "edges_folded_license_authority": license_folded,
        "edges_folded_event_organizer": organizer_folded,
        "contracts_materialized": len(contract_ents), "findings": len(findings),
    }
    return ExportResult(sg.anchor, entities, audit, node_types, findings, stats)


def build_export(anchor: str, source: CanonSource,
                 event_category_ok: bool = True) -> ExportResult:
    sg = load_subgraph(anchor, source)
    post_ids = {(e.get("post") or "").strip()
                for e in sg.core_edges if (e.get("post") or "").strip()}
    position_nodes = load_position_nodes(source, post_ids)
    result = project_subgraph(sg, position_nodes, event_category_ok)
    result.subgraph = sg
    return result


def _a(s: str) -> str:
    """ASCII-safe (Windows cp1252 stdout lane)."""
    return (s or "").encode("ascii", "replace").decode("ascii")

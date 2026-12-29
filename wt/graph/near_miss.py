"""Extraction-side near-miss check, Phase 0.

Flag candidate node rows against canon BEFORE they become lead-tier rows, so a
minted duplicate is caught at intake instead of reaching the human gate as
noise. Phase 0 is a deterministic-ID probe plus a within-1-token distinctive-set
scan, reusing wt.sources._base.names. No model.

Reads canon, writes nothing canonical: callers stage the report to work/.

Dispositions:
  CLEAR  - genuinely new, no neighbour in canon.
  LINK   - a deterministic ID matches an existing node whose name agrees.
  HOLD   - a name near-neighbour exists (a likely duplicate, or the
           parent/sub trap: LP vs LLC, Fund I vs II, suffix variants).
  REVIEW - a 1-token core miss, an ID/name conflict, or a new spine-family
           node; with no neighbour, a name in a script the fold keeps as written
           (script_unread), a name read without its vowels (script_lossy), or a
           word written in two scripts (mixed_script).

Safety invariant: HOLD is the default for any ambiguity; LINK requires a hard
ID, never a name hunch; an all-spine-family pair never CLEARs on name alone. The
check only flags. It never merges and never decides distinct; that stays at
adjudication.

The ID probe reads its identifier columns, encodings and LINK-capable anchors
from wt.graph.anchor_taxonomy: a hard ID is an
anchor whose agreement the ratified taxonomy grades decisive.

Names in other scripts. names.tokenize folds a
non-ASCII name to Latin, and parse() first drops legal forms written in their
own script (ТОВ, ПАО, A.Ş.), so ТОВ «АЛЬФА» meets Alfa LLC. Three rules keep
that honest. A CLEAR means the check read the whole name: letters in a script
the fold does not read (Arabic, CJK, ...) make it REVIEW `script_unread`. A
word written in two scripts (ВОЕING) is named in the basis (`mixed_script`),
and with no neighbour it is REVIEW, not CLEAR. A match whose two names share no
script is marked `;cross_script`, because it exists only through the fold: a
transliteration proposes, an identifier settles. A match on a name that also
holds unread letters says so (`;script_unread`).

Arabic and Hebrew (second pass, same day). The fold reads them without their
vowels, so their tokens rarely equal a romanization's. A candidate in either
script is compared by consonant skeleton (fold.skeleton) against every node
name, and a Latin candidate against every node name written in either script;
a shared skeleton of four letters or more is a HOLD (`skeleton_match`), never
more. With no neighbour such a name is REVIEW `script_lossy`, not CLEAR.
Chinese, Japanese, Korean and the other scripts kept as written match only the
same letters in the same script.

Word breaks (2026-12-29). The scan compares sets of words, so two spellings that
split a name differently could share no word: Fern Vale and Fernvale, Ali Reza and
Alireza, a pinyin given name written as one word or two. A name is also compared by
its letters with the breaks taken out (_joined_keys), and the same letters are a
HOLD (`joined_match`), with the legal form or the numeral named when it differs.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field

import pandas as pd

from wt import paths
from wt.graph import anchor_taxonomy as at
from wt.sources._base import fold, names

# The name tokens of a family of firms a desk presumes distinct until a filing proves otherwise. Empty until named.
SPINE_FAMILY = frozenset()

# General-purpose vocab. The per-source resolvers keep their own tuned sets
# (see names.py docstring); this check is source-agnostic, so it defines a
# neutral legal-form / generic / related-vehicle vocabulary here.
FORM_TOKENS = {
    "lp", "llp", "lllp", "llc", "pllc", "ltd", "limited", "inc", "incorporated",
    "corp", "corporation", "co", "company", "plc", "sa", "sas", "ag", "gmbh",
    "nv", "bv", "sarl", "kk", "oy", "ab", "asa", "spa", "srl", "kg", "ldc",
    "lc", "pc",
}
GENERIC = {"the", "of", "and", "a", "an", "for", "de", "la", "el"}
# Related-vehicle markers (GP / adviser / holding / sub-vehicle), mirroring the
# edgar resolver's ROLE_TOKENS so extra_role flags the fund-vs-GP trap family.
ROLE_TOKENS = {
    "gp", "management", "mgmt", "managers", "manager", "advisor", "advisors",
    "adviser", "advisers", "associates", "holdings", "holdco", "holding",
    "aiv", "spv", "issuer",
}

DISPOSITIONS = ("CLEAR", "LINK", "HOLD", "REVIEW")

# A consonant skeleton shorter than this collides too freely to flag (fold.skeleton).
SKELETON_MIN = 4

# Generic / common-name tokens that do not, on their own, make two names the
# same entity (Phase 1). Used by the containment rule's distinctiveness
# guard — a containment whose smaller core is ALL generic is NOT a HOLD ("Zeta
# Global" must not collapse on "global" alone) — and as a floor for the
# acronym bridge. Seeded from one ingest's delta list.
STOPLIST = {
    "group", "groups", "financial", "finance", "technologies", "technology",
    "tech", "global", "labs", "lab", "laboratories", "us", "usa", "american",
    "department", "dept", "capital", "partners", "ventures", "holdings",
    "holding", "fund", "funds", "trust", "company", "international", "national",
    "systems", "solutions", "services", "industries", "industry", "associates",
    "management",
}

# Acronym/initialism bridge knobs (Phase 1). An acronym token is an ALL-CAPS run
# of 3-6 letters in the ORIGINAL name (PIF, QCG, GSI) that is not a legal-form,
# role, or generic word. Matching is done on contiguous substrings of an
# initialism so a shared leading token ("State" in "State Public Investment
# Fund") or a trailing generic ("Fund" in "...Improvement Fund") drops out.
_ACRO_RE = re.compile(r"[A-Z]{3,6}")
_ACRO_MIN = 3
_ACRO_MAX = 6


def parse(name):
    """Distinctive-set parse with the near-miss vocab (dots stripped).
    Legal forms written in their own script drop first (an ASCII name is untouched)."""
    return names.parse(fold.strip_native_forms(name), form_tokens=FORM_TOKENS,
                       generic=GENERIC, role_tokens=ROLE_TOKENS)


def _reading_cores(name):
    """The distinctive core of `name`, then that of each alternate reading of it
    (fold.variants): a Latin spelling can meet a Cyrillic name through one only (Petrov
    against Петров). An ASCII name has its one core."""
    out = [parse(name)["core"]]
    s = name or ""
    if not s.isascii():
        for v in fold.variants(fold.strip_native_forms(s))[1:]:
            c = names.parse(v, form_tokens=FORM_TOKENS, generic=GENERIC,
                            role_tokens=ROLE_TOKENS)["core"]
            if c and c not in out:
                out.append(c)
    return out


def _joined_keys(name):
    """names.joined_keys over every reading of `name`: once over every word that is not a legal
    form, so that De Vale meets DeVale and a name made of numerals has a key, and once over the
    distinctive core, so that a leading "the" does not hide a match."""
    s = fold.strip_native_forms(name or "")
    keys = set()
    for text in [s] + (fold.variants(s)[1:] if not s.isascii() else []):
        toks, core = names.tokenize(text), parse(text)["core"]
        keys |= names.joined_keys(t for t in toks if t not in FORM_TOKENS)
        keys |= names.joined_keys(t for t in toks if t in core)
    return frozenset(keys)


def _acro_tokens(name):
    """ALL-CAPS 3-6 letter runs in the original name, minus form/role/generic."""
    drop = FORM_TOKENS | ROLE_TOKENS | GENERIC | STOPLIST
    return {t for t in (m.group(0).lower() for m in _ACRO_RE.finditer(name or ""))
            if t not in drop}


def _initials(name, core):
    """Initialism of the core tokens in source order (e.g. 'spif')."""
    return "".join(t[0] for t in names.tokenize(name) if t in core)


def _substrings(s, lo=_ACRO_MIN, hi=_ACRO_MAX):
    """Contiguous substrings of `s` with length in [lo, hi]."""
    out = set()
    n = len(s)
    for length in range(lo, min(hi, n) + 1):
        for i in range(0, n - length + 1):
            out.add(s[i:i + length])
    return out


def _proper_containment(a, b, stoplist=STOPLIST):
    """True iff one core is a PROPER subset of the other and the smaller core
    keeps a distinctive (non-stoplist) token.

    Catches the subset/superset duplicate the within-1-token scan misses
    (three names on one list), while a smaller core that is all-generic
    ("global"/"group" alone) is rejected (no over-HOLD)."""
    if not a or not b or a == b:
        return False
    if a < b:
        smaller = a
    elif b < a:
        smaller = b
    else:
        return False
    return bool(smaller - stoplist)


# --- id normalisation ------------------------
# The identifier list, its encodings and the LINK-capable anchors come from
# wt.graph.anchor_taxonomy: the bare FtM-named columns (cikCode, uniqueEntityId,
# ...) are read, both token separators parse, a bare registrationNumber is lead
# and never labelled CIK, and only an anchor whose agreement is decisive may LINK;
# an aggregator id (LittleSis) or a ticker is corroboration, so it HOLDs.

LINKABLE = frozenset(a.key for a in at.ANCHORS if at.can_link(a.family, a.key))
_ID_COLUMNS = tuple(c for c in at.COLUMNS if c != "key_identifier")
# candidate short keys (the pre-IDCOLS candidate shape) -> (column, scheme)
_CAND_KEYS = {"cik": ("cikCode", ""), "lei": ("leiCode", ""), "ein": ("taxNumber", "EIN"),
              "ticker": ("ticker", ""), "pfid": ("registrationNumber", "PFID"),
              "uei": ("uniqueEntityId", "")}


def _family(schema):
    return at.SCHEMA_FAMILY.get(str(schema or "").strip(), "LegalEntity")


def _tok(key):
    """Index token from a taxonomy key: ANCHOR[:SCHEME]:value."""
    if not key:
        return ""
    k, scheme, v = key
    return ":".join([k.upper()] + ([scheme] if scheme else []) + [str(v)])


def _anchor_of(tok):
    return tok.split(":", 1)[0].lower()


def _indexed(family, key):
    """Index a token whose anchor is at least corroboration (a lead, the bare
    registrationNumber, never enters the id index) and whose value passes its scheme's
    check digit: the taxonomy drops a value that fails it, so a shared typo never LINKs."""
    if not key:
        return False
    a = at.anchor(family, key[0])
    return bool(a) and a.agree >= at.CORROBORATION and at.valid(key[0], key[1], key[2])


def _canon_id(typ, val, family="LegalEntity"):
    """Index token for one identifier from any of its encodings: a candidate short
    key (cik, lei, ein, ticker, pfid, uei), a canon column name, or a scheme key."""
    typ, val = (typ or "").strip(), (val or "").strip()
    if not (typ and val):
        return ""
    column, scheme = _CAND_KEYS.get(typ.lower(), (None, None))
    if column is None:
        column, scheme = (typ, "") if typ in at.COLUMNS else ("external_ids", typ.upper())
    key = at.id_key(family, column, scheme, val)
    return _tok(key) if _indexed(family, key) else ""


def _split_semic(s):
    return [t for t in (s or "").replace("\n", ";").split(";") if t.strip()]


def _tok_to_id(tok, column, family="LegalEntity"):
    """Index token for one KEY:VALUE / KEY=VALUE / bare token read from `column`."""
    scheme, val = at.parse_token(tok)
    key = at.id_key(family, column, scheme, val)
    return _tok(key) if _indexed(family, key) else ""


def _node_id_tokens(row, family="LegalEntity"):
    out = set()
    for col in _ID_COLUMNS + at.TOKEN_COLUMNS:
        for tok in _split_semic(str(row.get(col, "") or "")):
            out.add(_tok_to_id(tok, col, family))
    return {t for t in out if t}


def _cand_id_tokens(cand, family="LegalEntity"):
    out = _node_id_tokens(cand, family)
    for typ in _CAND_KEYS:
        val = str(cand.get(typ, "") or "").strip()
        if val:
            out.add(_canon_id(typ, val, family))
    return {t for t in out if t}


# --- name helpers -----------------------------------------------------------

def _schema_key(s):
    s = (s or "").strip().lower()
    if s.startswith("org"):
        return "org"
    if s.startswith("per"):
        return "per"
    if s.startswith("sec"):
        return "sec"
    return s


def _aliases(row):
    raw = (row.get("alias") or "").replace(";", "|")
    return [a.strip() for a in raw.split("|") if a.strip()]


def _core_dist(a, b):
    """Largest one-sided token difference between two core sets.

    0 = same distinctive core; 1 = an extra token or a single substitution.
    """
    return max(len(a - b), len(b - a))


def _agrees(core, rec_cores):
    """ID-match name agreement: exact or subset core against any node name."""
    if not core:
        return True
    return any(core == c or core <= c or c <= core for c in rec_cores)


# --- index ------------------------------------------------------------------

@dataclass
class _NodeRec:
    nid: str
    name: str
    schema: str
    cores: list           # core token sets for name + each alias
    ids: set
    is_spine_family: bool
    parsed: dict          # parse() of the primary name, for reject_rules
    acro: set = field(default_factory=set)   # ALL-CAPS acronym tokens (3-6)
    scripts: frozenset = frozenset()          # scripts across the name and aliases
    skels: frozenset = frozenset()            # skeletons of every name and alias
    skels_lossy: frozenset = frozenset()      # skeletons of the Arabic or Hebrew ones
    joined: frozenset = frozenset()           # letters of every name and alias, word breaks out


def build_index(nodes):
    """One pass over canon: per-node record + core-token, id, and acronym maps.

    Returns ``(recs, token_index, id_index, acro_index, initials_index)``.
    ``acro_index`` maps a node acronym token (PIF) -> nids; ``initials_index``
    maps contiguous substrings of each node's core-initialism -> nids. Together
    they bridge an acronym to its expansion in EITHER direction even when the
    two names share no core token (an initialism and its long form).
    """
    recs, token_index, id_index = {}, {}, {}
    acro_index, initials_index = {}, {}
    for _, row in nodes.iterrows():
        nid = (row.get("id") or "").strip()
        if not nid:
            continue
        name = (row.get("name") or "").strip()
        all_names = [n for n in [name] + _aliases(row) if n]
        cores = []
        for n in all_names:
            cores += [c for c in _reading_cores(n) if c and c not in cores]
        toks = set()
        for n in all_names:
            toks |= set(names.tokenize(n))
        acro = set()
        for n in all_names:
            acro |= _acro_tokens(n)
        rec = _NodeRec(nid=nid, name=name, schema=_schema_key(row.get("schema")),
                       cores=cores, ids=_node_id_tokens(row, _family(row.get("schema"))),
                       is_spine_family=bool(SPINE_FAMILY & set(toks)), parsed=parse(name),
                       acro=acro,
                       scripts=frozenset().union(*(fold.scripts(n) for n in all_names)),
                       skels=_skeletons(all_names),
                       skels_lossy=_skeletons([n for n in all_names if fold.lossy(n)]),
                       joined=frozenset().union(*(_joined_keys(n) for n in all_names)))
        recs[nid] = rec
        for c in rec.cores:
            for t in c:
                token_index.setdefault(t, set()).add(nid)
        for i in rec.ids:
            id_index.setdefault(i, set()).add(nid)
        for a in acro:
            acro_index.setdefault(a, set()).add(nid)
        for n in all_names:
            for sub in _substrings(_initials(n, parse(n)["core"])):
                initials_index.setdefault(sub, set()).add(nid)
    return recs, token_index, id_index, acro_index, initials_index


# --- check ------------------------------------------------------------------

@dataclass
class Match:
    node_id: str
    node_name: str
    kind: str        # id | id_conflict | id_corroboration | core_match | joined
    basis: str       #   | core_containment | acronym | skeleton | core_near


@dataclass
class Finding:
    cand_id: str
    cand_name: str
    disposition: str
    near_id: str = ""
    near_name: str = ""
    basis: str = ""
    matches: list = field(default_factory=list)

    def note(self):
        if self.disposition == "LINK":
            return f"[LINK {self.near_id}: {self.basis}]"
        if self.disposition in ("HOLD", "REVIEW") and self.near_id:
            return f"[POSSIBLE_DUPLICATE: near {self.near_id} ({self.basis})]"
        return ""


_PAREN = re.compile(r"\([^)]*\)")


def _skeletons(all_names):
    """Skeletons of each name, and of each with its bracketed part removed ("Avery
    Lindqvist (AL)"), at SKELETON_MIN letters or more."""
    keys = set()
    for n in all_names:
        for v in {n, _PAREN.sub(" ", n)}:
            k = fold.skeleton(v)
            if len(k) >= SKELETON_MIN:
                keys.add(k)
    return frozenset(keys)


def build_skeleton_index(recs):
    """skeleton -> node ids, over every name ("all") and over the Arabic and Hebrew
    names only ("lossy")."""
    out = {"all": {}, "lossy": {}}
    for nid, rec in recs.items():
        for k in rec.skels:
            out["all"].setdefault(k, set()).add(nid)
        for k in rec.skels_lossy:
            out["lossy"].setdefault(k, set()).add(nid)
    return out


def build_joined_index(recs):
    """letters with the word breaks out -> node ids, over every name and alias."""
    out = {}
    for nid, rec in recs.items():
        for k in rec.joined:
            out.setdefault(k, set()).add(nid)
    return out


def check_candidate(cand, recs, token_index, id_index, acro_index, initials_index,
                    skel_index=None, joined_index=None):
    name = str(cand.get("name", "") or "").strip()
    cand_schema = _schema_key(cand.get("schema"))
    p = parse(name)
    core = p["core"]
    cand_cores = [core] + _reading_cores(name)[1:]
    cand_ids = _cand_id_tokens(cand, _family(cand.get("schema")))
    is_cerb = bool(SPINE_FAMILY & set(names.tokenize(name)))
    matches = []

    # 1. deterministic-ID probe. A shared anchor whose agreement is decisive and
    # whose names agree is the one LINK signal; a shared corroboration-grade id
    # (an aggregator's, a ticker) is a HOLD; a shared id under a disagreeing
    # name is a conflict either way.
    hit = set()
    for tok in cand_ids:
        hit |= id_index.get(tok, set())
    for nid in sorted(hit):
        rec = recs[nid]
        shared = sorted(cand_ids & rec.ids)
        which = ",".join(shared)
        linkable = [t for t in shared if _anchor_of(t) in LINKABLE]
        # a decisive anchor both carry with different values (one CIK, two LEIs) is a conflict whatever else is shared
        rec_only = {_anchor_of(t) for t in rec.ids - cand_ids}
        disagree = sorted({_anchor_of(t) for t in cand_ids - rec.ids
                           if _anchor_of(t) in LINKABLE and _anchor_of(t) in rec_only})
        if not any(_agrees(cc, rec.cores) for cc in cand_cores):
            matches.append(Match(nid, rec.name, "id_conflict", f"id:{which}"))
        elif disagree:
            matches.append(Match(nid, rec.name, "id_conflict",
                                 f"id_disagree:{','.join(disagree)};shared:{which}"))
        elif linkable:
            matches.append(Match(nid, rec.name, "id", f"id_match:{which}"))
        else:
            matches.append(Match(nid, rec.name, "id_corroboration",
                                 f"{_anchor_of(shared[0])}_id:{which}"))

    # 2. distinctive-set near-neighbour scan, blocked by shared core token.
    # An exact core (best==0) is a core_match as before; otherwise a proper
    # subset/superset with a distinctive smaller core is a core_containment
    # (HOLD regardless of token-gap size, so a contained name is never a CLEAR); a bare
    # 1-token gap stays a core_near.
    # Every reading of the candidate is blocked and scored against every reading of the
    # node; an ASCII name has one reading.
    if any(cand_cores):
        blocked = set()
        for cc in cand_cores:
            for t in cc:
                blocked |= token_index.get(t, set())
        for nid in blocked:
            rec = recs[nid]
            if cand_schema and rec.schema and cand_schema != rec.schema:
                continue
            best = min((_core_dist(cc, c) for cc in cand_cores if cc for c in rec.cores),
                       default=99)
            if best == 0:
                rr = names.reject_rules(rec.parsed, p, role="asymmetric")
                matches.append(Match(nid, rec.name, "core_match",
                                     ",".join(rr) if rr else "core_match"))
            elif any(_proper_containment(cc, c) for cc in cand_cores if cc for c in rec.cores):
                matches.append(Match(nid, rec.name, "core_containment",
                                     "core_containment"))
            elif best == 1:
                matches.append(Match(nid, rec.name, "core_near",
                                     "core_token_diff:1"))

    # 2b. the same letters with other word breaks: a shared key where the sets of words differ.
    if joined_index is None:
        joined_index = build_joined_index(recs)
    exact = {m.node_id for m in matches if m.kind == "core_match"}
    for nid in sorted(set().union(*(joined_index.get(k, ()) for k in _joined_keys(name))) - exact):
        rec = recs[nid]
        if cand_schema and rec.schema and cand_schema != rec.schema:
            continue
        rr = [x for x in names.reject_rules(rec.parsed, p, role="asymmetric") if x != "core_token_diff"]
        matches.append(Match(nid, rec.name, "joined", ",".join(["joined_match"] + rr)))

    # 3. acronym/initialism bridge (catches neighbours sharing no core token).
    # candidate-initialism substring <-> a node acronym token, and a candidate
    # acronym token <-> a node-initialism substring. Same-schema only; never
    # over a node already held as an exact/containment core match.
    strong = {m.node_id for m in matches
              if m.kind in ("core_match", "joined", "core_containment")}
    acro_hits = set()
    for sub in _substrings(_initials(name, core)):
        acro_hits |= acro_index.get(sub, set())
    for tok in _acro_tokens(name):
        acro_hits |= initials_index.get(tok, set())
    for nid in acro_hits - strong:
        rec = recs[nid]
        if cand_schema and rec.schema and cand_schema != rec.schema:
            continue
        matches.append(Match(nid, rec.name, "acronym", "acronym_match"))

    # 4. consonant skeletons: an Arabic or Hebrew candidate
    # against every node name, a Latin candidate against the Arabic and Hebrew ones.
    cand_lossy = fold.lossy(name)
    if skel_index is None:
        skel_index = build_skeleton_index(recs)
    sk = fold.skeleton(name) if (cand_lossy or skel_index["lossy"]) else ""
    if len(sk) >= SKELETON_MIN:
        seen = strong | {m.node_id for m in matches if m.kind == "acronym"}
        for nid in sorted(skel_index["all" if cand_lossy else "lossy"].get(sk, set()) - seen):
            rec = recs[nid]
            if cand_schema and rec.schema and cand_schema != rec.schema:
                continue
            matches.append(Match(nid, rec.name, "skeleton", "skeleton_match"))

    # 5. the script rules: which matches exist only across scripts,
    # which words mix scripts, which scripts the fold could not read.
    cand_scripts = fold.scripts(name)
    cross = frozenset(m.node_id for m in matches
                      if cand_scripts and recs[m.node_id].scripts
                      and cand_scripts.isdisjoint(recs[m.node_id].scripts))
    return _decide(str(cand.get("cand_id", "") or ""), name, is_cerb, matches,
                   cross=cross, mixed=tuple(fold.mixed_tokens(name)),
                   unread=fold.unread(name), lossy=cand_lossy)


def _decide(cand_id, name, is_cerb, matches, cross=frozenset(), mixed=(), unread=(),
            lossy=()):
    f = Finding(cand_id=cand_id, cand_name=name, disposition="CLEAR",
                matches=matches)
    id_links = [m for m in matches if m.kind == "id"]
    id_conf = [m for m in matches if m.kind == "id_conflict"]
    id_corr = [m for m in matches if m.kind == "id_corroboration"]
    # representative = the cleanest core match: an exact duplicate (no reject
    # reason) first, then the fewest reject reasons (a plain form variant ahead
    # of a form+sibling difference).
    core_match = sorted((m for m in matches if m.kind == "core_match"),
                        key=lambda m: 0 if m.basis == "core_match"
                        else m.basis.count(",") + 1)
    joined = sorted((m for m in matches if m.kind == "joined"), key=lambda m: m.basis.count(","))
    core_cont = [m for m in matches if m.kind == "core_containment"]
    acro = [m for m in matches if m.kind == "acronym"]
    skel = [m for m in matches if m.kind == "skeleton"]
    core_near = [m for m in matches if m.kind == "core_near"]

    if id_links:
        m = id_links[0]
        f.disposition, f.near_id, f.near_name, f.basis = (
            "LINK", m.node_id, m.node_name, m.basis)
    elif id_conf:
        m = id_conf[0]
        basis = m.basis if m.basis.startswith("id_disagree:") else "id_name_conflict:" + m.basis
        f.disposition, f.near_id, f.near_name, f.basis = (
            "REVIEW", m.node_id, m.node_name, basis)
    elif id_corr:
        m = id_corr[0]
        f.disposition, f.near_id, f.near_name, f.basis = (
            "HOLD", m.node_id, m.node_name, m.basis)
    elif core_match:
        m = core_match[0]
        f.disposition, f.near_id, f.near_name, f.basis = (
            "HOLD", m.node_id, m.node_name, m.basis)
    elif joined:
        m = joined[0]
        f.disposition, f.near_id, f.near_name, f.basis = (
            "HOLD", m.node_id, m.node_name, m.basis)
    elif core_cont:
        m = core_cont[0]
        f.disposition, f.near_id, f.near_name, f.basis = (
            "HOLD", m.node_id, m.node_name, m.basis)
    elif acro:
        m = acro[0]
        f.disposition, f.near_id, f.near_name, f.basis = (
            "HOLD", m.node_id, m.node_name, m.basis)
    elif skel:
        m = skel[0]
        f.disposition, f.near_id, f.near_name, f.basis = (
            "HOLD", m.node_id, m.node_name, m.basis)
    elif core_near:
        m = core_near[0]
        f.disposition, f.near_id, f.near_name, f.basis = (
            "REVIEW", m.node_id, m.node_name, m.basis)
    elif is_cerb:
        f.disposition, f.basis = "REVIEW", "spine_family_new"

    # Spine floor: a spine-family candidate with any name neighbour is never
    # below HOLD (the mission spine, presumed distinct, the near-miss check / ER skill).
    if (is_cerb and f.disposition == "REVIEW"
            and (core_match or core_cont or acro or skel or core_near)):
        f.disposition = "HOLD"

    # Script floor: a CLEAR is a claim that the name has no neighbour,
    # and the check cannot make it about letters it did not read or a word that
    # mixes scripts. Otherwise the basis says what the match rests on.
    if f.disposition == "CLEAR":
        if unread:
            f.disposition, f.basis = "REVIEW", "script_unread:" + ",".join(unread)
        elif lossy:
            f.disposition, f.basis = "REVIEW", "script_lossy:" + ",".join(lossy)
        elif mixed:
            f.disposition, f.basis = "REVIEW", "mixed_script:" + ",".join(mixed)
    else:
        if f.near_id in cross:
            f.basis += ";cross_script"
        if mixed:
            f.basis += ";mixed_script"
        if unread:
            f.basis += ";script_unread:" + ",".join(unread)
        if lossy and not f.basis.startswith("skeleton_match"):
            f.basis += ";script_lossy:" + ",".join(lossy)
    return f


def check_candidates(candidates, nodes):
    recs, token_index, id_index, acro_index, initials_index = build_index(nodes)
    skel_index, joined_index = build_skeleton_index(recs), build_joined_index(recs)
    return [check_candidate(c, recs, token_index, id_index, acro_index,
                            initials_index, skel_index, joined_index) for c in candidates]


def to_report_df(findings):
    cols = ["cand_id", "cand_name", "disposition", "near_id", "near_name",
            "basis", "suggested_note", "all_matches"]
    rows = [{
        "cand_id": f.cand_id, "cand_name": f.cand_name,
        "disposition": f.disposition, "near_id": f.near_id,
        "near_name": f.near_name, "basis": f.basis, "suggested_note": f.note(),
        "all_matches": ";".join(f"{m.node_id}:{m.kind}" for m in f.matches),
    } for f in findings]
    return pd.DataFrame(rows, columns=cols)


# --- driver (stages to work/, never canonical) ------------------------------

def _load_candidates(path):
    return pd.read_csv(path, dtype=str).fillna("").to_dict("records")


def main(argv=None, decider=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    jev = "--jev" in argv
    argv = [a for a in argv if a != "--jev"]
    if not argv:
        print("usage: py -3.13 -m wt.graph.near_miss <candidates.csv> [out.csv] [--jev]")
        return 2
    out_path = argv[1] if len(argv) > 1 else str(paths.WORK / "near_miss_report.csv")
    candidates = _load_candidates(argv[0])
    nodes = pd.read_csv(paths.NODES, dtype=str).fillna("")
    findings = check_candidates(candidates, nodes)
    stats = {}
    if jev:
        # may raise CLEAR to REVIEW, never lowers.
        from wt.graph import near_miss_jev as nj
        if decider is None:
            from wt.decide.client import DecideClient
            decider = DecideClient(log_path=paths.WORK / "decide" / "decide_log.csv")
        nj.annotate(findings, candidates, nodes, decider, stats=stats)
        nj.to_report_df(findings).to_csv(out_path, index=False, encoding="utf-8")
    else:
        to_report_df(findings).to_csv(out_path, index=False, encoding="utf-8")
    counts = {d: 0 for d in DISPOSITIONS}
    for f in findings:
        counts[f.disposition] = counts.get(f.disposition, 0) + 1
    print("near-miss check (the near-miss check Phase 0): %d candidates" % len(findings))
    for d in DISPOSITIONS:
        print("  %-7s %d" % (d, counts[d]))
    if jev:
        raised = sum(1 for f in findings if f.basis.startswith("jev_neighbour:"))
        print("  jev second look: %d raised CLEAR->REVIEW; %d calls, %d input tokens, $%.6f"
              % (raised, stats.get("calls", 0), stats.get("input_tokens", 0),
                 stats.get("cost_usd", 0.0)))
    print("report -> %s (staged; no canonical write)" % out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

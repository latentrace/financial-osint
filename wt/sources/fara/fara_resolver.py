"""FARA registrant name gate (pure). Reuses the LP/LLC/role/numeral trap logic;
matches our node name to a FARA registrant row, never the wrong firm. FARA names
are ALL-CAPS with LLP/INC suffixes, so legal-form tokens are normalized away
unless BOTH sides assert a *conflicting* form.
"""
import re
from dataclasses import dataclass, field
from typing import List

from wt.sources._base.names import (  # noqa: F401 — ROMAN/_num re-exported
    ROMAN, _num, parse as _base_parse, reject_rules)

# Constant sets are fara policy and stay here (per _base design).
FORM_TOKENS = {"lp", "llc", "llp", "ltd", "inc", "incorporated", "plc", "pllc",
               "limited", "liability", "company", "partnership", "corp", "corporation"}
ROLE_TOKENS = {"associates", "consulting", "advisors", "advisory", "strategies",
               "solutions", "international", "global"}
GENERIC = {"the", "of", "a", "and"}


def _norm_forms(toks):
    """fara's legal-form canonicalizer: ALL-CAPS FARA suffixes collapse to
    llp/llc/lp/corp; spelled-out forms ('Limited Liability Company') reach the
    same canonical token as the abbreviation."""
    s = set(toks)
    forms = set()
    if "llp" in s:
        forms.add("llp")
    if "llc" in s or ({"limited", "liability", "company"} <= s):
        forms.add("llc")
    if "lp" in s or ({"limited", "partnership"} <= s):
        forms.add("lp")
    if "inc" in s or "incorporated" in s or "corp" in s or "corporation" in s:
        forms.add("corp")
    return forms


def parse(name):
    return _base_parse(name, form_tokens=FORM_TOKENS, generic=GENERIC,
                       role_tokens=ROLE_TOKENS, normalize_forms=_norm_forms)


def _reject(t, name):
    # fara checks role mismatch in BOTH directions (symmetric).
    return reject_rules(t, parse(name), role="symmetric")


@dataclass
class FaraRegistrant:
    reg_number: str
    name: str
    address: str = ""
    status: str = ""
    reg_date: str = ""
    term_date: str = ""


@dataclass
class FaraMatch:
    status: str = "no_match"      # matched | no_match | ambiguous
    reg_number: str = ""
    name: str = ""
    address: str = ""
    reg_status: str = ""
    reg_date: str = ""
    term_date: str = ""
    confidence: float = 0.0
    reject_reasons: List[str] = field(default_factory=list)
    candidate_regs: List[str] = field(default_factory=list)


def match_registrant(our_name, registrants):
    t = parse(our_name)
    hits = [r for r in registrants if not _reject(t, r.name)]
    if len(hits) == 1:
        r = hits[0]
        return FaraMatch("matched", r.reg_number, r.name, r.address, r.status,
                         r.reg_date, r.term_date, 0.95)
    if len(hits) > 1:
        return FaraMatch("ambiguous", confidence=0.5,
                         reject_reasons=[f"{len(hits)} registrants match"],
                         candidate_regs=[r.reg_number for r in hits])
    reasons = sorted({x for r in registrants for x in _reject(t, r.name)})
    return FaraMatch("no_match", reject_reasons=reasons,
                     candidate_regs=[r.reg_number for r in registrants])


@dataclass
class ShortForm:
    name: str                       # the named individual agent (often "Last, First")
    reg_number: str                 # primary registrant's FARA number
    primary_registrant: str = ""
    foreign_principal: str = ""


@dataclass
class PersonMatch:
    status: str = "no_match"
    reg_number: str = ""
    primary_registrant: str = ""
    foreign_principal: str = ""
    confidence: float = 0.0
    candidate_regs: List[str] = field(default_factory=list)


def _ptoks(s):
    return [t for t in re.findall(r"[a-z]+", s.lower()) if len(t) > 1]


# curated, conservative nickname <-> formal pairs (well-known, low over-match risk)
_NICK = {"tony": "anthony", "bob": "robert", "rob": "robert", "bill": "william",
         "will": "william", "dick": "richard", "rick": "richard", "jim": "james",
         "jimmy": "james", "mike": "michael", "ed": "edward", "ted": "edward",
         "tom": "thomas", "dave": "david", "dan": "daniel", "chris": "christopher",
         "joe": "joseph", "steve": "steven", "ken": "kenneth", "ron": "ronald",
         "nick": "nicholas"}


def _canon(t):
    return _NICK.get(t, t)


def _first_ok(x, g):
    return (x == g or x.startswith(g) or g.startswith(x)
            or _canon(x) == _canon(g))


def _person_matches(our_name, cand_name):
    """Surname must match exactly; each given name compatible by prefix or a
    known nickname mapping (Jan~Jane by prefix; Bill~William by map)."""
    a = _ptoks(our_name)
    b = set(_ptoks(cand_name))
    if len(a) < 2 or not b:
        return False
    surname, given = a[-1], a[:-1]
    if surname not in b:
        return False
    return all(any(_first_ok(x, g) for x in b) for g in given)


def match_person(our_name, short_forms):
    hits = [s for s in short_forms if _person_matches(our_name, s.name)]
    if len(hits) == 1:
        s = hits[0]
        return PersonMatch("matched", s.reg_number, s.primary_registrant,
                           s.foreign_principal, 0.9)
    if len(hits) > 1:
        return PersonMatch("ambiguous", confidence=0.5,
                           candidate_regs=[s.reg_number for s in hits])
    return PersonMatch("no_match")


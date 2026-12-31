"""Shared token-parse core for the source resolvers.

This is the ROMAN / _num / parse({core, forms, numerals[, role]}) machinery
duplicated across 5 of 6 resolvers (edgar, gleif, fara, usa fully; court
and fec use the same tokenization with their own core-set shapes), plus the
small reject-rule helpers (legalform_mismatch / sibling_numeral /
role_mismatch / core_token_diff).

CONSTANT SETS STAY WITH THE CALLERS. FORM_TOKENS, GENERIC, ROLE_TOKENS and
the litigation stop lists genuinely differ between sources (verified — e.g.
edgar's GENERIC contains "fund", fara's contains "and"); every function here takes them as parameters.

Source-specific adjudication gates (edgar's form-D check, gleif's
registration-status gate, fara's person/nickname matching, fec's
amount-pinning, court's distinctive-overlap scoring) stay OUT of this module.

Names in other scripts and letters: tokenize() and
norm_key() pass any non-ASCII name through wt.sources._base.fold first, so a
Cyrillic, Greek, Georgian, Armenian, Arabic, Hebrew, Turkish or accented name
has tokens instead of none or fragments, and a run of letters the fold keeps
as written (Chinese, Japanese, Korean, Thai, ...) is a token of its own, so
two copies of one native-script name match. An ASCII name never enters the
fold, so its tokens and key are byte-identical to what they were.
"""
import re

from wt.sources._base import fold as _fold

# Roman-numeral matcher. Identical literal in edgar, gleif, fara, usa
# resolvers and court_resolver. Matches lowercase roman numerals (and the
# empty string — callers guard with bool(tok), as the originals did).
ROMAN = re.compile(r"^m*(c[md]|d?c{0,3})(x[cl]|l?x{0,3})(i[xv]|v?i{0,3})$")


def is_numeral(tok):
    """True for digit strings and (non-empty) lowercase roman numerals.

    Verbatim port of edgar._is_numeral / gleif._is_numeral / fara._num /
    usa._num (all identical). Used by: edgar, gleif, fara, usa.
    """
    return tok.isdigit() or (bool(tok) and bool(ROMAN.match(tok)))


# The brief-name alias several resolvers use locally; same function object.
_num = is_numeral


def tokenize(name, strip_dots=True):
    """Lowercase ``[a-z0-9]+`` token list.

    With strip_dots=True (default) this is the shared tokenizer of edgar,
    gleif, fara, usa, and court: ``re.findall(r"[a-z0-9]+",
    name.replace(".", "").lower())`` — dot-stripping FIRST so segmented legal
    forms ("L.P." -> "lp") survive as one token. fec tokenizes without the
    dot-strip and tolerates None: pass strip_dots=False (None is tolerated in
    both modes, matching fec's ``(name or "")``). A non-ASCII name is folded
    to lower-case Latin first (fold.fold), so "Kılıç" is one token, not k and l.
    """
    s = name or ""
    if not s.isascii():
        s = _fold.fold(s)
        if strip_dots:
            s = s.replace(".", "")
        return _NATIVE_TOKEN.findall(s)
    if strip_dots:
        s = s.replace(".", "")
    return re.findall(r"[a-z0-9]+", s.lower())


# After the fold: ASCII tokens, and runs of the letters it keeps as written (the fold has
# already turned their punctuation into spaces).
_NATIVE_TOKEN = re.compile(r"[a-z0-9]+|[^\x00-\x7f\s]+")


def parse(name, *, form_tokens, generic, role_tokens=None, drop_tokens=(),
          normalize_forms=None):
    """Parse a name into {"core", "forms", "numerals"[, "role"]} token sets.

    Parameterized superset of the parse() duplicated in edgar, gleif, fara,
    and usa resolvers; each caller passes its OWN constant sets:

      edgar : form_tokens/generic/role_tokens as in resolver.py
      gleif : drop_tokens=<a cohort's shared token>; normalize_forms=<its _norm_form>
      fara  : normalize_forms=<its llp/llc/lp/corp canonicalizer>
      usa   : role_tokens=None (no "role" key in the result, as today)

    Semantics (all original):
      forms    = normalize_forms(toks) if given, else toks ∩ form_tokens
      numerals = numeral tokens not in form_tokens
      role     = toks ∩ role_tokens          (only when role_tokens given)
      core     = tokens not in form_tokens, not in generic, not numerals

    (edgar's original excluded numerals "not in forms" rather than "not in
    FORM_TOKENS"; with forms = toks ∩ FORM_TOKENS the two are provably
    identical for every token in toks, so this is not a behavior change.)
    """
    toks = tokenize(name)
    if drop_tokens:
        toks = [t for t in toks if t not in drop_tokens]
    if normalize_forms is not None:
        forms = normalize_forms(toks)
    else:
        forms = {t for t in toks if t in form_tokens}
    numerals = {t for t in toks if is_numeral(t) and t not in form_tokens}
    core = {t for t in toks if t not in form_tokens and t not in generic
            and not is_numeral(t)}
    out = {"core": core, "forms": forms, "numerals": numerals}
    if role_tokens is not None:
        out["role"] = {t for t in toks if t in role_tokens}
    return out


# ---------------------------------------------------------------------------
# Reject-rule helpers. Pure predicates over two parse() dicts (target t,
# candidate p) that callers compose; reject_rules() is the composed form
# matching the five duplicated _reject/_name_reject bodies exactly.
# ---------------------------------------------------------------------------

def forms_mismatch(t, p):
    """Both sides assert a legal form and they differ.

    Used by: edgar, gleif, fara (usa does not check forms)."""
    return bool(t["forms"] and p["forms"] and t["forms"] != p["forms"])


def numerals_mismatch(t, p):
    """Numeral sets differ (the roman-numeral sibling-fund trap).

    Used by: edgar, gleif, fara, usa."""
    return t["numerals"] != p["numerals"]


def core_mismatch(t, p):
    """Core token sets differ. Used by: edgar, gleif, fara, usa."""
    return t["core"] != p["core"]


def extra_role(t, p):
    """Role tokens the candidate carries that the target does not
    (GP / adviser / management vehicle markers). Asymmetric, as in edgar and
    gleif; fara additionally checks the reverse direction (symmetric)."""
    return p.get("role", set()) - t.get("role", set())


def reject_rules(t, p, *, check_forms=True, role="none", detailed=False):
    """Composed reject-reason list for target-vs-candidate parse dicts.

    Reproduces each duplicated reject body exactly:

      edgar (inline in adjudicate, minus its form-D filing check, which is
             edgar policy and stays local):
                 reject_rules(t, p, role="asymmetric", detailed=True)
      gleif (_name_reject):
                 reject_rules(t, p, role="asymmetric", detailed=True)
      fara  (_reject):
                 reject_rules(t, p, role="symmetric")
      usa   (_name_reject):
                 reject_rules(t, p, check_forms=False)

    detailed=True appends the offending sets exactly as edgar/gleif format
    them (``legalform_mismatch:['llc']`` / ``sibling_numeral:['none']`` /
    ``role_mismatch:['gp']``); core_token_diff is always bare. role is one of
    "none" | "asymmetric" (candidate-extra only) | "symmetric" (either
    direction; always the bare reason string, fara semantics — no source
    formats a detailed symmetric role reason).
    """
    rr = []
    if check_forms and forms_mismatch(t, p):
        rr.append(f"legalform_mismatch:{sorted(p['forms'])}" if detailed
                  else "legalform_mismatch")
    if numerals_mismatch(t, p):
        rr.append(f"sibling_numeral:{sorted(p['numerals']) or ['none']}" if detailed
                  else "sibling_numeral")
    if role == "asymmetric":
        extra = extra_role(t, p)
        if extra:
            rr.append(f"role_mismatch:{sorted(extra)}" if detailed
                      else "role_mismatch")
    elif role == "symmetric":
        if extra_role(t, p) or extra_role(p, t):
            rr.append("role_mismatch")
    if core_mismatch(t, p):
        rr.append("core_token_diff")
    return rr


# --------------------------------------------------------------------------- #
# Spelling variants for a zero on an exact-match portal. One state court portal gave nothing for a company name without its suffix and
# the case for the name with "Inc". A variant is a next query, never
# merge evidence; no driver calls this yet.
# --------------------------------------------------------------------------- #
PORTAL_FORMS = ("Inc", "LLC", "Corp")     # the forms state portals show
VARIANT_LIMIT = 8


def spelling_variants(name, *, form_tokens, forms=PORTAL_FORMS, limit=VARIANT_LIMIT):
    """The spellings an exact-match portal might hold for `name`, most likely first: a common
    legal form added when the name has none and dropped when it has one; "&" and "and" swapped;
    punctuation dropped and whitespace collapsed. Deterministic, the original excluded, duplicates
    removed, at most `limit`. `form_tokens` is the caller's list, as for parse()."""
    words = (name or "").split()
    bare = list(words)
    while bare and tokenize(bare[-1]) and all(t in form_tokens for t in tokenize(bare[-1])):
        bare.pop()
    text = " ".join(words)
    if len(bare) < len(words):
        out = [" ".join(bare).rstrip(",;")] if bare else []
    else:
        out = ["%s %s" % (text, f) for f in forms] if text else []
    if re.search(r"\s*&\s*", text):
        out.append(re.sub(r"\s*&\s*", " and ", text))
    elif re.search(r"\band\b", text, re.I):
        out.append(re.sub(r"\band\b", "&", text, flags=re.I))
    out.append(" ".join(re.sub(r"[^\w\s&]", "", text).split()))
    out.append(text)
    kept = []
    for v in out:
        if v and v != name and v not in kept:
            kept.append(v)
    return kept[:limit]


# --------------------------------------------------------------------------- #
# Screen keys for the list-screening drivers (sanctions, faa; 2026-09-30).
# A screen matches a query against a list of thousands of names, so the key is
# blunter than the resolvers' parse(): lower-case alnum, legal forms and stop
# tokens dropped, tokens SORTED so a list's "DOE, Jonathan" and a query's
# "Jonathan Doe" share one key. Never merge evidence; a hit is a lead.
# --------------------------------------------------------------------------- #
SCREEN_STOP = frozenset({
    "inc", "corp", "corporation", "co", "company", "llc", "lp", "llp", "plc", "ltd",
    "limited", "the", "of", "and", "group", "sa", "ag", "gmbh", "ooo", "oao", "pao",
    "zao", "jsc", "pjsc", "fzco", "fze", "fzc", "dmcc"})
_SCREEN_NONALNUM = re.compile(r"[^a-z0-9 ]+")


def norm_key(name):
    """The exact-match screen key: sorted core tokens joined by one space.

    A non-ASCII name loses its native-script legal forms (ТОВ, ПАО, A.Ş.) and is
    folded first, so ТОВ «АЛЬФА» and ALFA LLC share the key "alfa"."""
    return " ".join(sorted(_screen_words(name)))


def _screen_words(name):
    """The words norm_key keeps, in the order the name has them."""
    s = name or ""
    if not s.isascii():
        return _words_of(_fold.fold(_fold.strip_native_forms(s)))
    s = _SCREEN_NONALNUM.sub(" ", s.lower().replace("&", " and "))
    return [t for t in s.split() if t not in SCREEN_STOP]


def _words_of(folded):
    return [t for t in _NATIVE_TOKEN.findall(folded.replace("&", " and ")) if t not in SCREEN_STOP]


def _key_of(folded):
    return " ".join(sorted(_words_of(folded)))


def norm_keys(name):
    """Every screen key of `name`: norm_key, and for a non-ASCII name the key of each
    alternate reading (fold.variants: the whole-name Ukrainian reading, ё as yo, е as ye,
    ж as j, the Kazakh Latin, the German ae/oe/ue). An ASCII name has exactly its norm_key.
    A screen that indexes and queries all of them cannot be steered by a stray letter into
    one reading, and still meets the official spelling."""
    s = name or ""
    if s.isascii():
        return frozenset({norm_key(s)})
    return frozenset({norm_key(s)} | {_key_of(v) for v in _fold.variants(_fold.strip_native_forms(s))})


def joined_keys(words):
    """The letters of a name with its word breaks taken out, once for each word it could start at,
    because one record writes the surname first and another writes it last. `words` is the name's
    tokens in order. Two names that share a key have the same letters; whether they are one entity
    is still to be shown."""
    words = list(words)
    return frozenset("".join(words[i:] + words[:i]) for i in range(len(words)))


def screen_joined_keys(name):
    """joined_keys over every reading of `name`, on the words its screen key keeps. A screen that
    compares whole words answers `none` for Ali Reza against a listed Alireza; this one meets it."""
    s = name or ""
    keys = joined_keys(_screen_words(s))
    if not s.isascii():
        keys = keys.union(*(joined_keys(_words_of(v)) for v in _fold.variants(_fold.strip_native_forms(s))))
    return keys


def core_token_sets(name):
    """The core-token set of every reading of `name` (one per screen key, sorted by key).
    An ASCII name gives exactly ``[core_tokens(name)]``."""
    return [frozenset(k.split()) for k in sorted(norm_keys(name))]


def core_tokens(name):
    """The screen key as a frozenset, for subset (``tokens``) matches."""
    return frozenset(norm_key(name).split())

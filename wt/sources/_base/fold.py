"""One fold for names in the scripts the work meets.

Why this exists. The shared tokenizer (names.tokenize) and the screen key (names.norm_key)
kept only [a-z0-9] after lowercasing. A Cyrillic name produced no tokens at all, "Kılıç"
produced k and l, a Chinese name produced nothing, and "Gaz\\u200bprom" produced two words.
Every matcher built on them could return a zero it had no way to avoid: ALFA LLC in a Latin
procurement record and ТОВ «АЛЬФА» in a Cyrillic register were two companies with nothing in
common. The fold maps a name into lower-case Latin letters, as far as its script allows,
before those matchers tokenize it.

It reads a script at one of three levels.

Read (READ_SCRIPTS): the name becomes Latin letters.
  latin     diacritics stripped (é, ü, ş, ğ, ç, ö, â, î, û), plus the letters that have no
            Unicode decomposition: Turkish ı and İ, Polish ł, Nordic ø and æ, đ, ð, þ, ħ, œ,
            ß, the Azerbaijani schwa ə. The Turkish set reproduces the key tables of
            two earlier gazette jobs. Kazakh,
            Uzbek and Azerbaijani in their Latin alphabets read the same way.
  cyrillic  Russian by default (a BGN/PCGN-style ASCII key: ё is e, й is y, х is kh, ъ and ь
            drop), which also carries the Kazakh, Kyrgyz, Tatar, Bashkir, Uzbek, Tajik,
            Serbian and Macedonian letters. The table is chosen per word, from the word's own
            letters, so a stray letter elsewhere cannot re-read the rest of a name. A
            Kazakh-only letter (ә ғ қ ң ұ һ) keeps the base table even when і appears, since і
            is Kazakh as well as Ukrainian. Otherwise ө or ү marks Mongolian (or Kyrgyz), read
            with ж as j (Жүгдэр, Jugder). Otherwise a Ukrainian-only letter (і ї є ґ) switches
            the word to the Ukrainian national system of 2010 (г is h, и is y, word-initial є ї
            й ю я as ye yi y yu ya, otherwise ie i i iu ia, зг as zgh), the spelling of
            Ukrainian passports and place names. The whole-name reading is a variant.
  greek     ELOT 743 with the common digraphs (ου, αι, ει, οι, αυ, ευ, γγ, γκ, μπ, ντ).
  georgian  the national system of 2002, with the ejective apostrophes dropped; Asomtavruli,
            Nuskhuri and Mtavruli read through the Mkhedruli letters.
  armenian  BGN/PCGN, word-initial ե as ye and ո as vo, ու as u, և as ev.

Read without vowels (LOSSY_SCRIPTS): arabic (with the Persian and Urdu letters) and hebrew.
  An abjad writes the consonants and leaves most vowels out, so محمد reads as mhmd and no
  table can say whether the name is Mohammed or Muhammad. The fold gives the consonants (و and
  ي as w and y at the start of a word, u and i inside it; the Arabic article split off as
  "al"), and skeleton() gives a key that a romanization shares: vowels, y and w dropped,
  kh/ch to h, gh to g, th to t, dh to d, ph to f, q to k, v to w, doubled letters once.
  محمد and Mohammed both give mhmd. A skeleton is a candidate
  key with many collisions; it widens what reaches a person and decides nothing.

Kept as written (anything else: Chinese, Japanese, Korean, Thai, the Indic scripts,
  traditional Mongolian, Ethiopic, ...). The letters stay as they are and become their own
  tokens, so two copies of one registered name match each other: 灯原技术有限公司 meets 灯原技术
  once the legal form drops. Nothing crosses to Latin: reading Chinese characters, Japanese
  kanji or Korean names needs a reading dictionary (a new dependency, which is
  surface-and-ask), and a Chinese or Japanese company's English name is usually a translation
  rather than a romanization, so the route across is an identifier (the Unified Social Credit
  Code, the Japanese corporate number, the Korean business registration number: USCC, JCN and
  KR_BRN in wt.graph.anchor_taxonomy, each checked by its check digit). Settled 2026-10-04 on
  the maintainer's delegation: no reading dictionary. unread() names these scripts. Traditional and
  simplified Chinese characters are not folded together.

The symbols around the letters:
  - every format, control, private-use and unassigned character (direction marks, zero-width
    characters, the byte-order mark, the soft hyphen) is removed, and so are the Hangul fillers,
    the combining grapheme joiner and the variation selectors, so none can split a word or stand
    as a token of its own (a listed name plus one direction mark still meets an exact-match
    screen);
  - a symbol (™, ®, №, °) becomes a space before NFKC, so "Acme™" stays "acme" and does not
    become "acmetm"; punctuation outside ASCII becomes a space;
  - curly quotes and guillemets become '"', curly apostrophes become "'", dashes become "-",
    any space becomes " ", a digit in another script becomes its ASCII digit;
  - a modifier letter used as a transliteration mark (ʹ ʺ ʻ ʼ) is removed, and an apostrophe
    between two Cyrillic letters (the Ukrainian letter sign) is removed;
  - a combining mark on a letter the fold reads (a Russian stress mark, Arabic harakat,
    Hebrew niqqud, an accent), or with no letter before it, is dropped; on a letter it keeps
    as written (a Thai vowel sign, the Japanese voicing mark) it stays, because there it is
    part of the letter; outside ASCII the fold leaves only letters, marks and numbers;
  - a word mixing Latin with Cyrillic, Greek or Armenian lookalikes is moved to the script
    most of its letters are in: ВОЕING (three Cyrillic lookalikes, three Latin letters) reads
    as boeing, Gօogle (an Armenian օ) as google, and Харкiв (a Latin i typed for і, which
    Ukrainian data does often) as kharkiv. mixed_tokens() names every word whose letters come
    from more than one script, because a mixed word is an OCR or keyboard slip or a spoof and a
    person should see it; only Chinese characters beside kana or Hangul are not counted.

What it does not do. It never decides identity: a shared fold is a candidate, never merge
evidence (PROJECT_INSTRUCTIONS, ER evidence standard), and a match that exists only across
scripts is labelled as such where the matcher reports a basis (near_miss). One key per name
cannot hold every romanization, so variants() returns the alternates (ё as yo, е as ye after
a vowel, ISO 9, ж as j, the Kazakh 2021 Latin, the older Ukrainian forms and the Russian
reading of a Ukrainian name, the German ae/oe/ue, đ as dj, Turkish ş as sh). Bulgarian ъ (a vowel there),
German-style Cyrillic romanization (sch, tsch, w) and Uzbek Cyrillic's own Latin values (х as
x) are known misses.

ASCII input: fold() returns text.lower() and strip_native_forms() returns its input unchanged,
so a caller that folds only non-ASCII text keeps every ASCII result byte for byte
(a private test holds the tokenizer and screen key to that).

Stdlib only; no IO.
"""
from __future__ import annotations

import re
import unicodedata

READ_SCRIPTS = frozenset({"latin", "cyrillic", "greek", "georgian", "armenian"})
LOSSY_SCRIPTS = frozenset({"arabic", "hebrew"})
LOOKALIKE_SCRIPTS = frozenset({"latin", "cyrillic", "greek"})

# --------------------------------------------------------------------------- #
# Symbols.
# --------------------------------------------------------------------------- #
_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad\u180e\u0640"), None)
# Letters and marks that draw as nothing: the Hangul fillers, the combining grapheme joiner,
# the variation selectors. Every Cf, Cc, Co and Cn character goes too (_remove_invisible).
_FILLERS = frozenset("\u3164\uffa0\u115f\u1160\u034f" + "".join(map(chr, range(0xFE00, 0xFE10)))
                     + "".join(map(chr, range(0xE0100, 0xE01F0))))
_KANA_HANGUL = frozenset({"hiragana", "katakana", "hangul", "bopomofo"})


def _remove_invisible(s):
    """A separator (a line or paragraph separator, NEL, any space) becomes a space, so it
    keeps two words apart; every other format, control, private-use or unassigned character
    and every filler is removed, so it can neither split a word nor stand as a token."""
    out = []
    for c in s.translate(_INVISIBLE):
        if c.isascii():
            out.append(c)
        elif c.isspace():
            out.append(" ")
        elif c not in _FILLERS and unicodedata.category(c) not in ("Cf", "Cc", "Co", "Cn"):
            out.append(c)
    return "".join(out)
_MARK_LETTERS = dict.fromkeys(map(ord, "ʹʺʻʼ"), None)  # ʹ ʺ ʻ ʼ
_PUNCT = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'", "´": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "«": '"', "»": '"',
    "‹": '"', "›": '"', "″": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "―": "-",
    "−": "-",
})
_APOS = "'’ʼ‘`´ʹ"
_CYR_APOS = re.compile("(?<=[Ѐ-ӿ])[%s]+(?=[Ѐ-ӿ])" % _APOS)
_ORDINALS = "ªº"   # ª º, which NFKC would turn into the letters a and o


def _symbols_to_space(s):
    return "".join(" " if (unicodedata.category(c) in ("So", "Sk", "Sm", "Sc")
                           and c not in "+-=<>|^`~$") or c in _ORDINALS else c
                   for c in s)


def _other_to_ascii(s):
    """Spaces to " ", digits in other scripts to ASCII digits, punctuation outside ASCII
    to a space."""
    out = []
    for c in s:
        if c.isascii():
            out.append(c)
            continue
        cat = unicodedata.category(c)
        if cat == "Zs" or cat[0] == "P":
            out.append(" ")
        elif cat == "Nd":
            out.append(str(unicodedata.digit(c)))
        else:
            out.append(c)
    return "".join(out)


# --------------------------------------------------------------------------- #
# Latin letters with no Unicode decomposition (NFKD cannot strip them to ASCII).
# --------------------------------------------------------------------------- #
_LATIN = str.maketrans({
    "ı": "i", "İ": "I", "ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D",
    "ð": "d", "Ð": "D", "ħ": "h", "Ħ": "H", "þ": "th", "Þ": "Th", "æ": "ae", "Æ": "Ae",
    "œ": "oe", "Œ": "Oe", "ß": "ss", "ẞ": "SS", "ŀ": "l", "Ŀ": "L", "ĸ": "k", "ŉ": "n",
    "ſ": "s", "ə": "a", "Ə": "A", "ŋ": "ng", "Ŋ": "Ng",
})
# The Latin alternates variants() adds: German register spellings and đ as dj.
_LATIN_ALT = str.maketrans({
    "ä": "ae", "Ä": "Ae", "ö": "oe", "Ö": "Oe", "ü": "ue", "Ü": "Ue", "đ": "dj", "Đ": "Dj",
})
_HAS_LATIN_ALT = re.compile("[äÄöÖüÜđĐ]")
# Turkish and Azerbaijani ş, written sh when the name is respelled in English: a gazette's
# s-cedilla name trades under an sh spelling. The default key keeps the gazette's s.
_TR_ALT = str.maketrans({"ş": "sh", "Ş": "Sh"})
_HAS_TR_ALT = re.compile("[şŞ]")

# --------------------------------------------------------------------------- #
# Cyrillic. Tables are lower-case; the fold lower-cases before it transliterates.
# --------------------------------------------------------------------------- #
_CYR_BASE = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu",
    "я": "ya",
    # Ukrainian and Belarusian letters, for a string read with the Russian table
    "і": "i", "ї": "yi", "є": "ye", "ґ": "g", "ў": "u",
    # Serbian and Macedonian
    "ђ": "dj", "ј": "j", "љ": "lj", "њ": "nj", "ћ": "c", "џ": "dz", "ѓ": "gj", "ќ": "kj",
    "ѕ": "dz",
    # Kazakh, Kyrgyz, Mongolian, Tatar, Bashkir
    "ә": "a", "ғ": "g", "қ": "k", "ң": "ng", "ө": "o", "ұ": "u", "ү": "u", "һ": "h",
    "җ": "zh", "ҙ": "z", "ҡ": "k", "ҫ": "s", "ӏ": "",
    # Uzbek, Tajik, Azerbaijani
    "ҳ": "h", "ҷ": "j", "ӣ": "i", "ӯ": "u", "ҹ": "j", "ҝ": "g",
}
_RU_ALT = {"ё": "yo", "й": "i", "х": "h", "ю": "iu", "я": "ia", "ы": "i"}
_RU_ISO = {"ж": "z", "ч": "c", "ш": "s", "щ": "s", "х": "h", "ц": "c", "й": "j",
           "ю": "ju", "я": "ja", "ё": "e"}   # ISO 9 with the diacritics stripped
_RU_BGN = dict(_CYR_BASE, **{"ё": "yo"})   # plus е as ye at a word start or after a vowel
_BGN_AFTER = frozenset("аеёиоуыэюяъьіїєәөұү")
# Mongolian (and Kyrgyz): ж is j; ө and ү as o and u.
_MN = dict(_CYR_BASE, **{"ж": "j", "й": "i", "ё": "yo"})
# Kazakh 2021 Latin alphabet, diacritics stripped: қ Q, ж J, ш Ş, ч Ç, ң Ñ, х and һ H.
_KK_LAT = dict(_CYR_BASE, **{"қ": "q", "ж": "j", "ш": "s", "ч": "c", "ң": "n", "х": "h",
                             "й": "i"})
# Ukrainian national system (Cabinet of Ministers Resolution 55, 2010).
_UK = dict(_CYR_BASE, **{"г": "h", "и": "y", "і": "i", "ї": "i", "є": "ie", "й": "i",
                         "ю": "iu", "я": "ia", "ь": ""})
_UK_INITIAL = {"є": "ye", "ї": "yi", "й": "y", "ю": "yu", "я": "ya"}
# Older Ukrainian renderings: the word-initial forms everywhere, г as g (Oleg, Andriy).
_UK_ALT = dict(_UK, **_UK_INITIAL, **{"г": "g"})
_KK_ONLY = re.compile("[әғқңұһӘҒҚҢҰҺ]")
_MN_MARK = re.compile("[өүӨҮ]")
_UK_ONLY = re.compile("[іїєґІЇЄҐ]")

_CYR_TABLES = {
    "ru": (_CYR_BASE, None),
    "ru_alt": (dict(_CYR_BASE, **_RU_ALT), None),
    "ru_iso": (dict(_CYR_BASE, **_RU_ISO), None),
    "ru_bgn": (_RU_BGN, None),
    "mn": (_MN, None),
    "kk_lat": (_KK_LAT, None),
    "uk": (_UK, _UK_INITIAL),
    "uk_alt": (_UK_ALT, None),
}


def _cyr_scheme(s):
    """The default Cyrillic table for a lower-cased string."""
    if _KK_ONLY.search(s):
        return "ru"
    if _MN_MARK.search(s):
        return "mn"
    if _UK_ONLY.search(s):
        return "uk"
    return "ru"


# --------------------------------------------------------------------------- #
# Greek (ELOT 743, simplified to ASCII).
# --------------------------------------------------------------------------- #
_GREEK = {
    "α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th",
    "ι": "i", "κ": "k", "λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p",
    "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "y", "φ": "f", "χ": "ch", "ψ": "ps",
    "ω": "o",
}
_GREEK_DIGRAPHS = (("ου", "ou"), ("αι", "ai"), ("ει", "ei"), ("οι", "oi"), ("αυ", "av"),
                   ("ευ", "ev"), ("γγ", "ng"), ("γκ", "gk"), ("μπ", "mp"), ("ντ", "nt"))

# --------------------------------------------------------------------------- #
# Georgian (national system, 2002; the ejective apostrophes dropped) and Armenian (BGN/PCGN).
# --------------------------------------------------------------------------- #
_GEORGIAN = str.maketrans({
    "ა": "a", "ბ": "b", "გ": "g", "დ": "d", "ე": "e", "ვ": "v", "ზ": "z", "თ": "t",
    "ი": "i", "კ": "k", "ლ": "l", "მ": "m", "ნ": "n", "ო": "o", "პ": "p", "ჟ": "zh",
    "რ": "r", "ს": "s", "ტ": "t", "უ": "u", "ფ": "p", "ქ": "k", "ღ": "gh", "ყ": "q",
    "შ": "sh", "ჩ": "ch", "ც": "ts", "ძ": "dz", "წ": "ts", "ჭ": "ch", "ხ": "kh", "ჯ": "j",
    "ჰ": "h",
    # archaic letters still printed in names and old records
    "ჱ": "e", "ჲ": "y", "ჳ": "w", "ჴ": "kh", "ჵ": "o", "ჶ": "f",
})


def _nuskhuri_to_mkhedruli():
    """Nuskhuri (the lower case of Asomtavruli) onto Mkhedruli, matched by Unicode name."""
    table = {}
    for cp in range(0x2D00, 0x2D2E):
        try:
            name = unicodedata.name(chr(cp))
            table[cp] = unicodedata.lookup(name.replace("SMALL LETTER", "LETTER"))
        except (ValueError, KeyError):
            continue
    return table


_NUSKHURI = _nuskhuri_to_mkhedruli()
_ARMENIAN = {
    "ա": "a", "բ": "b", "գ": "g", "դ": "d", "ե": "e", "զ": "z", "է": "e", "ը": "y",
    "թ": "t", "ժ": "zh", "ի": "i", "լ": "l", "խ": "kh", "ծ": "ts", "կ": "k", "հ": "h",
    "ձ": "dz", "ղ": "gh", "ճ": "ch", "մ": "m", "յ": "y", "ն": "n", "շ": "sh", "ո": "o",
    "չ": "ch", "պ": "p", "ջ": "j", "ռ": "r", "ս": "s", "վ": "v", "տ": "t", "ր": "r",
    "ց": "ts", "ւ": "v", "փ": "p", "ք": "k", "օ": "o", "ֆ": "f", "և": "ev",
}
_ARMENIAN_INITIAL = {"ե": "ye", "ո": "vo"}

# --------------------------------------------------------------------------- #
# Arabic (with the Persian and Urdu letters) and Hebrew: consonants, as written.
# --------------------------------------------------------------------------- #
_ARABIC = {
    "ا": "a", "أ": "a", "إ": "i", "آ": "a", "ٱ": "a", "ء": "", "ؤ": "u", "ئ": "i",
    "ب": "b", "ت": "t", "ث": "th", "ج": "j", "ح": "h", "خ": "kh", "د": "d", "ذ": "dh",
    "ر": "r", "ز": "z", "س": "s", "ش": "sh", "ص": "s", "ض": "d", "ط": "t", "ظ": "z",
    "ع": "", "غ": "gh", "ف": "f", "ق": "q", "ك": "k", "ل": "l", "م": "m", "ن": "n",
    "ه": "h", "ة": "a", "ى": "a",
    "پ": "p", "چ": "ch", "ژ": "zh", "گ": "g", "ک": "k",          # Persian
    "ٹ": "t", "ڈ": "d", "ڑ": "r", "ں": "n", "ھ": "h", "ے": "e", "ۃ": "a",   # Urdu
    "ڤ": "v", "ڥ": "v", "ۋ": "v", "ڢ": "f", "ڧ": "q", "ڨ": "g", "ڭ": "ng",   # foreign v, Maghrebi
    "ډ": "d", "ټ": "t", "ځ": "dz", "څ": "ts", "ړ": "r", "ږ": "zh", "ښ": "sh",  # Pashto
    "ګ": "g", "ڼ": "n", "ۍ": "y",
    "ێ": "e", "ۆ": "o", "ڵ": "l", "ڕ": "r",                                  # Kurdish
}
_ARABIC_WY = {"و": ("w", "u"), "ي": ("y", "i"), "ی": ("y", "i"), "ې": ("y", "e")}
_HEBREW = {
    "א": "", "ב": ("b", "v"), "ג": "g", "ד": "d", "ה": "h", "ו": ("v", "o"), "ז": "z",
    "ח": "kh", "ט": "t", "י": ("y", "i"), "כ": ("k", "kh"), "ך": "kh", "ל": "l", "מ": "m",
    "ם": "m", "נ": "n", "ן": "n", "ס": "s", "ע": "", "פ": ("p", "f"), "ף": "f", "צ": "ts",
    "ץ": "ts", "ק": "k", "ר": "r", "ש": "sh", "ת": "t",
}

# --------------------------------------------------------------------------- #
# Lookalikes: letters drawn like a letter of another script, by case, since a capital
# and its small letter imitate different Latin letters (Greek Ν is N, ν is v). Used only
# inside a word that mixes scripts, before the fold lower-cases it.
# --------------------------------------------------------------------------- #
_TO_LATIN = {
    # Cyrillic
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P",
    "С": "C", "Т": "T", "Х": "X", "У": "Y", "І": "I", "Ј": "J", "Ѕ": "S", "Ү": "Y",
    "Һ": "H", "Ԛ": "Q", "Ԝ": "W", "\u0500": "D", "\u04c0": "I",
    "а": "a", "в": "b", "е": "e", "к": "k", "м": "m", "н": "h", "о": "o", "р": "p",
    "с": "c", "т": "t", "у": "y", "х": "x", "ѕ": "s", "і": "i", "ј": "j", "ԁ": "d",
    "ԛ": "q", "ԝ": "w", "һ": "h", "ү": "y", "ӏ": "l",
    # Greek
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M",
    "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X", "\u03f9": "C", "\u037f": "J",
    "α": "a", "β": "b", "ε": "e", "η": "n", "ι": "i", "κ": "k", "ν": "v", "ο": "o",
    "ρ": "p", "τ": "t", "υ": "u", "χ": "x", "\u03f2": "c", "\u03f3": "j",
    # Armenian
    "Օ": "O", "Ս": "U",
    "օ": "o", "ս": "u", "հ": "h", "ո": "n", "ց": "g", "զ": "q", "ք": "p",
}
_TO_CYRILLIC = {
    "A": "А", "B": "В", "C": "С", "E": "Е", "H": "Н", "I": "І", "J": "Ј", "K": "К",
    "M": "М", "O": "О", "P": "Р", "S": "Ѕ", "T": "Т", "X": "Х", "Y": "У",
    "a": "а", "c": "с", "e": "е", "h": "һ", "i": "і", "j": "ј", "k": "к", "o": "о",
    "p": "р", "s": "ѕ", "x": "х", "y": "у",
}
_UNMIX_SCRIPTS = LOOKALIKE_SCRIPTS | {"armenian"}
# Latin letters some other script imitates; the rest (G, R, f, ...) only Latin has.
_LATIN_AMBIGUOUS = frozenset(_TO_CYRILLIC) | frozenset(_TO_LATIN.values())
# Lookalikes NFKC would turn into a letter drawn differently (the lunate sigma Ϲ, drawn
# like C, into Σ). NFKC leaves them as they are; they take their NFKC form only once the
# lookalike pass has read them with the rest of their word.
_NFKC_REDRAWN = sorted(c for c in {*_TO_LATIN, *_TO_CYRILLIC} if unicodedata.normalize("NFKC", c) != c)
_NFKC_KEEP = re.compile("([%s])" % "".join(_NFKC_REDRAWN))
_NFKC_FORM = {ord(c): unicodedata.normalize("NFKC", c) for c in _NFKC_REDRAWN}


def _nfkc_keeping_lookalikes(s):
    return "".join(p if i % 2 else unicodedata.normalize("NFKC", p)
                   for i, p in enumerate(_NFKC_KEEP.split(s)))

# --------------------------------------------------------------------------- #
# Legal forms written in their own script or letters. Dropped by the callers that drop
# forms anyway (the screen key) or that only flag (near_miss); never mapped to a Latin
# equivalent, because a ТОВ is not by law an LLC and a form is not identity.
# --------------------------------------------------------------------------- #
_CYR_FORM_ABBR = frozenset({
    "ооо", "оао", "зао", "пао", "ао", "нао", "тов", "тзов", "пат", "прат", "ат", "зат",
    "ват", "дп", "пп", "кп", "фоп", "спд", "ип", "пбоюл", "чп", "гуп", "фгуп", "муп",
    "ано", "нко", "тоо", "одо", "таа", "аат", "уп", "чуп", "жшс",
})
_CYR_FORM_LONG = (
    "общество с ограниченной ответственностью",
    "открытое акционерное общество",
    "закрытое акционерное общество",
    "публичное акционерное общество",
    "непубличное акционерное общество",
    "акционерное общество",
    "индивидуальный предприниматель",
    "автономная некоммерческая организация",
    "некоммерческая организация",
    "федеральное государственное унитарное предприятие",
    "государственное унитарное предприятие",
    "муниципальное унитарное предприятие",
    "товарищество с ограниченной ответственностью",
    "товариство з обмеженою відповідальністю",
    "приватне акціонерне товариство",
    "публічне акціонерне товариство",
    "відкрите акціонерне товариство",
    "закрите акціонерне товариство",
    "акціонерне товариство",
    "фізична особа підприємець",
    "приватне підприємство",
    "державне підприємство",
    "комунальне підприємство",
    "жауапкершілігі шектеулі серіктестік",
)
_WORD_FORMS = (
    # Turkish, written with a Turkish letter (an ASCII "A.S." is left to the callers)
    "anonim şirketi", "limited şirketi", "ltd. şti.", "ltd şti", "şti.", "a.ş.",
    # Arabic
    "شركة", "ذ.م.م", "ش.م.م", "ش.م.ع", "ش.م.ب", "ش.م.ك", "ش.م.ل",
    # Hebrew
    'בע"מ', "בע״מ",
)
# Chinese, Japanese and Korean forms sit inside a run of letters with no space around them.
_RUN_FORMS = ("股份有限公司", "有限责任公司", "有限責任公司", "有限公司", "股份公司",
              "株式会社", "有限会社", "合同会社", "주식회사", "유한회사", "(주)", "(유)")


def _phrase(words):
    return r"(?<!\w)" + r"[\s\-]+".join(re.escape(w) for w in words.split()) + r"(?!\w)"


_LONG_RE = re.compile("|".join(_phrase(p) for p in sorted(_CYR_FORM_LONG, key=len, reverse=True)))
_WORD_RE = re.compile("|".join(r"(?<!\w)" + re.escape(f) + r"(?!\w)"
                               for f in sorted(_WORD_FORMS, key=len, reverse=True)))
_RUN_RE = re.compile("|".join(re.escape(f) for f in sorted(_RUN_FORMS, key=len, reverse=True)))
_CYR_WORD = re.compile("[Ѐ-ӿ]+")


def _lower_same_length(s):
    """lower() one character at a time, keeping any whose lower form is longer (İ), so
    a match span in the result is a span in `s`."""
    return "".join(lc if len(lc) == 1 else c for c, lc in ((c, c.lower()) for c in s))


def strip_native_forms(text):
    """Remove legal forms written in their own script or letters: Cyrillic (ТОВ, ПАО, the
    long forms), Turkish with a Turkish letter (A.Ş., Ltd. Şti.), Arabic (شركة, ذ.م.م),
    Hebrew (בע"מ), Chinese, Japanese and Korean (有限公司, 株式会社, 주식회사).

    ASCII text comes back unchanged: "AO" and "AT" are Cyrillic forms and also real Latin
    name tokens (A. O. Example, AT&T), and an ASCII "A.S." or "Ltd Sti" is left to the caller's
    own form vocabulary. Removed text becomes a space; the rest of the name keeps its case
    and characters."""
    s = text or ""
    if s.isascii():
        return s
    s = _nfkc_keeping_lookalikes(s).translate(_PUNCT)
    low = _lower_same_length(s)
    cut = [m.span() for rx in (_LONG_RE, _WORD_RE, _RUN_RE) for m in rx.finditer(low)]
    cut += [m.span() for m in _CYR_WORD.finditer(low) if m.group(0) in _CYR_FORM_ABBR]
    if not cut:
        return s
    out, last = [], 0
    for a, b in sorted(cut):
        if a < last:
            continue
        out += [s[last:a], " "]
        last = b
    out.append(s[last:])
    return "".join(out)


# --------------------------------------------------------------------------- #
# Scripts.
# --------------------------------------------------------------------------- #
def _script(ch):
    if not ch.isalpha() or unicodedata.category(ch) == "Lm":
        return ""
    try:
        words = unicodedata.name(ch).split()
    except ValueError:
        return "other"
    for w in ("LATIN", "CYRILLIC", "GREEK"):
        if w in words:
            return w.lower()
    return words[0].lower()


def scripts(text):
    """The scripts of the letters in `text` ("latin", "cyrillic", "arabic", "cjk", ...)."""
    s = unicodedata.normalize("NFKC", text or "")
    return frozenset(x for x in map(_script, s) if x)


def unread(text):
    """The scripts of the letters the fold leaves untranslated, sorted: every letter of a
    script it keeps as written, and any letter of a read script its tables do not map (an
    archaic Georgian letter, the Cyrillic yat). Judged on fold()'s output, never on a
    script's name. Empty when every letter is read, with or without its vowels."""
    return tuple(sorted({x for x in (_script(c) for c in fold(text) if not c.isascii()) if x}))


def lossy(text):
    """The scripts in `text` read without their vowels (arabic, hebrew), sorted."""
    return tuple(sorted(scripts(text) & LOSSY_SCRIPTS))


_WORD = re.compile(r"[^\W\d_]+")


def mixed_tokens(text):
    """Words whose letters come from more than one script: an OCR or keyboard slip, or a
    spoof. Only Chinese characters beside kana or Hangul (one Japanese or Korean word) are
    not counted; Latin, Cyrillic or any other script beside them is."""
    s = unicodedata.normalize("NFKC", _remove_invisible(text or ""))
    out = []
    for w in _WORD.findall(s):
        sc = scripts(w)
        if len(sc) > 1 and not (sc - {"cjk"}) <= _KANA_HANGUL:
            out.append(w)
    return out


# --------------------------------------------------------------------------- #
# The fold.
# --------------------------------------------------------------------------- #
def _drop_marks_on_read_letters(s):
    """Drop a combining mark that sits on a letter the fold reads (a stress mark, harakat,
    niqqud, an uncomposed accent), so it neither splits the word nor survives as a token;
    keep one that sits on a letter kept as written."""
    out, keep_marks = [], False            # a mark with no letter before it is dropped
    for c in s:
        if unicodedata.category(c)[0] == "M":   # Thai and Indic signs can carry class 0
            if keep_marks:
                out.append(c)
            continue
        out.append(c)
        sc = _script(c)
        keep_marks = bool(sc) and sc not in READ_SCRIPTS and sc not in LOSSY_SCRIPTS
    return "".join(out)


def _strip_latin_marks(s):
    """Decompose each letter that decomposes to an ASCII base and keep the base; leave
    every other character whole (a kana with its voicing mark stays one letter)."""
    out = []
    for c in s:
        if c.isascii():
            out.append(c)
            continue
        d = unicodedata.normalize("NFKD", c)
        if d[0].isascii():
            out.append("".join(x for x in d if not unicodedata.combining(x)))
        else:
            out.append(c)
    return "".join(out)


def _unmix(word, mode="distinct"):
    """Move a word that mixes Latin with Cyrillic, Greek or Armenian lookalikes to one
    script. The letters only one script has decide (G and N are Latin only, З and Л Cyrillic
    only, θ Greek only); where every letter has a lookalike, the script with the most
    letters decides, and a tie goes to Latin. Runs before lower-casing, on the shapes.
    mode="latin" maps every lookalike to Latin; mode="majority" lets the script with the
    most letters decide. variants() carries both readings, so a screen that queries every
    reading cannot be steered by one letter."""
    counts, distinct = {}, {}
    for c in word:
        x = _script(c)
        if x not in _UNMIX_SCRIPTS:
            continue
        counts[x] = counts.get(x, 0) + 1
        if not (c in _LATIN_AMBIGUOUS if x == "latin" else c in _TO_LATIN):
            distinct[x] = distinct.get(x, 0) + 1
    if len(counts) < 2:
        return word
    pool = counts if mode == "majority" else (distinct or counts)
    top = "latin" if mode == "latin" else max(pool, key=lambda k: (pool[k], k == "latin"))
    if top == "latin":
        return "".join(_TO_LATIN.get(c, c) for c in word)
    if top == "cyrillic":
        return "".join(_TO_CYRILLIC.get(c, c) for c in word)
    return word


def _greek(word):
    w = "".join(c for c in unicodedata.normalize("NFD", word) if not unicodedata.combining(c))
    for a, b in _GREEK_DIGRAPHS:
        w = w.replace(a, b)
    return "".join(_GREEK.get(c, c) for c in w)


def _cyrillic(word, table, initial):
    out = []
    for i, c in enumerate(word):
        if initial and i == 0 and c in initial:
            out.append(initial[c])
        elif table is _UK and c == "г" and i > 0 and word[i - 1] == "з":
            out.append("gh")
        elif table is _RU_BGN and c == "е" and (i == 0 or word[i - 1] in _BGN_AFTER):
            out.append("ye")
        else:
            out.append(table.get(c, c))
    return "".join(out)


def _armenian(word):
    w = word.replace("ու", "u")
    return "".join(_ARMENIAN_INITIAL[c] if i == 0 and c in _ARMENIAN_INITIAL
                   else _ARMENIAN.get(c, c) for i, c in enumerate(w))


def _arabic(word):
    prefix = ""
    if word.startswith("ال") and len(word) > 3:   # the article, split off once
        prefix, word = "al ", word[2:]
    return prefix + "".join(_ARABIC_WY[c][0 if i == 0 else 1] if c in _ARABIC_WY
                            else _ARABIC.get(c, c) for i, c in enumerate(word))


def _hebrew(word):
    out, n = [], len(word)
    for i, c in enumerate(word):
        v = _HEBREW.get(c, c)
        if isinstance(v, tuple):
            v = v[0] if i == 0 else v[1]
        if c == "ה" and n > 1 and i == n - 1:
            v = ""                          # a final he is usually a vowel
        out.append(v)
    return "".join(out)


def _translit(word, cyr):
    sc = {_script(c) for c in word}
    if "cyrillic" in sc:
        table, initial = _CYR_TABLES[cyr]
        word = _cyrillic(word, table, initial)
    if "greek" in sc:
        word = _greek(word)
    if "georgian" in sc:
        word = word.translate(_NUSKHURI).translate(_GEORGIAN)
    if "armenian" in sc:
        word = _armenian(word)
    if "arabic" in sc:
        word = _arabic(word)
    if "hebrew" in sc:
        word = _hebrew(word)
    return word


def _prefold(s, mode="distinct"):
    """The steps before transliteration, shared by fold() and variants() so both see the
    same words: invisible characters out, separators to spaces, NFKC, punctuation, marks,
    lookalikes resolved by case, then lower-case."""
    # The apostrophe inside a Cyrillic word goes first, on composed text and before NFKC,
    # which would turn ´ into a space and a combining accent.
    s = _CYR_APOS.sub("", unicodedata.normalize("NFC", _remove_invisible(s)))
    # Lookalikes resolve after NFKC, so a fullwidth or mathematical letter is judged as the
    # letter it becomes. The few NFKC would redraw (Ϲ into Σ) pass through it unchanged and
    # take their NFKC form only if the lookalike pass left them in their own script.
    s = _nfkc_keeping_lookalikes(_symbols_to_space(s))
    s = _other_to_ascii(s.translate(_MARK_LETTERS).translate(_PUNCT).replace("İ", "I"))
    s = _WORD.sub(lambda m: _unmix(m.group(0), mode), _drop_marks_on_read_letters(s))
    return s.translate(_NFKC_FORM).lower()


def fold(text, scheme=None):
    """Lower-case Latin rendering of `text` for matching. ASCII input returns text.lower().

    `scheme` picks the Cyrillic table ("ru", "ru_alt", "ru_iso", "ru_bgn", "mn", "kk_lat",
    "uk", "uk_alt"); left as None it follows the letters (see the module docstring).
    scheme="latin_alt" applies the German ae/oe/ue and đ as dj before the diacritics go, and
    "tr_alt" Turkish ş as sh;
    "lookalike_latin" and "lookalike_majority" read a mixed-script word all to Latin, or by
    the script with the most letters, instead of by the letters only one script has.
    Letters of a script kept as written stay as they are."""
    s = text or ""
    if s.isascii():
        return s.lower()
    s = _prefold(s, {"lookalike_latin": "latin", "lookalike_majority": "majority"}.get(scheme, "distinct"))
    forced = scheme if scheme in _CYR_TABLES else None
    s = _WORD.sub(lambda m: _translit(m.group(0), forced or _cyr_scheme(m.group(0))), s)
    if scheme == "latin_alt":
        s = s.translate(_LATIN_ALT)
    if scheme == "tr_alt":
        s = unicodedata.normalize("NFC", s).translate(_TR_ALT)
    s = _strip_latin_marks(s.translate(_LATIN))
    return s.lower()


def variants(text):
    """The default fold first, then each alternate romanization that differs from it."""
    s = text or ""
    out = [fold(s)]
    if s.isascii():
        return out
    sc = scripts(s)
    schemes = []
    if "cyrillic" in sc:
        # Every table, whatever the letters suggest: a guess about the language is one more
        # place a name can be steered, and a duplicate reading is dropped below.
        schemes += ["uk", "uk_alt", "ru", "ru_alt", "ru_iso", "ru_bgn", "mn", "kk_lat"]
    if "latin" in sc and _HAS_LATIN_ALT.search(s):
        schemes.append("latin_alt")
    if "latin" in sc and _HAS_TR_ALT.search(unicodedata.normalize("NFC", s)):
        schemes.append("tr_alt")
    if mixed_tokens(s):
        schemes += ["lookalike_latin", "lookalike_majority"]
    for sch in schemes:
        v = fold(s, sch)
        if v not in out:
            out.append(v)
    return out


_SKELETON_PAIRS = (("kh", "h"), ("ch", "h"), ("gh", "g"), ("th", "t"), ("dh", "d"),
                   ("ph", "f"), ("q", "k"), ("v", "w"))


def skeleton(text):
    """The consonant key an abjad spelling and its romanizations share: the fold's Latin
    letters with spaces gone, kh/ch to h, gh to g, th to t, dh to d, ph to f, q to k, v to w,
    then vowels, y and w dropped and a doubled letter written once. Letters kept as written
    do not enter it. A candidate key with many collisions: it decides nothing."""
    s = re.sub(r"[^a-z]", "", fold(text))
    for a, b in _SKELETON_PAIRS:
        s = s.replace(a, b)
    s = re.sub(r"[aeiouyw]", "", s)
    return re.sub(r"(.)\1+", r"\1", s)


__all__ = ["READ_SCRIPTS", "LOSSY_SCRIPTS", "fold", "variants", "skeleton",
           "strip_native_forms", "scripts", "unread", "lossy", "mixed_tokens"]

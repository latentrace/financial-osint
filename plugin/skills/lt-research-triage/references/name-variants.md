# Name variants and the script fold

Read this before a name search that crosses scripts, and before writing a zero on a foreign name.

- **The default name-variant set**, fired before any zero is written: transliteration
  and diacritics stripped, legal forms stripped and dotted (`L.P.`/`LP`), middle names
  and initials in and out, the registered address as a query where the name is common.
  The script fold runs in code inside `names.tokenize` and `names.norm_key`
  (`wt/sources/_base/fold.py`) at three levels. Read into Latin: Turkish ı İ ş ğ ç ö ü â î û
  and the other Latin letters; Cyrillic under the Russian table, the Kazakh letters on it, ж as
  j where ө or ү mark Mongolian or Kyrgyz, the Ukrainian national system where і ї є ґ appear
  without Kazakh letters; Greek; Georgian; Armenian. Read without vowels: Arabic, Persian, Urdu
  and Hebrew, matched to a romanization by `fold.skeleton` (a candidate, never more). Kept as
  written: Chinese, Japanese, Korean, Thai and the Indic scripts, which match only the same
  letters; cross to them by the registry identifier (`USCC:`, `JCN:`, `KR_BRN:`, each checked
  by its check digit in the anchor taxonomy), not by name. Fire
  `fold.variants(name)` as the transliteration variants: ё as yo, е as ye after a vowel
  (Tokayev), ж as j (Elbegdorj), the Kazakh 2021 Latin (Toqaev), ISO 9, the older Ukrainian
  forms and the Russian reading of a Ukrainian name, the German ae/oe/ue a German register
  writes for a Turkish or German ö and ü. Still by hand: a register spelling that differs in
  a letter (an unstressed о written а), translation against transliteration (ALPHA against
  ALFA), the patronymic in and out, a surname-first register, and the gendered surname forms
  (-ов/-ова, -ий/-а) that file one family under two spellings. Initials in a Russian record are the
  given name and the patronymic (A.B. is an Anna with every patronymic in B); add the English forms (Anne), diminutives and the passport form (Evgeniia), and resolve an exact-initial hit by
  city, employer and dates, never by the name. A name read without its vowels
  (`fold.lossy`) or kept as written (`fold.unread`) gets no zero from a token match at all.

## What the fold misses

- The fold reads Latin, Cyrillic, Greek, Georgian and Armenian, and Arabic and Hebrew only as consonants. Chinese, Japanese, Korean and the other scripts it keeps as written never meet a Latin spelling by name; Bulgarian ъ, German-style Cyrillic romanization and Uzbek Cyrillic's own Latin values are misses.

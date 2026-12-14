# Records and transcripts

Supplied records, coverage and absences, transcripts, translations and the list of what is missing. Workflow step 3. The worked examples come from the fictional Harbor Street case (`demo/CASE.md`); the other cases are the desk's own, told without their names.

## Records, transcripts and what is missing

This house style came out of seven rounds on one report and annex. The lint and the annex check hold the
structural halves (`revision_narration`, `tile_process_terms`, `tile_timeframe`,
`next_records_ranked`, `source_annex.py::missing_but_held`, `tools/quote_check.py`). What stays here
is judgment.

1. **A record the partner supplied is read and used.** Its label carries its weakness (a machine
   transcript is [Secondary]); the weakness never keeps it out of the document or sends the partner
   off to produce it again.
2. **Know a record's coverage before drawing an absence from it.** Does the transcript run from call
   to order to adjournment? Are two files two meetings or one meeting split? An absence ("no one
   mentions the purchase option") is only as wide as the record, is scoped to it, and is rechecked
   when the record grows. When a partner questions a record's shape, check identity AND coverage,
   and answer with the evidence. A control that returns its known record shows the search ran for
   that query, never that the index holds nothing: scope each zero to the queries and the record
   universe read ("the directory discloses no shareholder", not "no owner on the public record"),
   and never list an absence under Established. `control_absence` warns on the sentence shape.
3. **Transcripts.** Keep a byte-exact copy with its SHA-256. Quote word for word, and re-run
   `tools/quote_check.py` every time a transcript is replaced, because wording shifts. Where the
   captures carry page marks, `--strict-pages` fails a quote cited to a page it is not on (the
   right record at the wrong page, an error FieldGuide's audit coded as its own class). Put each
   passage with the transcript's time mark in the annex. Attribute an unlabeled speaker as Inferred,
   with the basis stated ("directors address counsel by first name; the minutes name counsel in full").
4. **A speaker's account and the instrument are two records.** When an official tells a public body
   what a deal requires, quote them [Secondary], read the instrument [Primary], state what it does
   and does not contain, name where else the commitment could be written, and add the
   What-not-to-conclude line (the difference does not by itself show anyone was misled). Where the
   speaker said it was not in the instrument, say so.
5. **What is missing is stated exactly and ranked:**
   - Never list a record the package holds.
   - Where a related record is held, name what is missing beyond it and the forms it could take:
     "The commission's calendar is in the package, and its entry for 20 February 2024 gives no agenda. An
     agenda, the chair's notes or a visitor log would show ...".
   - Each item says what it would settle and who holds it.
   - Rank by how far each record moves the story: records that could change a finding or its label
     first; confirmations of what is already held in another form last.
   - One order everywhere.

   A package that lists a held record as missing fails the gate; it is the error a partner reads as
   carelessness ("not inspiring confidence").
6. **The cover speaks the reader's language.** A label says what the value is ("purchase option, plus
   amounts due", not "price to exit"). A commitment carries its "by when". A contrast says what each
   figure is. A verification metric (checksums, byte matches, text captures) never leads a cover,
   because the reporter who supplied the records does not use it.
7. **Final form.** A delivered document never narrates its revision history ("partial transcript",
   "supplied on", "the earlier version"). When a record arrives, the document is rewritten as if it
   had always been in hand.
8. **A passage read in translation says whose translation it is.** A record
   in another language is cited to the original (custodian, issue, date, page), with the operative
   words in the original script beside the English, and the translation names its maker: a named
   reader of the language, the custodian's own English version, or a machine. A machine translation
   is a lead for what the passage says until a reader of the language has checked it against the
   original, and the claim resting on it carries that until then. A transliteration and a
   translation are different acts (ALFA is the register's name romanized; ALPHA is a translation of
   it), and only the first is a spelling of the name. Romanize a name the way its register does (the
   Ukrainian national system for a Ukrainian register), spell it one way throughout, and give the
   register's own spelling once. The lint's `name_variants` folds Turkish, Polish and other
   Latin-extended letters, so Özdemir beside Ozdemir is flagged as one name with two spellings.
9. **What a record can carry.** A current
   register entry that cites older agreements establishes the encumbrance and its dates, not the
   state of things at a later transfer; that reading is [Inferred], with its basis. A match on
   several attributes is shown as a two-sided table, each attribute against the source that
   carries it, so a reader sees which occur independently and the identification is [Inferred].
   A firm's chronology says, at each step, which firm acted and when the next one took over.

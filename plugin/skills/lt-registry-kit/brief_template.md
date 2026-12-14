# Registry job brief: template (lt-registry-kit)

Fill the angle brackets. Strike any line that does not apply. The skill and the site card carry the procedure; the
brief carries only what this job adds.

---

Job <JOB-ID> (<YYYY-MM-DD>). `py -3.13`, the Browser pane, signed in by the investigator at <site>. Load the
lt-registry-kit skill and its card `sites/<site>.md`, and run the procedure. Background: <file(s) and blocks to
read>. Work in a worktree cut from origin/main. Append this job's block to work/RUNNING.md; flip only this block at
the stop.

**Question.** <The one thing the run settles, as a question the records can answer. On the fictional demo case
(`demo/CASE.md`), that is who the secured party is on the financing statement against Skerrowmere Terminals LLC,
and whether it states an amount.>

**Control.** <Default: the card's known answer.> If it misses, stop.

**Searches** (identifier first, then each name spelling):

| Office / register | Number | Names (each spelling) | File prefix or RCS |
|---|---|---|---|
| <İSTANBUL / LBR> | <registry or B-number> | <...> | <...> |

**Value order** (acquire these first): <e.g. the change of name; the founding deed; any transfer naming the person>.
<TTSG: about one security code per four notices, so N notices means about M codes.>

**Downloads authorized by this brief:** <every record in the plan / only the deposits listed: ...>. Anything else needs
the investigator's yes in chat.

**Particulars to type per record.** Registry numbers; capital; every partner or shareholder and stake; every manager or
director with term and signing power; the seat; <extra: old and new names; the liquidator; ...>.

**Identity.** Compare the numbers beside <PERSON> across <records>. Masking in play: <the card's eras>. A masked print
may answer only "same on printed digits (N of M)". Key-table rows in <work/.../id_keys.csv>: <pre-authorized for rows
the kit checks / on the investigator's yes at the end>.

**Writes.** The findings file `docs/claude-code/<JOB-ID>_<date>.md`; held files through the site kit's `fetch` or
`ingest` into <held dir>; the search log under `work/<job>/`; the stanza shard
`docs/session-handoffs/stanzas/<date>/<JOB-ID>.md`; one deltas row; key-table rows as above. No canon write.
<Do not edit: ...>

**Stop rules.** The skill's stop-lines. Challenges are the investigator's: load the record in one tab, push a notification, and make
no request to the site until they say done.

**Findings file.** The skeleton's tables, the typed particulars, the identity verdicts, the searches that returned
nothing, the loose ends, and the lesson block (Expected / Actual / Delta / Friction).

**Close-out.** Branch `claude/<job-id-lower>-<date>`, pathspec commit with no AI-attribution trailer, push the session
branch only, open a PR, and hand back.

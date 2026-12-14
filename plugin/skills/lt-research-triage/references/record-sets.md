# Reading a record set: orient, narrow, read

A folder of held records (a records-request production, a portal pull, a partner's drop) is
read through its corpus map, FieldGuide's three stages in house code.
`python3 -m tools.corpus_map build <folder> --name <set>` indexes it; `orient` gives the counts,
the extraction faults, the top topics and the records no topic kept; `topic <id>` and
`search <scope> "<query>"` narrow; `doc` and `read` are page_map's card and readers over the
index. The same tools run as an MCP server (`python3 -m tools.corpus_map.server --index ...`).
- Topics are word counts and their labels are leads. A search needs a scope, and the whole set
  (`T`) is flagged: narrow first.
- A search names the pages in scope with no text layer. Its zero is void there until they are
  read or OCR'd.
- Open some UNPLACED records on purpose: the odd record is where the anomaly lane starts.
- `coverage` prints the Read column for the search record ("2 of 40 (1 in full)") and the records
  never surfaced. Report that figure; the breadth a narrowed read gave up is part of the finding's
  strength.

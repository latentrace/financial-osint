# Site card: Luxembourg Business Registers (LBR)

lbr.lu, catalogue row XBRD-09. The Luxembourg trade and companies register (RCS): each company's file summary, its
list of filings (deeds, changes of directors, managers and seat, annual accounts, NACE updates), and the RESA
publications.

## Route

- App: `https://www.lbr.lu/mjrcs-web-front/`, a single-page app over a JSON API (`/mjrcs-web-api/v1/`).
- The API is **Friendly-Captcha gated**. A direct request gets a 403 page. Never replay a challenge value or call the
  API yourself. This route has no pane helper, so the investigator reads the register in their own browser.
- Command line: `tools/lbr/lbr_kit.py filings | plan | ingest | skeleton | log | render`.
- Public without a sign-in: the name and number search, and the company summary. Signed in (the investigator's LBR account): the
  list of filings and every filing's PDF, free.
- Acquire by **save and ingest**. The investigator opens each filing's "Consult the filing" icon, and the browser
  saves the file as `<RCS>.pdf`, `<RCS> (1).pdf`, and so on, so names do not identify
  filings. `ingest` matches a file by the deposit number its text layer prints (`L` + 9 digits). A scan with no text
  layer is matched by save order against the files' modification times; the match is refused when the counts differ.
  A file printing a deposit outside the plan is never held.
- An RCS number for a vehicle that holds an LEI comes free from GLEIF: the LEI record's `registeredAs` is the RCS number (`registeredAt` RA000432 is the Luxembourg RCS).

## Known answer

Pick a filing you hold, or one you can read by eye at the register, with its company name, RCS number and deposit number.
The name search must list the company, and the filing must print its own deposit number in its text layer.

## Naming

`LBR_<RCS>_<YYYY-MM-DD>_<deposit>.pdf`; annual accounts `LBR_<RCS>_accounts_<year filed>_<deposit>.pdf`.

## Identity numbers

Filings of type MMT ("Update of the Luxembourg national identification number of natural persons") and some deeds print
13-digit national identification numbers. "[ID printed]" applies; the key table only. The kit has no Luxembourg
checksum yet, so `lbr_kit.py idcheck` compares the digits only.

## Traps

- Name search is relevance-ranked and broad (199 hits for one two-word name). A zero means no hit under that query, after the
  known answer passed.
- The filings table pages, so page it before calling the list complete.
- The "Beneficial owners" tab is a LuxTrust or eIDAS certificate login with no request form. It is the investigator's act, never the
  session's.
- The company profile extract is a paid order (EUR 10.43). Never placed.
- Filed accounts carry their notes as scans. Read them from `render` tiles.
- OpenCorporates' Luxembourg data stops around 2018, so an OC zero is void without a same-era known answer.

# Site card: Turkish Trade Registry Gazette (TTSG)

ticaretsicil.gov.tr, catalogue row XBRD-06. The custodian's gazette prints every registered change to a Turkish
company: founding (kuruluş), share transfers (pay devri), managers (müdür), capital (sermaye), title (unvan
değişikliği), seat (adres), liquidation (tasfiye).

Fallback without a sign-in: OCCRP's copy (Aleph collection 206). It is thin after 2012 and ends in September 2024, so
a zero there is weak and a zero after September 2024 is void.

## Route

- Page: `https://www.ticaretsicil.gov.tr/view/hizlierisim/ilangoruntuleme.php`. A redirect to `girisyap.php` means no
  sign-in.
- Pane: `tools/ttsg/pane.js` exposes `TTSG.search({office, number, title, label})`, `TTSG.resolveAll(guids)`,
  `TTSG.viewerUrl(guid)` and `TTSG.digest(obj)`. Offices: `TTSG.OFFICES` (İSTANBUL 232, ANTALYA 19, ANKARA 18, İZMİR
  233...).
- Command line: `tools/ttsg/ttsg_kit.py plan | fetch | log | render | skeleton | idcheck`.
- Acquire by **sessionless fetch**. The viewer (`pdf_goster.php?Guid=<notice guid>`) embeds
  `tmp_gazete/<file guid>.pdf`, which any client can GET once the viewer has generated it. The custodian re-renders on
  every fetch (same size, new sha256), so a second fetch is DIFFERS and the held copy stays.

## Known answer

Pick a notice you hold, or one you can read by eye at the custodian, with its office, title, date, issue and page. The
search must list it.

## Naming

`TTSG_<PREFIX>_<YYYY-MM-DD>_<issue>_<page>.pdf`. The prefix follows the title the notice prints (`plan --prefix
"TITLE START=PREFIX"`), so one company under two titles gets two prefixes.

## The security code

After about four viewer requests the viewer serves a security-code form (`FormGuvenlikKodu`) instead of the PDF.
`resolveAll()` stops there with `{captcha: true}`. Load that notice in a second tab for the investigator (`TTSG.viewerUrl(guid)`),
then make no request to the site until they say done. Any viewer request issues a new code and spoils the one they
are typing ("Güvenlik Kodu Hatalı"). Plan one code per four notices.

## Identity numbers by era (free copies)

| Notices of | What the custodian prints |
|---|---|
| 2004 to 2008 | Often names only; when a number is printed, it is whole (2007, 2008) |
| 2011 to 2017 | Whole (one 2015 founding printed asterisks only) |
| 2019 on | First three and last two digits, with 5 or 6 asterisks between |

`idcheck` uses the TC checksum (`tr_tc`). One-digit misprints beside the same name happen (2013, 2017): keep both
prints and mark the one that fails.

## Traps

- Title search is case- and dot-sensitive. One title written with İ and again with I found different companies. Run both.
- A liquidated company's later notices carry "TASFİYE HALİNDE " in front of the title, so a title search finds only the
  founding. Search by number.
- One number can carry several companies across decades (one number with two suffixes).
- The linked-notices box (`BagliIlan`) returns an empty error; the pane leaves it off.
- Kemer files under ANTALYA as "2600-KEMER". Some issues are in neither index.
- The PDFs are JBIG2 scans with no text layer. Read the `render` tiles. A notice can run onto the next page.
- Chamber registers (Istanbul ITO, Antalya ATSO) are CAPTCHA-gated, so the investigator reads them by hand.

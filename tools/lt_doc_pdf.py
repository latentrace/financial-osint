#!/usr/bin/env python3
"""Render a Latent Trace evidence document (markdown) as a styled PDF.
Generalized from a memo renderer: SRC, OUT, DOC_LABEL and DOC_DATE are
arguments, and the subtitle matcher accepts report and annex lead-ins.
Print adaptation of the brand: a white or warm-paper page, Chakra Petch display, serif
body, brass (#C9A227) accents, true-black text; brass TEXT on the page is the token #7A620D
(the design system's brassT: #8F741C read 4.48:1 on white and 4.11:1 on paper, under the
4.5:1 floor; corrected 2026-09-11).

Briefing constructs (2026-09-04; grammar shared with
wt/checkers/deliverable.py, which this script runs before building and which
refuses any document that fails a fail-class lint, exit 2):

  <!-- meta: label=BRIEFING; series=...; number=1; published=YYYY-MM-DD; asof=YYYY-MM-DD; version=1.0 -->
      the stamp strip (published / record current through / version) renders where
      the line sits; the page footer carries the same stamps.
  <!-- tiles -->  followed by a three-row table (values / labels / scope lines)
      the cover band; the scope row is what keeps a headline number honest. Each tile
      sets its label as a small caption over a hero figure and the scope line beneath
      (redesign of 2026-09-08). One hero size serves the band, 30pt stepping down to
      16pt until every value holds one line; a numeral's unit word ('$62.5 million')
      and a statute's title ('31 U.S.C. 3729', set as the title and '§ 3729') go
      small beside the hero. Keep labels to five words and scope lines to one
      sentence; the deliverable lint warns past 5 and 24 words.
  ## 01 Chapter title   then   ### The claim this chapter makes
      the numbered rail and the claim heading; a plain '## Heading' still renders
      as before.
  ![FIGURE N: Title as a question or claim](path.png)
  *Subtitle naming the population, unit, and exclusions.*
  Data: [table](path.csv)
      the caption stack; PNG/JPG only (a vector figure needs svglib, not installed).

Architecture constructs (the standard is
the house deliverable standard, the exemplar tools/lt_doc_template/report.md):

  ## What matters   then   1. **A bold proposition.** Its support [Primary]. Chapter 05.
      the decision layer's findings page: each numbered item renders as a row with a large
      brass numeral, the proposition bold, the support in body weight.
  > A one-paragraph callout.
      a quoted line renders as a shaded callout (the findings page's closing implication).
  <!-- contents -->
      a contents page generated from the render (page numbers are never typed), and from
      here on a running header on every page after the first naming the current chapter.
  <!-- pagebreak -->
      the author's page break: what follows opens a new page (a chapter after the contents, each
      annex of a companion, the ledger). On paper, whatever opens a body page, by this mark or by
      the flow, sits under the running head's hairline alone: a rule, a table's rule above its
      first row, or a spacer at the page's very top takes no room there (HRFlowable, Table, Spacer).
  <!-- exhibit -->  then  ![EXHIBIT N: title](path.png)  or  EXHIBIT N: title  over  > quoted lines
  Why it matters: ...  /  Establishes: ...  /  Does not establish: ...  /  Source: S###, [link](url)
      the evidence exhibit: the record itself (an image, or its excerpt in a callout) and the
      four lines that say what it does and does not establish.

The dark-field register (the maintainer's brainstorm on a report's tonal
fields, recorded in the house design system, "Tonal registers"):

  <!-- meta: ...; brand=THE NAME -->
      the masthead, the running heads, the page footer and the PDF metadata carry that name
      instead of LATENT TRACE, and the markdown's '# THE NAME' line raises the masthead the way
      '# LATENT TRACE' does. Without the key the house name stands, so every shipped document
      renders as before. It is furniture only: the body is the author's to scrub.

  <!-- meta: ...; ground=paper -->
      the page ground becomes the warm-paper token #F7F5EF (the callout ground steps to #ECE7DB);
      without the key the page stays white, so every shipped document renders as before.
  <!-- band: dark -->  ...  <!-- /band -->
      a dark field: true black, inset on the sheet (it reaches 0.3 inch into the margins, never the
      page edge), ink and brass type. The lint accepts it at three positions only: the cover band
      (before the legend: a full-width field holding the tiles or an adds strip across one row),
      the What-matters closer, and the closing chapter's opener. A field never splits; one taller
      than a page refuses the build. The cover band sits at the FOOT of page one and takes the
      height its content needs, so page one reads ivory then black in one move and the only ivory
      under the band is the colophon strip (over v1.1's white-black-white cover).

  <!-- adds: What this adds -->  followed by a two-row table (labels / lines)
      the EDITORIAL cover band: a short label in the display face over one sentence of what the
      package adds, dividers between, no hero numerals. The alternative to <!-- tiles --> for a
      package whose cover should carry findings rather than counts (the metric
      band was behaving like a dashboard and the counts were the least important material on the
      page). The mark's text after the colon sets a brass eyebrow. Two to four cells, a label of
      at most three words, a line of at most thirty; the lint warns past those.
  The paper register is the editorial house style the maintainer's mockup of 2026-09-11 set: a small
  masthead lockup (LATENT TRACE and the document class at the left, series, date and version at
  the right, one gold rule), the investigation's title large in Chakra Petch Bold (the site's display face)
  and a dek beneath (an italic line before the meta line), the stamp strip reduced to the two
  dates, the cover band full-bleed with compact values ($9M), the category beneath the value
  and thin dividers, headings with a trailing gold dash, quiet running heads (LATENT TRACE at the
  left; series, label and page at the right) and bare page numbers, the contents in serif with the
  page set to the right, Reporting value as two labelled columns (SUPPORTED BY THE RECORD, REPORTING
  LEADS), Landmines and Methodology side by side with a gold left rule each, an exhibit eyebrow
  naming the document (EXHIBIT 1 · CHANGE ORDER 2), the lead-ins (Observed, Inferred, Not
  established, Next record) as bold serif with their colons, the refined type scale (body copy a
  half point up with more leading; the claim headings in bold serif), and a larger source ledger.
  A legacy white render keeps its flow and its text layer.

The template critique (the third read, over a four-page briefing; every construct paper-gated, so the shipped documents render text-identical):

  1. **The proposition.** Established by the registry and the minutes [Primary]. Chapter 01.
      a finding row sets the bold proposition at finding size and everything after it as one quiet
      provenance line, so the finding dominates the scan.
  The legend (Source labels ... / How to read ...) on a document with a cover band renders as the
      cover's footer key (HOW TO READ THIS BRIEFING, small, above the tagline), so page two opens on
      What matters and the label mechanics never compete with the findings.
  **Why it matters:** ...   /   **Established:** ... **Inferred:** ... **Not established:** ... **Next record:** ...
      a paragraph of lead-ins renders as the status block: bold serif labels at the left, the sentence
      beside, hairlines between rows, a rule above; never capitals or badges. A lone Why-it-matters
      line under the claim heading renders as a one-row block. Observed still reads as a lead-in.
  > The bottom line.
      the What-matters closer (on the field, or the pale callout when no field is budgeted) carries a
      BOTTOM LINE label: what the record establishes, and what remains.
  Established: ... Unresolved: ... To resolve: ...
      Reporting value's two columns read ESTABLISHED and TO RESOLVE (the earlier lead-ins still map).
  ## What not to conclude   with   - X does not establish Y.
      the cautions section (Landmines and Cautions still accepted) sits beside Methodology and takes
      bullets; a black full rule and a BACK MATTER eyebrow mark the turn from analysis to
      documentation before the first back-matter section.
  | ID | Record | Custodian | Date | Establishes | Status | Location |
      the seven-column ledger sets at a step above table size with the record and the claim columns
      carrying the width; a record-base tile (records reviewed, entities examined) sets its value in
      the muted token on the band, quieter than the consequence beside it.
"""
import os
import re
import sys
from pathlib import Path

# The entry point. Everything below the guard builds one document and
# reads its globals from the parsed source, so main() runs it in a fresh namespace for each call:
# nothing one build sets reaches the next, and a caller in process pays for reportlab and the
# fonts' modules once instead of once an interpreter. The command line runs the same main().
_BUILD = '_lt_doc_pdf_build'
_CODE = []


COVER_FIT_STEP_PT = 0.25      # the fit mode's step: how much smaller the cover's prose is set each pass
COVER_FIT_MAX_STEPS = 6       # 1.5 pt under its size is the least a reversed-out cover is set before the build refuses


def main(argv=None) -> int:
    """Build one document: argv is [md, pdf, label?, date?], sys.argv[1:] when omitted. Returns the exit
    code the command line exits with: 0 when written, 2 on a refusal (its lines on stderr), and 1 with
    the message on stderr for a refusal raised as SystemExit(text). Any other error propagates."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if not _CODE:
        _CODE.append(compile(Path(__file__).read_text(encoding='utf-8'), __file__, 'exec'))
    # A band-less dark cover is one black page. When a build finds the cover ending past page one it is
    # built again in a fit mode: first with the cover closed after the dek (the tiles, source line and
    # legend then open page two on paper), then with the dek's type a step smaller each pass.
    fit = None
    for _attempt in range(COVER_FIT_MAX_STEPS + 3):
        ns = {'__name__': _BUILD, '__file__': __file__, '__builtins__': __builtins__, '_ARGV': [__file__] + argv,
              '_COVER_FIT': fit}
        try:
            exec(_CODE[0], ns)
        except SystemExit as e:
            if e.code is None or isinstance(e.code, int):
                return e.code or 0
            sys.stderr.write(f'{e.code}\n')
            return 1
        if not (ns.get('COVER_PLAIN') and (ns.get('COVER_LAST') or [1])[0] > 1):
            return 0
        if fit is None:
            fit = {'close_after_dek': True, 'shrink': 0}
            continue
        if fit['shrink'] >= COVER_FIT_MAX_STEPS:
            sys.stderr.write('lt_doc_pdf: the dark cover does not fit page one with its text '
                             f'{COVER_FIT_STEP_PT * COVER_FIT_MAX_STEPS:.1f} pt smaller; shorten the cover text or the title\n')
            return 2
        fit = dict(fit, shrink=fit['shrink'] + 1)
    return 2


if __name__ == '__main__':
    sys.exit(main())

if __name__ == _BUILD:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    from reportlab.lib.colors import HexColor, black
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, HRFlowable, Table, TableStyle, KeepTogether, Image, CondPageBreak, PageBreak, Flowable
    from reportlab.platypus.tableofcontents import TableOfContents
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_RIGHT

    ROOT = Path(__file__).resolve().parents[1]
    if sys.path[:1] != [str(ROOT)]:
        sys.path.insert(0, str(ROOT))
    from wt.checkers import deliverable as dl  # noqa
    from wt import print_fonts as pf  # noqa

    _RLRule, _RLTable, _RLSpacer = HRFlowable, Table, Spacer


    def _under_running_head(f):
        """True while flowable `f` is being laid at the very top of the body frame on a page that carries
        the paper running head (page two on), where the head's own hairline sits just above it."""
        fr, cv = getattr(f, '_frame', None), getattr(f, 'canv', None)
        return (GROUND == 'paper' and fr is not None and getattr(fr, 'id', None) == 'f'
                and bool(getattr(fr, '_atTop', 0)) and cv is not None and cv.getPageNumber() >= 2)


    class HRFlowable(_RLRule):
        """Every rule the builder sets. The running head's hairline is the one rule at the top of a body
        page: a rule the flow sets at the frame's very top (a chapter's rule, the back-matter divider's)
        would sit just under it with nothing between, two rules where the design has one (on a report's chapter openings; the same double stood on 39 pages of 13 shipped
        PDFs). There the rule takes no room and draws nothing, and what follows opens the page with no
        space before, as after any page top."""

        def wrap(self, aw, ah):
            w, h = _RLRule.wrap(self, aw, ah)
            self._gone = _under_running_head(self)
            return (w, 0) if self._gone else (w, h)

        def getSpaceAfter(self):
            return 0 if getattr(self, '_gone', False) else _RLRule.getSpaceAfter(self)

        def draw(self):
            if not getattr(self, '_gone', False):
                _RLRule.draw(self)


    class Table(_RLTable):
        """Every table the builder sets, under the same rule: at the very top of a body page the first
        row's rule above (a status block's opening rule, or the separator reportlab repeats over the
        continuation of a split table) would double the running head's hairline, so it is not drawn.
        Row 0's LINEABOVE only; boxes and grids keep their edges."""

        def wrap(self, aw, ah):
            self._under_head = _under_running_head(self)
            return _RLTable.wrap(self, aw, ah)

        def draw(self):
            if not getattr(self, '_under_head', False):
                return _RLTable.draw(self)
            keep = self._linecmds
            self._linecmds = [c for c in (_without_row0_above(c, self._nrows) for c in keep) if c]
            try:
                _RLTable.draw(self)
            finally:
                self._linecmds = keep


    def _without_row0_above(cmd, nrows):
        """A table line command less its rule above row 0 (None when that was all it drew)."""
        op, (sc, sr), (ec, er) = cmd[0], cmd[1], cmd[2]
        if op != 'LINEABOVE' or not (isinstance(sr, int) and isinstance(er, int)):
            return cmd
        sr0, er0 = (sr + nrows if sr < 0 else sr), (er + nrows if er < 0 else er)
        if sr0 > 0:
            return cmd
        return None if er0 <= 0 else (op, (sc, 1), (ec, er)) + tuple(cmd[3:])


    class Spacer(_RLSpacer):
        """Every spacer the builder lays in the flow separates two things. One that spills to the very
        top of a body page (the 7pt after a table that ended at the foot of the page before, or the
        divider's air when its conditional break fires) has nothing above it to separate, and would push
        what opens the page down under the running head, a rule 21pt below the head's hairline where a
        chapter opened (one annex, page 13). There it takes no room."""

        def wrap(self, aw, ah):
            w, h = _RLSpacer.wrap(self, aw, ah)
            return (w, 0) if _under_running_head(self) else (w, h)

    SRC = _ARGV[1]
    OUT = _ARGV[2]
    DOC_LABEL = _ARGV[3] if len(_ARGV) > 3 else None
    DOC_DATE = _ARGV[4] if len(_ARGV) > 4 else None
    FONTS = str(ROOT / 'tools' / 'dossier_build' / 'fonts') + '/'
    BRASS = HexColor('#C9A227')
    BRASS_DARK = HexColor('#7A620D')      # brass text on white or paper (the token brassT; never raw brass at label sizes)
    BRASS_TEXT_HEX = '#7A620D'
    # the dark register's tokens (the design system's dark set)
    INK = HexColor('#F7F5EF')
    DARK_BODY = HexColor('#C9C4B8')       # serif sentences on black (12.1:1)
    DARK_MUTED = HexColor('#9C978B')      # labels, stamps, captions on black (7.2:1)
    DARK_PANEL = HexColor('#3A3A42')      # hairlines on black
    PAPER = HexColor('#F7F5EF')           # the warm-paper ground (ground=paper)
    CALLOUT_BG = {'white': '#F4F1EA', 'paper': '#ECE7DB'}
    DARK = False          # inside a <!-- band: dark --> block: styles and colors switch to the dark register
    COVER_DARK = False    # meta cover=dark: page one is a charcoal field closing on the black band
    IN_COVER = True       # true until the cover band closes; on a dark cover the copy reads in the dark register
    COVER_WORDS = {'dek': 0, 'tiles': []}   # word counts of the dek and the tile lines, for the band-fit refusal's message
    CHARCOAL = HexColor('#262320')   # warm graphite, one depth above the band's true black, never a medium grey
    GROUND = 'white'      # the meta key ground=paper paints PAPER under every page
    LOCKUP_DONE = False   # the paper masthead lockup was drawn (it carries the series and the version)

    pdfmetrics.registerFont(TTFont('Chakra', FONTS + 'ChakraPetch-Regular.ttf'))
    pdfmetrics.registerFont(TTFont('Chakra-Bold', FONTS + 'ChakraPetch-Bold.ttf'))
    # The same faces on every lane, found by the lookup the render QA and the render tests share: the
    # Linux system path the remote lane ships, then the Windows font folder, where a Windows box carries
    # them. A missing face raises, never substitutes.
    pdfmetrics.registerFont(TTFont('Serif', str(pf.require(pf.SERIF))))
    pdfmetrics.registerFont(TTFont('Serif-Bold', str(pf.require(pf.SERIF_BOLD))))
    pdfmetrics.registerFont(TTFont('Serif-Italic', str(pf.require(pf.SERIF_ITALIC))))
    pdfmetrics.registerFontFamily('Serif', normal='Serif', bold='Serif-Bold', italic='Serif-Italic', boldItalic='Serif-Bold')

    S = {
        'masthead': ParagraphStyle('masthead', fontName='Chakra-Bold', fontSize=22, leading=26, textColor=black, spaceAfter=2, tracking=0),
        'title': ParagraphStyle('title', fontName='Chakra-Bold', fontSize=14.5, leading=19, textColor=black, spaceBefore=10, spaceAfter=6),
        'subtitle': ParagraphStyle('subtitle', fontName='Serif-Italic', fontSize=9.5, leading=13.5, textColor=HexColor('#333333'), spaceAfter=10),
        'h2': ParagraphStyle('h2', fontName='Chakra-Bold', fontSize=11.5, leading=15, textColor=black, spaceBefore=16, spaceAfter=5),
        'body': ParagraphStyle('body', fontName='Serif', fontSize=9.3, leading=13.6, textColor=black, alignment=TA_JUSTIFY, spaceAfter=7, splitLongWords=False),
        'legend': ParagraphStyle('legend', fontName='Serif', fontSize=8.4, leading=12.2, textColor=HexColor('#222222'), alignment=TA_JUSTIFY, spaceAfter=6),
        'note': ParagraphStyle('note', fontName='Serif', fontSize=8.3, leading=11.8, textColor=HexColor('#222222'), alignment=TA_JUSTIFY, spaceAfter=4.5),
        'bullet': ParagraphStyle('bullet', fontName='Serif', fontSize=9.3, leading=13.6, textColor=black, spaceAfter=4, leftIndent=12, bulletIndent=2, splitLongWords=False),  # ragged right: a justified short list line opens rivers
        'cell': ParagraphStyle('cell', fontName='Serif', fontSize=8.0, leading=10.6, textColor=black),
        'cellhead': ParagraphStyle('cellhead', fontName='Chakra-Bold', fontSize=7.8, leading=10.2, textColor=black),
        # briefing constructs
        'stamp': ParagraphStyle('stamp', fontName='Chakra', fontSize=7.4, leading=10, textColor=HexColor('#444444'), spaceBefore=2, spaceAfter=8),
        'rail': ParagraphStyle('rail', fontName='Chakra-Bold', fontSize=8.2, leading=11, textColor=HexColor('#444444'), spaceBefore=18, spaceAfter=3),
        'claim': ParagraphStyle('claim', fontName='Chakra-Bold', fontSize=12.5, leading=16, textColor=black, spaceBefore=2, spaceAfter=5),
        # the chapter rail when no claim heading follows it: the rail is then the chapter's only head, and at
        # rail size it sat a step above body ('the subheader font which
        # leads each section is too small'); it takes the title's weight, numeral in brass, title in black
        'rail_head': ParagraphStyle('rail_head', fontName='Chakra-Bold', fontSize=14.5, leading=18.5, textColor=black, spaceBefore=18, spaceAfter=7),
        'h3': ParagraphStyle('h3', fontName='Chakra-Bold', fontSize=10.5, leading=14, textColor=black, spaceBefore=10, spaceAfter=4),
        'tile_label': ParagraphStyle('tile_label', fontName='Chakra', fontSize=7.2, leading=9.6, textColor=BRASS_DARK, spaceAfter=3),
        'tile_value': ParagraphStyle('tile_value', fontName='Chakra-Bold', fontSize=30, leading=33, textColor=black, spaceAfter=7),
        'tile_scope': ParagraphStyle('tile_scope', fontName='Serif', fontSize=8.6, leading=11.4, textColor=HexColor('#444444')),
        'figrail': ParagraphStyle('figrail', fontName='Chakra-Bold', fontSize=7.2, leading=10, textColor=BRASS_DARK, spaceBefore=10, spaceAfter=1),
        'figtitle': ParagraphStyle('figtitle', fontName='Chakra-Bold', fontSize=10.5, leading=13.5, textColor=black, spaceAfter=2),
        'figsub': ParagraphStyle('figsub', fontName='Serif-Italic', fontSize=8.2, leading=11.2, textColor=HexColor('#444444'), spaceAfter=3),
        'figdata': ParagraphStyle('figdata', fontName='Serif', fontSize=7.4, leading=10, textColor=HexColor('#555555'), spaceBefore=2, spaceAfter=8),
        # architecture constructs (2026-09-11)
        'finding_num': ParagraphStyle('finding_num', fontName='Chakra-Bold', fontSize=20, leading=22, textColor=BRASS),
        'finding': ParagraphStyle('finding', fontName='Serif', fontSize=9.3, leading=13.6, textColor=black, splitLongWords=False),
        'callout': ParagraphStyle('callout', fontName='Serif', fontSize=9.3, leading=13.6, textColor=black, splitLongWords=False),
        'callout_i': ParagraphStyle('callout_i', fontName='Serif-Italic', fontSize=9.0, leading=13.2, textColor=HexColor('#222222'), splitLongWords=False),
        'exlabel': ParagraphStyle('exlabel', fontName='Chakra-Bold', fontSize=7.0, leading=10, textColor=BRASS_DARK),
        'extext': ParagraphStyle('extext', fontName='Serif', fontSize=8.4, leading=11.6, textColor=black, splitLongWords=False),
        'toc0': ParagraphStyle('toc0', fontName='Chakra', fontSize=8.8, leading=13.5, textColor=black, leftIndent=0),
        # the editorial house style on paper (the maintainer's mockup, 2026-09-11)
        'mast': ParagraphStyle('mast', fontName='Chakra-Bold', fontSize=11.5, leading=14, textColor=black),
        'mastclass': ParagraphStyle('mastclass', fontName='Chakra', fontSize=7.2, leading=10, textColor=HexColor('#444444'), spaceBefore=1),
        'mastmeta': ParagraphStyle('mastmeta', fontName='Chakra', fontSize=7.2, leading=10, textColor=HexColor('#444444'), alignment=TA_RIGHT),
        # the cover title in the display face, as on the site (the site sets headlines in Chakra Petch;
        # the repo carries Regular and Bold, the site's SemiBold is a fetch and a surface-and-ask); the dek stays serif
        'title_display': ParagraphStyle('title_display', fontName='Chakra-Bold', fontSize=23, leading=27.5, textColor=black, spaceBefore=18, spaceAfter=8),
        'dek': ParagraphStyle('dek', fontName='Serif', fontSize=11.6, leading=15.6, textColor=HexColor('#222222'), spaceAfter=7),
        # the cover's second line on a dark cover: what is in the envelope, a step under the name
        'title_sub': ParagraphStyle('title_sub', fontName='Chakra', fontSize=15.5, leading=20.5, textColor=black, spaceAfter=4),
        'colhead': ParagraphStyle('colhead', fontName='Chakra-Bold', fontSize=8.2, leading=11, textColor=black, spaceAfter=4),
        'side': ParagraphStyle('side', fontName='Serif', fontSize=9.4, leading=13.2, textColor=black, spaceAfter=5, splitLongWords=False),
        'toc_num': ParagraphStyle('toc_num', fontName='Chakra-Bold', fontSize=8.4, leading=12.6, textColor=BRASS_DARK),
        'toc_entry': ParagraphStyle('toc_entry', fontName='Serif', fontSize=9.4, leading=12.6, textColor=black),
        'toc_page': ParagraphStyle('toc_page', fontName='Chakra', fontSize=8.0, leading=12.6, textColor=HexColor('#444444'), alignment=TA_RIGHT),
        'contents_note': ParagraphStyle('contents_note', fontName='Chakra', fontSize=7.4, leading=10, textColor=HexColor('#555555')),
        # the template critique (2026-09-11): the proposition dominates the finding row, its provenance is one quiet line
        'finding_prop': ParagraphStyle('finding_prop', fontName='Serif-Bold', fontSize=10.6, leading=14.6, textColor=black, splitLongWords=False),
        'finding_src': ParagraphStyle('finding_src', fontName='Serif', fontSize=8.8, leading=12.0, textColor=HexColor('#3D3A33'), spaceBefore=2, splitLongWords=False),
        # the cover's footer key (the legend, off the findings page)
        'key': ParagraphStyle('key', fontName='Serif', fontSize=8.4, leading=11.4, textColor=HexColor('#55524B'), splitLongWords=False),
        # the status block: bold serif labels beside their sentences, never capitals or badges
        'status_label': ParagraphStyle('status_label', fontName='Serif-Bold', fontSize=9.8, leading=13.6, textColor=black),
        'status_text': ParagraphStyle('status_text', fontName='Serif', fontSize=9.8, leading=13.6, textColor=black, splitLongWords=False),
        # the back-matter divider, the ledger a step above table size, bullets inside a side column
        'divider': ParagraphStyle('divider', fontName='Chakra-Bold', fontSize=7.4, leading=10, textColor=BRASS_DARK),
        'ledger': ParagraphStyle('ledger', fontName='Serif', fontSize=9.0, leading=12.4, textColor=black),
        'ledgerhead': ParagraphStyle('ledgerhead', fontName='Chakra-Bold', fontSize=8.2, leading=10.8, textColor=black),
        'side_bullet': ParagraphStyle('side_bullet', fontName='Serif', fontSize=9.4, leading=13.2, textColor=black, spaceAfter=4, leftIndent=10, bulletIndent=0, splitLongWords=False),
        # `lede=compact`: the opening before the contents mark, set a touch tighter so a one-page opening
        # stays on page one. Absent the key the opening is ordinary body copy.
        'body_lede': ParagraphStyle('body_lede', fontName='Serif', fontSize=9.0, leading=12.4, textColor=black, alignment=TA_JUSTIFY, spaceAfter=3.4, splitLongWords=False),
    }
    HAS_CONTENTS = False      # set by the <!-- contents --> mark: a contents page from the render and a running header
    NAV = 0                   # meta nav=1|2 (2026-10-05): bookmarks, linked contents and IDs; see below
    NAV_KEYS = set()          # every anchor key handed out, so a repeated heading gets a distinct key
    ANCHOR_PAGES = {}         # anchor key -> page, from the last pass; written beside the PDF as <stem>.anchors.json
    LEDGER_IDS = set()        # source IDs that own a ledger row in this document (the targets of ID links)
    SOURCE_ID_RE = re.compile(r'(?<![\w#/.-])((?:B[0-9]-\d+[a-z]?)|(?:S\d{3,4}))(?![\w-])')

    # The dark register: the same styles with the dark tokens. Chakra headings in ink, labels and stamps
    # in muted, numerals in brass (as one report sets its gold), serif sentences in the body token
    # at nine points and up (a hairline serif reversed out below that fills in on toner).
    _DARK_INK = ('masthead', 'title', 'title_display', 'title_sub', 'h2', 'h3', 'claim', 'rail_head', 'figtitle', 'cellhead', 'mast')
    _DARK_MUTED = ('rail', 'stamp', 'tile_label', 'figrail', 'exlabel', 'toc0', 'figdata', 'mastclass', 'mastmeta')
    _DARK_BRASS = ('finding_num', 'tile_value')
    DARK_SERIF_MIN = 9.0
    SD = {}
    for _name, _style in S.items():
        if _name in _DARK_INK:
            SD[_name] = ParagraphStyle(_name + '_dark', parent=_style, textColor=INK)
        elif _name in _DARK_MUTED:
            SD[_name] = ParagraphStyle(_name + '_dark', parent=_style, textColor=DARK_MUTED)
        elif _name in _DARK_BRASS:
            SD[_name] = ParagraphStyle(_name + '_dark', parent=_style, textColor=BRASS)
        else:
            _size = max(_style.fontSize, DARK_SERIF_MIN)
            SD[_name] = ParagraphStyle(_name + '_dark', parent=_style, textColor=DARK_BODY, fontSize=_size,
                                       leading=round(_style.leading * _size / _style.fontSize, 1))

    _FIT = globals().get('_COVER_FIT') or {}     # set by main() when a band-less dark cover ran past page one
    _FIT_CACHE = {}
    COVER_FIT_STYLES = ('body', 'body_lede', 'dek')

    def st(name):
        """The style for the current register: the dark set inside a band, and on a dark cover for
        every flowable before the band closes (the charcoal field reads the same tokens as the band)."""
        if COVER_DARK and IN_COVER and not DARK and name in COVER_FIT_STYLES and _FIT.get('shrink'):
            # the fit mode (see main): the cover's prose a step smaller a pass, so the cover stays one page
            if name not in _FIT_CACHE:
                base = SD[name]
                size = round(base.fontSize - COVER_FIT_STEP_PT * _FIT['shrink'], 2)
                _FIT_CACHE[name] = ParagraphStyle(name + '_coverfit', parent=base, fontSize=size,
                                                  leading=round(base.leading * size / base.fontSize, 2))
            return _FIT_CACHE[name]
        return SD[name] if (DARK or (COVER_DARK and IN_COVER)) else S[name]

    AVAIL = letter[0] - 1.8 * inch
    FRAME_H = letter[1] - 1.7 * inch  # page height less the top and bottom margins set on the doc below
    FRAME_PAD = 6                     # reportlab's default frame padding, each side
    # the dark field. The cover band runs full-bleed, page edge to page edge (the maintainer's mockup), with its
    # tiles on the text column; a synthesis band sits on the text column with a small inset.
    LEFT_MARGIN, BOTTOM_MARGIN = 0.9 * inch, 0.95 * inch
    FIELD_PAD_X, FIELD_PAD_TOP, FIELD_PAD_BOTTOM = 0.26 * inch, 0.30 * inch, 0.34 * inch
    COVER_PAD_TOP, COVER_PAD_BOTTOM = 0.72 * inch, 1.11 * inch      # a band that stops on the bottom margin
    KEY_FOOT_Y = 0.75 * inch          # the cover's footer key is drawn upward from here, above the tagline
    KEY_GAP = 8                       # the ivory between the key's first line and the band's black
    COVER_DARK_PAD_TOP, COVER_DARK_PAD_BOTTOM = 0.79 * inch, 0.30 * inch   # the air under the zone's gold rule   # the foot-set band at roughly a quarter of page one
                                                                 # (punctuation, not a second page)
    FIELD_INNER = AVAIL + 2 * FRAME_PAD - 2 * FIELD_PAD_X
    # an ID-headed ledger on paper, by column count: the record and the claim columns carry the width
    LEDGER_FRACS = {5: [0.08, 0.40, 0.16, 0.18, 0.18],
                    7: [0.07, 0.21, 0.12, 0.11, 0.27, 0.12, 0.10]}   # ID, Record, Custodian, Date, Establishes, Status, Location
    CHRONO_FRACS = {3: [0.22, 0.48, 0.30]}                           # a chronology on paper: the date narrow, the event wide
    IN_REPORTING = False              # inside '## Reporting value': on paper the section renders as two labelled columns
    # ESTABLISHED and TO RESOLVE (the template critique, 2026-09-11: 'supported by the record' can read as a
    # clearance; the earlier lead-ins still map). Never 'publishable': the record supports, the newsroom decides.
    REPORTING_LEADIN = re.compile(r'\b(Established|Supported by the record|On the record|Unresolved|Reporting leads?|Open questions?|To resolve)\s*:\s*')
    REPORTING_HEADS = ('ESTABLISHED', 'TO RESOLVE')
    BACK_MATTER = ('methodology', 'source ledger', 'sources')   # with the cautions section (dl.CAUTIONS_H2): the documentation after the analysis


    def is_side(name):
        """The two sections that render side by side on paper: the cautions (What not to conclude,
        Landmines, Cautions) and Methodology, a gold left rule each."""
        return bool(dl.CAUTIONS_H2.match(name)) or name.lower() == 'methodology'


    def is_back_matter(name):
        return is_side(name) or name.lower() in BACK_MATTER
    COMPACT_UNITS = {'million': 'M', 'billion': 'B', 'trillion': 'T', 'thousand': 'K'}

    # The paper register's type scale (the maintainer's second read, 2026-09-11: body copy a half point up with more
    # leading, tested at 100 percent on a laptop; only true metadata stays at metadata size). Applied only
    # when ground=paper, so a legacy white render keeps its flow and its text layer.
    PAPER_SCALE = {
        'body': (10.0, 15.0), 'bullet': (10.0, 15.0), 'finding': (10.3, 15.0), 'callout': (9.6, 14.6),
        'callout_i': (9.4, 14.2), 'legend': (9.2, 13.4), 'note': (9.0, 13.0), 'cell': (8.5, 11.6),
        'cellhead': (8.0, 10.6), 'extext': (9.4, 13.0), 'tile_scope': (9.0, 12.2), 'figsub': (8.6, 11.8),
        'figdata': (7.8, 10.6), 'toc0': (9.0, 13.8), 'stamp': (7.6, 10.4), 'subtitle': (9.8, 14.0),
        'exlabel': (8.0, 11.0), 'tile_label': (8.0, 10.8), 'key': (7.6, 10.2), 'finding_src': (9.4, 12.8),
        'status_label': (10.0, 15.0), 'status_text': (10.0, 15.0), 'divider': (8.0, 11.0), 'mastmeta': (7.8, 10.6),
        'mastclass': (7.8, 10.6), 'figrail': (8.0, 11.0), 'body_lede': (9.3, 12.8),
    }
    # The chapter opening (the maintainer's fourth read, 2026-09-17: "the small question font is hard to read; font changes so
    # much"): the question rail was 8.2pt bold sans in grey capitals, the claim 13.2pt bold serif, the status row
    # 9.8pt beside 10pt body, the exhibit and tile labels under 7.5pt. On paper the rail sets in sentence case a
    # step under body, near black; the claim comes one step down; the status row matches body; no label under 7.6pt.
    # The maintainer, 2026-10-14: the question at 9.6pt read too small against the 12.4pt claim; it now
    # sits a step over the claim, so the question leads and the bold serif answer follows it.
    PAPER_RAIL = (14.0, 18.0)
    PAPER_CLAIM = (12.4, 16.4)

    def paper_scale():
        for name, (size, lead) in PAPER_SCALE.items():
            S[name].fontSize, S[name].leading = size, lead
            dark_size = max(size, DARK_SERIF_MIN) if SD[name].fontName.startswith('Serif') else size
            SD[name].fontSize, SD[name].leading = dark_size, lead
        S['figrail'].spaceBefore = SD['figrail'].spaceBefore = 16      # air before an exhibit or a figure
        # serif carries meaning: the claim headline and the exhibit title in bold serif; the numerals a step larger
        S['claim'].fontName, S['claim'].fontSize, S['claim'].leading = 'Serif-Bold', PAPER_CLAIM[0], PAPER_CLAIM[1]
        S['rail'].fontSize, S['rail'].leading, S['rail'].textColor = PAPER_RAIL[0], PAPER_RAIL[1], HexColor('#222222')
        S['figtitle'].fontName, S['figtitle'].fontSize, S['figtitle'].leading = 'Serif-Bold', 11.0, 14.0
        S['finding_num'].fontSize, S['finding_num'].leading = 22, 24

    # A justified line cannot stretch around a token it may not break: one 64-character SHA-256 inside a
    # sentence pushes every word before it to the margins, which is what the annex's account provenance
    # did. A paragraph holding a token wider than this share of its column sets ragged
    # right instead, so the hash wraps to its own line and the sentence keeps its word spacing.
    LONG_TOKEN_SHARE = 0.34

    def ragged(style, text, width=None):
        """The style, set ragged right when the text carries a token too wide for a justified line."""
        if style.alignment != TA_JUSTIFY:
            return style
        limit = (width if width is not None else avail()) * LONG_TOKEN_SHARE
        plain = re.sub(r'<[^>]+>', '', text)
        if any(pdfmetrics.stringWidth(tok, style.fontName, style.fontSize) > limit for tok in plain.split()):
            return ParagraphStyle(style.name + '_ragged', parent=style, alignment=TA_LEFT)
        return style

    def avail():
        """The width the current register offers a construct."""
        return band_inner() if DARK else AVAIL

    def band_inner():
        """The inner width of the open band: the text column for the cover band, the inset field otherwise."""
        return AVAIL if band_positions.get(band_line) == 'cover' else FIELD_INNER
    COL_FRACS = {2: [0.34, 0.66], 3: [0.42, 0.33, 0.25], 4: [0.26, 0.17, 0.30, 0.27], 5: [0.20, 0.12, 0.25, 0.13, 0.30]}
    # A `<!-- widths: 0.2,0.3,... -->` comment line directly above a table overrides
    # COL_FRACS for that one table (fractions must sum to ~1 and match the column count).
    width_hint = None

    def build_table(rows, avail_width, fracs=None):
        ncols = len(rows[0])
        # the source ledger is evidence infrastructure, not fine print: on paper an ID-headed table sets a
        # step above table size, with the record and the claim columns carrying the width
        head = dl.strip_bold(rows[0][0]).strip().lower()
        ledger = GROUND == 'paper' and head == 'id'
        chrono = GROUND == 'paper' and head in dl.CHRONO_HEADS
        if fracs is None or len(fracs) != ncols:
            fracs = COL_FRACS.get(ncols, [1.0 / ncols] * ncols)
            if ledger and ncols in LEDGER_FRACS:
                fracs = LEDGER_FRACS[ncols]
            elif chrono and ncols in CHRONO_FRACS:
                fracs = CHRONO_FRACS[ncols]
        data = []
        for r, row in enumerate(rows):
            if ledger:
                style = st('ledgerhead') if r == 0 else st('ledger')
            else:
                style = st('cellhead') if r == 0 else st('cell')
            # the widow rule is for prose: on paper a cell keeps its last two words breakable, or a narrow
            # column splits 'official record' mid-word to keep them together
            cells = [Paragraph(inline(c if GROUND == 'paper' else nowidow(c)), style) for c in row]
            if NAV and ledger and r > 0:
                ids = SOURCE_ID_RE.findall(dl.strip_bold(row[0]))
                anchors = ''.join(f'<a name="src-{x}"/>' for x in ids)
                cells[0] = Paragraph(anchors + inline(row[0]), ParagraphStyle('ledger_id', parent=style, splitLongWords=0))
            data.append(cells)
        t = Table(data, colWidths=[f * avail_width for f in fracs], repeatRows=1, hAlign='LEFT')
        pad = (6 if ledger else 5) if GROUND == 'paper' else 3
        rules = [('LINEBELOW', (0, 0), (-1, 0), 1.1, BRASS),
                 ('LINEBELOW', (0, 1), (-1, -1), 0.35, HexColor('#D4CFC3' if GROUND == 'paper' else '#CCCCCC'))]
        t.setStyle(TableStyle(rules + [
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), pad),
            ('BOTTOMPADDING', (0, 0), (-1, -1), pad),
            ('LEFTPADDING', (0, 0), (-1, -1), 2),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ]))
        return t

    def esc(t):
        return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

    def inline(t):
        dark = DARK or (COVER_DARK and IN_COVER)     # a dark cover reads in the dark register too
        brass = '#C9A227' if dark else BRASS_TEXT_HEX
        t = esc(t)
        t = re.sub(r'\[([^\[\]]+?)\]\((https?://[^\s)]+)\)', r'<a href="\2" color="%s"><u>\1</u></a>' % brass, t)
        if NAV:
            # an internal link, [text](#key), to a heading's anchor or a ledger row ('#src-R1-24')
            t = re.sub(r'\[([^\[\]]+?)\]\((#[A-Za-z0-9_.:-]+)\)', r'<a href="\2" color="%s"><u>\1</u></a>' % brass, t)
            t = link_ids(t, brass)
        t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
        t = re.sub(r'(\[(?:Primary|Secondary|Inferred|Lead|Summary)[^\]]*\])', r'<font color="%s">\1</font>' % brass, t)
        t = re.sub(r'\^(\d+(?:,\d+)*)', r'<super><font size="6.2" color="%s">\1</font></super>' % brass, t)
        # an identifier set off in backticks (a hash, an IBAN, a registration number) reads a step down
        # and a shade back, so it is plainly a string to copy rather than a sentence to read
        t = re.sub(r'`([^`]+)`', r'<font size="8.6" color="%s">\1</font>' % ('#A39D91' if dark else '#3A3A3A'), t)
        return t

    def link_ids(t, colour):
        """Source IDs in running text link to their ledger row (nav only): an ID the ledger carries, outside any
        existing link or tag, becomes a link in the brass text token, without an underline."""
        if not LEDGER_IDS:
            return t
        parts = re.split(r'(<a\b[^>]*>.*?</a>|<[^>]+>)', t)
        for k in range(0, len(parts), 2):
            parts[k] = SOURCE_ID_RE.sub(
                lambda m: (f'<a href="#src-{m.group(1)}" color="{colour}">{m.group(1)}</a>'
                           if m.group(1) in LEDGER_IDS else m.group(1)), parts[k])
        return ''.join(parts)


    def nav_key(text, prefix='h'):
        """A stable anchor key for a heading: 'sec-2.1' for a numbered section heading, 'ch-01' for a chapter
        rail, otherwise a slug; a repeat takes a numeric suffix."""
        m = re.match(r'^(\d+(?:\.\d+)*)\.?\s', text)
        if m:
            base = f'ch-{m.group(1)}' if prefix == 'ch' else f'sec-{m.group(1)}'
        else:
            base = 'h-' + (re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:60] or 'x')
        k, n = base, 2
        while k in NAV_KEYS:
            k, n = f'{base}-{n}', n + 1
        NAV_KEYS.add(k)
        return k


    # --- briefing constructs ------------------------------------------------------

    def refuse_if_unshippable(text, base_dir):
        """The enforcement point: every fail-class deliverable
        lint must be clean or the PDF is not built. Warn-class findings print and pass."""
        rep = dl.report(text, base_dir=base_dir)
        if not dl.ok(text, base_dir=base_dir):
            sys.stderr.write(rep)
            sys.stderr.write('lt_doc_pdf: the document does not ship; fix the FAIL lines above\n')
            sys.exit(2)
        if '[WARN]' in rep:
            sys.stderr.write(rep)

    def stamp_verb(meta):
        """The word before the publication date on the stamp and in the footer. 'PUBLISHED' unless the
        document sets `stamp_verb=ISSUED` (on a discussion draft, 'published' and
        'discussion draft' pull in opposite directions). Absent the key every shipped document renders
        exactly as before."""
        return ((meta or {}).get('stamp_verb') or 'PUBLISHED').strip().upper()


    def stamp_strip(meta):
        parts = []
        if meta.get('published'):
            parts.append(stamp_verb(meta) + ' ' + dl.format_date(meta['published']).upper())
        if meta.get('asof'):
            parts.append(('RECORDS' if GROUND == 'paper' else 'RECORD') + ' CURRENT THROUGH ' + dl.format_date(meta['asof']).upper())
        if GROUND != 'paper' or not LOCKUP_DONE:      # without a lockup the strip carries the version and the series
            if meta.get('version'):
                parts.append('VERSION ' + meta['version'])
            if meta.get('series'):
                parts.append('SERIES ' + esc(meta['series']).upper())
        return Paragraph('&nbsp;&nbsp;·&nbsp;&nbsp;'.join(parts), st('stamp'))

    def doc_class_line():
        """'BRIEFING 2 · PREPARED FOR A PARTNER NEWSROOM': the label and number, then the subtitle's first segment."""
        m = _parsed.meta
        head = ' '.join(x for x in ((m.get('label') or ''), (m.get('number') or '')) if x).upper()
        seg = SUBTITLE_TEXT.split(' \u00b7 ')[0].strip().upper() if SUBTITLE_TEXT else ''
        return '  \u00b7  '.join(x for x in (head, seg) if x)

    def masthead_lockup():
        """The finding outranks the brand: the house name small at the left with the document class
        beneath, the series, the date and the version at the right, one gold rule (the maintainer's mockup).
        meta brand=NAME sets a different name in that slot."""
        m = _parsed.meta
        left = [Paragraph(esc(BRAND_UP).replace(' ', '&nbsp;'), st('mast'))]
        cls = doc_class_line()
        if cls:
            left.append(Paragraph(esc(cls), st('mastclass')))
        right_lines = []
        if m.get('series'):
            right_lines.append(esc(m['series']).upper())
        if m.get('published'):
            right_lines.append(esc(dl.format_date(m['published'])).upper())
        if m.get('version'):
            right_lines.append('V' + esc(m['version']))
        right = [Paragraph('<br/>'.join(right_lines), st('mastmeta'))] if right_lines else [Spacer(1, 1)]
        t = Table([[left, right]], colWidths=[AVAIL * 0.62, AVAIL * 0.38], hAlign='LEFT')
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LINEBELOW', (0, 0), (-1, -1), 0.9, BRASS),
        ]))
        return [t, Spacer(1, 4)]

    def dashed_heading(text, style):
        """A section heading with a short gold rule trailing it on the same line (the mockup's form)."""
        p = Paragraph(esc(text), style)
        w = pdfmetrics.stringWidth(text, style.fontName, style.fontSize) + 10
        t = Table([[p, HRFlowable(width=34, thickness=1.4, color=BRASS, hAlign='LEFT')]], colWidths=[w, 44], hAlign='LEFT')
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        t.spaceBefore = style.spaceBefore
        return t

    # The cover band. A tile is a caption (the label, small caps in dark brass) over a hero
    # figure, with the scope line beneath; a short brass keyline opens each tile, warm-grey
    # hairlines separate them, and one quiet rule closes the band. Every tile gets the same
    # inner width and every hero the same size, so the numerals sit on one line across the band.
    HERO_MAX, HERO_MIN, HERO_STEP = 30.0, 16.0, 0.5
    HERO_SMALL = 0.37          # the unit word or statute title, as a fraction of the hero size
    TILE_GUTTER = 12           # points between a tile's text and the hairline, each side
    KEYLINE_W, KEYLINE_T = 24, 1.6
    UNIT_VALUE = re.compile(r'^([$\u20ac\u00a3]?\d[\d,]*(?:\.\d+)?)\s+'
                            r'(million|billion|trillion|thousand|percent|per cent|points?|days?|months?|years?)$', re.I)
    STATUTE_VALUE = re.compile(r'^(\d+\s+U\.S\.C\.)\s+(?:\u00a7\s*)?(\d+[A-Za-z]*(?:\([^()]*\))*)$')

    def hero_parts(value):
        """Split a tile value into (small lead-in, hero, small tail): a numeral keeps its unit
        word small ('$62.5' + ' million'); a statute cite sets its title small and the section
        as the hero ('31 U.S.C. ' + '§ 3729'); anything else is the hero whole."""
        m = UNIT_VALUE.match(value)
        if m:
            unit = m.group(2).lower()
            if DARK and unit in COMPACT_UNITS:        # $9M on the band; the body keeps '$9 million'
                return '', m.group(1) + COMPACT_UNITS[unit], ''
            return '', m.group(1), ' ' + m.group(2)
        m = STATUTE_VALUE.match(value)
        if m:
            return m.group(1) + ' ', '\u00a7 ' + m.group(2), ''
        return '', value, ''

    def hero_width(parts, size):
        lead, hero, tail = parts
        small = size * HERO_SMALL
        return (pdfmetrics.stringWidth(lead, 'Chakra', small) + pdfmetrics.stringWidth(hero, 'Chakra-Bold', size)
                + pdfmetrics.stringWidth(tail, 'Chakra', small))

    def hero_size(parts_list, inner_width):
        """One size for the band: the largest, down to HERO_MIN, at which every hero holds one line."""
        size = HERO_MAX
        while size > HERO_MIN and any(hero_width(p, size) > inner_width for p in parts_list):
            size -= HERO_STEP
        return size

    def hero_markup(parts, size):
        lead, hero, tail = parts
        small = f'{size * HERO_SMALL:.1f}'
        grey = '#9C978B' if DARK else '#333333'
        out = f'<font name="Chakra" size="{small}" color="{grey}">{esc(lead)}</font>' if lead else ''
        out += esc(hero)
        if tail:
            out += f'<font name="Chakra" size="{small}" color="{grey}">{esc(tail)}</font>'
        return out

    def tile_band(tiles, avail_width):
        n = len(tiles)
        inner = (avail_width - 2 * TILE_GUTTER * (n - 1)) / n
        parts = [hero_parts(t.value) for t in tiles]
        size = hero_size(parts, inner)
        hero_style = ParagraphStyle('tile_hero', parent=st('tile_value'), fontSize=size, leading=round(size * 1.1, 1))
        cells = []
        for t, p in zip(tiles, parts):
            if DARK:
                # the maintainer's mockup (2026-09-11): the value first, the category beneath it in small capitals, one
                # short qualifier; thin dividers between the metrics and nothing else on the field. A
                # record-base tile (records reviewed, entities examined) sets its value in the muted token:
                # the cover states the finding, and the research performed sits quieter beside it.
                quiet = dl.RECORD_BASE.search(t.label) is not None
                value_style = ParagraphStyle('tile_hero_quiet', parent=hero_style, textColor=DARK_MUTED) if quiet else hero_style
                cells.append([Paragraph(hero_markup(p, size), value_style),
                              Spacer(1, 3),
                              Paragraph(esc(t.label.upper()), ParagraphStyle('tile_label_ink', parent=st('tile_label'), textColor=INK)),
                              Spacer(1, 2),
                              Paragraph(inline(t.scope), st('tile_scope'))])
            else:
                cells.append([HRFlowable(width=KEYLINE_W, thickness=KEYLINE_T, color=BRASS, hAlign='LEFT'),
                              Spacer(1, 5),
                              Paragraph(esc(t.label.upper()), st('tile_label')),
                              Paragraph(hero_markup(p, size), hero_style),
                              Paragraph(inline(t.scope), st('tile_scope'))])
        widths = [inner + (TILE_GUTTER if k > 0 else 0) + (TILE_GUTTER if k < n - 1 else 0) for k in range(n)]
        tbl = Table([cells], colWidths=widths, hAlign='LEFT')
        style = [
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 9),
            ('LEFTPADDING', (0, 0), (-1, -1), TILE_GUTTER),
            ('RIGHTPADDING', (0, 0), (-1, -1), TILE_GUTTER),
            ('LEFTPADDING', (0, 0), (0, -1), 0),
            ('RIGHTPADDING', (-1, 0), (-1, -1), 0),
        ]
        if not DARK:      # on paper the band keeps its closing rule
            style.append(('LINEBELOW', (0, 0), (-1, 0), 0.6, HexColor('#BFBFBF')))
        for k in range(1, n):
            style.append(('LINEBEFORE', (k, 0), (k, -1), 0.5, HexColor('#4A4A52') if DARK else HexColor('#D8D2C4')))
        tbl.setStyle(TableStyle(style))
        return [Spacer(1, 6), tbl, Spacer(1, 10)]

    # The editorial cover band (over one briefing's cover: the band was behaving like a
    # dashboard, four columns of counts competing with the headline and the dek, and the counts were
    # the least important material on the page). An adds cell is a short label in the display face
    # over one sentence of what the package adds, dividers between and nothing else on the field: the
    # band stays the signature element and stops shouting process metrics.
    ADDS_GUTTER = 10
    DARK_BODY_HI = HexColor('#DAD6CE')     # the dek reversed out: hierarchy comes from size, not from dimming
    DARK_QUAL = HexColor('#C3BDB1')        # the qualifying line under a finding, a step back and no further

    # A small-caps label wants air between the letters (the maintainer's cover mockup, 2026-09-16). Three
    # mechanisms fail first: a run of thin spaces collapses (reportlab normalises unicode whitespace
    # before it decodes entities), a single thin-space entity is dropped, and charSpace on the style is
    # accepted but never applied by the paragraph. A non-breaking space set small IS kept, so that is the
    # letterspacing: a word break carries the same gap either side of its own space and so reads wider.
    def spaced(text, size=2.6):
        """A label letterspaced, returned as MARKUP (already escaped)."""
        gap = '<font size="%s">&nbsp;</font>' % size
        return gap.join('&nbsp;' if ch == ' ' else esc(ch) for ch in text)

    def adds_band(adds, avail_width, eyebrow=None):
        """The cover's findings zone. On a dark cover this paints nothing: the page is one charcoal
        field and the zone is made by a gold hairline, air, and a shift in density (2026-09-16,
        over the two-field cover: the boundary between two large fills was doing more visual work than
        the content warranted). Each cell reads subject, then the new fact, then the qualification, and
        whitespace separates the columns, never a rule."""
        n = len(adds)
        inner = (avail_width - 2 * ADDS_GUTTER * (n - 1)) / n
        cat_style = ParagraphStyle('adds_cat', parent=st('tile_label'), fontName='Chakra-Bold',
                                   fontSize=7.8, leading=10.6, textColor=BRASS if DARK else BRASS_DARK,
                                   spaceAfter=0)
        label_style = ParagraphStyle('adds_label', parent=st('tile_label'), fontName='Serif-Bold',
                                     fontSize=10.6, leading=13.8, textColor=INK if DARK else black, spaceAfter=0)
        text_style = ParagraphStyle('adds_text', parent=st('tile_scope'), fontSize=9.0, leading=12.8,
                                    textColor=DARK_QUAL if DARK else HexColor('#3C3C3C'))
        cells = []
        COVER_WORDS['tiles'] = [len(a.text.split()) for a in adds]
        for a in adds:
            cell = []
            if a.category:
                cell += [Paragraph(spaced(a.category.upper()), cat_style), Spacer(1, 5)]
            # the widow guard glues the label's last two words; a glued pair wider than the column is split
            # mid-word by reportlab ("un / confirmed", 2026-10-14), so a long pair breaks freely
            pair = sum(len(w) for w in a.label.split(' ')[-2:]) if a.label.count(' ') >= 2 else 0
            cell += [Paragraph(esc(nowidow(a.label) if pair <= 18 else a.label), label_style), Spacer(1, 6),
                     Paragraph(inline(nowidow(a.text)), text_style)]
            cells.append(cell)
        widths = [inner + (ADDS_GUTTER if k > 0 else 0) + (ADDS_GUTTER if k < n - 1 else 0) for k in range(n)]
        tbl = Table([cells], colWidths=widths, hAlign='LEFT')
        tbl.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
            ('LEFTPADDING', (0, 0), (-1, -1), ADDS_GUTTER), ('RIGHTPADDING', (0, 0), (-1, -1), ADDS_GUTTER),
            ('LEFTPADDING', (0, 0), (0, -1), 0), ('RIGHTPADDING', (-1, 0), (-1, -1), 0),
        ]))
        head = []
        if eyebrow:
            head = [Paragraph(spaced(eyebrow.upper()), ParagraphStyle(
                'adds_eyebrow', parent=st('tile_label'), fontName='Chakra-Bold', fontSize=8.0,
                textColor=BRASS if DARK else BRASS_DARK, spaceAfter=0)),
                Spacer(1, 15)]
        # Inside a band the field's own padding separates the strip from what follows. On the paper
        # ground (a document that opens on its title rather than on a cover) there is
        # no padding, and the last cell's final line butts straight into the next paragraph.
        tail = [] if DARK else [Spacer(1, 14)]
        return head + [tbl] + tail

    def figure_block(fig, base_dir, avail_width):
        path = Path(base_dir) / fig.path
        if path.suffix.lower() == '.svg':
            sys.stderr.write(f'lt_doc_pdf: {fig.path} is SVG; vector figures need svglib, which is not installed (surface-and-ask). Export PNG at 300 ppi for now.\n')
            sys.exit(2)
        iw, ih = ImageReader(str(path)).getSize()
        w = min(avail_width, iw / 150.0 * inch)          # native size at 150 ppi, capped at the frame
        h = w * ih / iw
        if h > 4.3 * inch:
            h = 4.3 * inch
            w = h * iw / ih
        parts = [Paragraph(f'FIGURE {fig.number}', st('figrail')),
                 Paragraph(esc(fig.title), st('figtitle')),
                 Paragraph(inline(fig.subtitle), st('figsub')),
                 Spacer(1, 5),
                 Image(str(path), width=w, height=h, hAlign='LEFT')]
        if fig.data_url:
            parts.append(Paragraph(inline(f'Data: [{fig.data_anchor}]({fig.data_url})') if fig.data_url.startswith('http')
                                   else f'Data: {esc(fig.data_anchor)} ({esc(fig.data_url)})', S['figdata']))
        else:
            parts.append(Spacer(1, 8))
        return KeepTogether(parts)

    def callout(text, italic=False):
        """A quoted paragraph as a shaded callout: the mid-tone register (warm grey ground, a brass
        keyline at the left); inside a dark field the same keyline over the field itself."""
        p = Paragraph(inline(nowidow(text)), st('callout_i' if italic else 'callout'))
        t = Table([[p]], colWidths=[avail()], hAlign='LEFT')
        t.setStyle(TableStyle(([] if DARK else [('BACKGROUND', (0, 0), (-1, -1), HexColor(CALLOUT_BG[GROUND]))]) + [
            ('LINEBEFORE', (0, 0), (0, -1), 2.2, BRASS),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('RIGHTPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 9),
        ]))
        return t

    PROPOSITION = re.compile(r'\*\*(.+?)\*\*')


    def finding_row(num, text):
        """One row of the findings page: a large brass numeral, then the bold proposition and its support.
        On paper (the template critique, 2026-09-11) the proposition sets at finding size and everything
        after it, the provenance and the chapter, as one quiet line beneath, so the finding dominates."""
        numeral = Paragraph(f'{int(num):02d}', st('finding_num'))
        m = PROPOSITION.match(text)
        if GROUND == 'paper' and m and not DARK:
            body_p = [Paragraph(esc(nowidow(m.group(1))), S['finding_prop'])]
            rest = text[m.end():].strip()
            if rest:
                body_p.append(Paragraph(inline(nowidow(rest)), S['finding_src']))
        else:
            body_p = Paragraph(inline(nowidow(text)), st('finding'))
        t = Table([[numeral, body_p]], colWidths=[0.55 * inch, avail() - 0.55 * inch], hAlign='LEFT')
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (0, 0), 6),
            ('RIGHTPADDING', (1, 0), (1, 0), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        return t

    STATUS_LABEL_W = 1.5 * inch       # 'Not established' and 'Why it matters' hold one line in bold serif


    def status_block(text, rule_above=True):
        """The finding block's status lines as one structured block (the template critique, 2026-09-11):
        the lead-ins (Why it matters, Established, Inferred, Not established, Next record) in bold serif
        at the left, the sentence beside, a hairline between rows and a rule above, so the reader
        interrogates the chapter's status at a glance. Bold serif, never capitals or badges. A lone
        Why-it-matters line under the claim heading renders as a one-row block with no rule above, and
        a block that follows a table or an exhibit rides their terminal rule (rule_above=False), so two
        rules never stack. Returns the flowables (any text before the first lead-in as a body paragraph first)."""
        parts = dl.STATUS_LEADIN.split(text)
        out = []
        if parts[0].strip():
            out.append(Paragraph(inline(nowidow(parts[0].strip())), st('body')))
        rows = [[Paragraph(esc(label[:1].upper() + label[1:]), S['status_label']),
                 Paragraph(inline(nowidow(cap(seg.strip()))), S['status_text'])]      # a sentence after a stripped label starts with a capital
                for label, seg in zip(parts[1::2], parts[2::2])]
        if not rows:
            return out or [Paragraph(inline(nowidow(text)), st('body'))]
        why_only = len(rows) == 1 and rows[0][0].text.lower().startswith('why')
        t = Table(rows, colWidths=[STATUS_LABEL_W, AVAIL - STATUS_LABEL_W], hAlign='LEFT')
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 4.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 4.5),
            ('LINEBELOW', (0, 0), (-1, -1), 0.3, HexColor('#D4CFC3')),
        ] + ([('LINEABOVE', (0, 0), (-1, 0), 0.5, HexColor('#B8B2A2'))] if rule_above and not why_only else [])))
        t.spaceBefore, t.spaceAfter = (2, 10) if why_only else (8, 12)
        out.append(t)
        return out


    def back_matter_divider(cond=True, top=False):
        """The turn from analysis to documentation (the template critique, 2026-09-11): a black full rule,
        the major structural division of the design grammar, and a small brass eyebrow, before the first
        back-matter section. With `cond`, a conditional page break keeps the divider with what it opens;
        the side-by-side back matter passes cond=False and lays the eyebrow out itself (BackMatterOpen),
        because the conditional break was what left the eyebrow alone on a page when the row after it
        needed a whole frame (2026-09-16). `top` is the form that opens a page:
        no air above the rule (the frame's top is the air) and none below the eyebrow beyond the row's
        own gap, so a row that fits a page alone still fits it under its eyebrow. Wherever the divider
        opens a body page, its rule and the air above it give way to the running head's hairline (the
        re-bound HRFlowable and Spacer), so the two rules never double."""
        rule = HRFlowable(width='100%', thickness=0.7, color=black, spaceBefore=0, spaceAfter=5)
        lab = Paragraph('BACK MATTER&nbsp;&nbsp;·&nbsp;&nbsp;CAUTIONS, METHOD, SOURCES', S['divider'])
        if top:
            return [rule, lab]
        return ([CondPageBreak(2.4 * inch)] if cond else []) + [Spacer(1, 18), rule, lab, Spacer(1, 6)]


    FRAME_USABLE = FRAME_H - 12     # the frame's height less its 6pt paddings, the number a LayoutError names
    ROW_GAP_TOP = 10                # eyebrow to column heads when the eyebrow opens a page (the mid-page 6 + 16, collapsed)
    START_HERE_FREE = 0.7           # of the frame: with this much still free, the back matter starts on this page and
                                    # continues overleaf, because moving it would leave the page mostly blank
    MIN_TAIL = 0.2                  # of the frame: the least a continuation page carries; a split never leaves a sliver
    DIVIDER_PENDING = []            # the back-matter eyebrow, parked for emit_side to lay out with its row


    def _flow_h(f, w):
        _, h = f.wrap(w, 10 ** 6)
        return h + f.getSpaceBefore() + f.getSpaceAfter()


    class BackMatterOpen(Flowable):
        """The back-matter eyebrow and the side-by-side row it opens, laid out so the eyebrow is never
        alone on a page and never the last thing on one. One annex rendered with 121 characters
        on page 17 (the eyebrow's conditional break fired, the cautions-and-methodology row after it
        needed a whole frame, the reader met a near-empty page); the first fix put the eyebrow at the
        foot of page 16 over an inch and a half of white, a widowed heading (the same evening:
        "ensure the system is fixed and this doesn't happen again"). The rule, in order: the eyebrow and
        the whole row together where they fit on a part-used page; on a fresh page always the page-top
        form of the eyebrow, with the whole row under it when they fit, else with the row's first part
        and the rest continuing, cut so the continuation is never a sliver; on a page still mostly
        blank, the same start-and-continue here, because moving would strand the page; otherwise move,
        and the fresh page decides. wrap()
        reports an impossible height so the frame always asks split(), which returns real flowables.
        With empty leads it lays a row that has no eyebrow (the divider already drawn) by the same rule."""

        def __init__(self, lead, lead_top, whole, splitter):
            Flowable.__init__(self)
            self.lead, self.lead_top, self.whole, self.splitter = list(lead), list(lead_top), whole, splitter

        def wrap(self, aw, ah):
            self._lh = sum(_flow_h(f, aw) for f in self.lead)
            self._lt = sum(_flow_h(f, aw) for f in self.lead_top)
            _, self._wh = self.whole.wrap(aw, 10 ** 6)      # the row's own height, paddings in; the frame adds
            return aw, 10 ** 6                              # spaceBefore itself and clamps spaceAfter at its foot

        def split(self, aw, ah):
            lh, lt, wh = self._lh, self._lt, self._wh
            if ah >= FRAME_USABLE - 1:                                       # a fresh page: the page-top form, always
                if lt + ROW_GAP_TOP + wh <= ah:
                    self.whole.spaceBefore = ROW_GAP_TOP
                    return self.lead_top + [self.whole]                      # together, the eyebrow opening the page
                return self.lead_top + self.splitter(ah - lt, ROW_GAP_TOP)   # the eyebrow with the first part; the rest continues
            if lh + self.whole.getSpaceBefore() + wh <= ah:
                return self.lead + [self.whole]                              # together, here
            if ah >= START_HERE_FREE * FRAME_USABLE:
                return self.lead + self.splitter(ah - lh, None)              # the page would be left mostly blank: start here
            return []                                                        # move; the fresh page decides


    def exhibit_block(ex, base_dir, avail_width):
        """The evidence exhibit: EXHIBIT N rail, title, an optional subtitle, the record itself (an
        image, or its excerpt as an italic callout), then the four lines as a quiet two-column table."""
        eyebrow = f'EXHIBIT {ex.number}'
        src = ex.lines.get('source', '')
        m = re.search(r'\[([^\]]+)\]\(', src)
        name = (m.group(1) if m else re.sub(r'^\s*S\d{3,4}\s*,?\s*', '', src).split('(')[0]).strip(' .')
        if GROUND == 'paper' and name:
            eyebrow += '&nbsp;&nbsp;\u00b7&nbsp;&nbsp;' + esc(name.upper())
        parts = [Paragraph(eyebrow, st('figrail')), Paragraph(esc(ex.title), st('figtitle'))]
        if ex.subtitle:
            parts.append(Paragraph(inline(ex.subtitle), st('figsub')))
        parts.append(Spacer(1, 5))
        if ex.path:
            path = Path(base_dir) / ex.path
            if path.suffix.lower() == '.svg':
                sys.stderr.write(f'lt_doc_pdf: {ex.path} is SVG; vector figures need svglib, which is not installed (surface-and-ask). Export PNG at 300 ppi for now.\n')
                sys.exit(2)
            iw, ih = ImageReader(str(path)).getSize()
            w = min(avail_width, iw / 150.0 * inch)
            h = w * ih / iw
            if h > 4.3 * inch:
                h = 4.3 * inch
                w = h * iw / ih
            parts.append(Image(str(path), width=w, height=h, hAlign='LEFT'))
        else:
            parts.append(callout(ex.excerpt or '', italic=True))
        rows = [[Paragraph(label.upper(), st('exlabel')), Paragraph(inline(cap(ex.lines[label])), st('extext'))]
                for label in dl.EXHIBIT_LABELS if label in ex.lines]
        t = Table(rows, colWidths=[1.25 * inch, avail_width - 1.25 * inch], hAlign='LEFT')
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 3.5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
            ('LINEBELOW', (0, 0), (-1, -2), 0.3, HexColor('#D4CFC3')),
        ]))
        parts += [Spacer(1, 6), t, Spacer(1, 8)]
        return KeepTogether(parts)

    def _flatten(flowables):
        """The flowables a band collected, containers opened and page breaks dropped."""
        out = []
        for f in flowables:
            if isinstance(f, KeepTogether):
                out.extend(_flatten(f._content))
            elif isinstance(f, (CondPageBreak, PageBreak)):
                continue
            else:
                out.append(f)
        return out

    class DarkField(Flowable):
        """The dark field, holding the flowables between the band marks in the dark register. The cover
        band runs full-bleed across the page (the maintainer's mockup) with its content on the text column, and
        sits at the FOOT of page one: it takes the height its content needs and the air above it is
        ivory, so the cover reads white then black in one move (over v1.1's
        white-black-white sandwich; the band used to end a fraction of its own height below the copy
        and leave a second ivory field under it). A synthesis band sits on the text column and takes
        its content's height. A field never splits, and one taller than a page refuses the build: a
        dark field carries a handful of words or numbers."""
        def __init__(self, inner, cover=False, line=0):
            Flowable.__init__(self)
            self.inner = _flatten(inner)
            self.cover = cover
            self.line = line
            self.content_h = 0.0
            self.inner_w = AVAIL if cover else FIELD_INNER
            self.pad_top = ((COVER_DARK_PAD_TOP if COVER_DARK else COVER_PAD_TOP) if cover else FIELD_PAD_TOP)
            self.band_h = 0.0        # the black itself; on the cover the flowable is taller (the ivory above it)
            self.lift = 0.0          # on the cover: the ivory under the black, when the footer key needs more than one line

        def _key_lift(self):
            """How far the cover band's black must rise off the bottom margin so the footer key (the legend,
            drawn upward from 0.75 inch by on_page_end) sits wholly on the ivory strip under it. A one-line key
            fits the strip as it is (0); the September templates' four- and
            five-line keys printed every line past the first in dark ink on the band's black."""
            if not (self.cover and KEY_TEXT and GROUND == 'paper' and not COVER_DARK):
                return 0.0
            _, key_h = Paragraph(inline(KEY_TEXT), S['key']).wrap(letter[0] - 2 * LEFT_MARGIN, 200)
            key_top = KEY_FOOT_Y + key_h + KEY_GAP
            band_foot = BOTTOM_MARGIN + FRAME_PAD + 1        # where the band's black starts when it takes the rest of page one
            return max(0.0, key_top - band_foot)

        def getSpaceBefore(self):
            return 4

        def getSpaceAfter(self):
            return 0 if self.cover else 26      # the synthesis band stands off from what follows (a distinct handoff)

        def _measure(self, canv):
            y = 0.0
            for k, f in enumerate(self.inner):
                _, fh = f.wrapOn(canv, self.inner_w, FRAME_H)
                y += (f.getSpaceBefore() if k else 0) + fh + f.getSpaceAfter()
            return y

        def wrap(self, availWidth, availHeight):
            if self.cover and self.canv.getPageNumber() != 1:
                # the cover band belongs to page one; pushed to page two by a long dek it would draw its
                # ink-on-charcoal tokens on paper and vanish, as one briefing's did. Refuse instead.
                sys.stderr.write('lt_doc_pdf: the cover band does not fit on page one; shorten the dek or the title\n')
                sys.exit(2)
            self.width = availWidth
            self.content_h = self._measure(self.canv)
            self.lift = self._key_lift()
            if self.cover:
                # measure the overflow on page one and say it in words, so the fit is one edit, not a loop of
                # builds (one briefing took six rebuilds to find that 113 dek words fit and 118 did not)
                pad_bottom = COVER_DARK_PAD_BOTTOM if COVER_DARK else COVER_PAD_BOTTOM
                need = self.content_h + self.pad_top + pad_bottom + self.lift
                if need > availHeight:
                    over = need - availHeight
                    lead = SD['dek'].leading if 'dek' in SD else 15.6
                    lines = int(over / lead) + 1
                    tiles = ', '.join(str(n) for n in COVER_WORDS['tiles']) or '-'
                    sys.stderr.write(f'lt_doc_pdf: the cover band overflows page one by {over:.1f} pt (about {lines} dek '
                                     f'line(s), roughly {lines * 11} words); the dek has {COVER_WORDS["dek"]} words and '
                                     f'the tile lines {tiles}; cut that many words from the dek or the tiles\n')
                    sys.exit(2)
            pad_bottom = ((COVER_DARK_PAD_BOTTOM if COVER_DARK else COVER_PAD_BOTTOM) if self.cover else FIELD_PAD_BOTTOM)
            self.band_h = self.content_h + self.pad_top + pad_bottom
            if self.band_h > FRAME_H - 2 * FRAME_PAD:
                sys.stderr.write(f'lt_doc_pdf: the dark band at L{self.line} is taller than a page ({self.band_h / inch:.1f} in); '
                                 'a dark field carries a handful of words or numbers\n')
                sys.exit(2)
            # the cover band takes the rest of page one and paints only its own foot, so the black ends
            # on the bottom margin whatever the copy above it runs to
            self.height = max(self.band_h + self.lift, availHeight - 1) if self.cover else self.band_h
            return availWidth, self.height

        def split(self, availWidth, availHeight):
            return []

        def draw(self):
            c = self.canv
            c.saveState()
            if self.cover and COVER_DARK:
                # one field, no second rectangle: the page ground already carries the charcoal, so the
                # zone is a gold hairline and the air under it (the maintainer's cover mockup, 2026-09-16)
                c.setStrokeColor(BRASS); c.setLineWidth(0.9)
                c.line(0, self.band_h, AVAIL, self.band_h)
                x = 0
            elif self.cover:
                c.setFillColor(black)
                c.rect(-(LEFT_MARGIN + FRAME_PAD), self.lift, letter[0], self.band_h, stroke=0, fill=1)
                x = 0
            else:
                c.setFillColor(black)
                c.rect(-FRAME_PAD, 0, self.width + 2 * FRAME_PAD, self.band_h, stroke=0, fill=1)
                x = FIELD_PAD_X - FRAME_PAD
            c.restoreState()
            y = self.lift + self.band_h - self.pad_top
            for k, f in enumerate(self.inner):
                _, fh = f.wrapOn(c, self.inner_w, FRAME_H)
                if k:
                    y -= f.getSpaceBefore()
                y -= fh
                f.drawOn(c, x, y)
                y -= f.getSpaceAfter()

    class LTContents(TableOfContents):
        """The contents page as one paragraph per entry, 'NN  TITLE  ·  p. N' (the form one report's contents page uses), with a hairline between entries. reportlab's own entry draws the
        page number through a canvas callback that lands in the text layer before the title, which the
        render QA could not read back in order; a single paragraph keeps title and page together in the
        text a reader or a checker extracts. Entries come from the pass before (multiBuild)."""
        def wrap(self, availWidth, availHeight):
            entries = self._lastEntries or [(0, 'Contents', 0, None)]
            if GROUND == 'paper':
                dark = getattr(self, 'dark', False)
                num_st, entry_st, page_st = S['toc_num'], S['toc_entry'], S['toc_page']
                if dark:        # on a dark cover: brass numbers, the entries in ink, the pages muted, hairlines on the panel token
                    num_st = ParagraphStyle('toc_num_dark', parent=num_st, textColor=BRASS)
                    entry_st = ParagraphStyle('toc_entry_dark', parent=entry_st, textColor=HexColor('#DAD6CE'))
                    page_st = ParagraphStyle('toc_page_dark', parent=page_st, textColor=DARK_MUTED)
                rows = []
                for level, text, page, key in entries:
                    m = re.match(r'^(\d{2})\s+(.*)$', text)
                    if not m and TOC_LETTERS:
                        m = re.match(r'^Annex ([A-Z]):\s+(.*)$', text)
                    num, title = (m.group(1), m.group(2)) if m else ('', text)
                    est = entry_st
                    if level:
                        est = ParagraphStyle('toc_entry_l1', parent=entry_st, leftIndent=14, fontSize=entry_st.fontSize - 0.8)
                    label, page_txt = esc(title), f'p.&nbsp;{page}'
                    if NAV and key:
                        label, page_txt = f'<a href="#{key}">{label}</a>', f'<a href="#{key}">{page_txt}</a>'
                    rows.append([Paragraph(num, num_st), Paragraph(label, est),
                                 Paragraph(page_txt, page_st)])
                self._table = Table(rows, colWidths=(0.32 * inch, availWidth - 0.32 * inch - 0.5 * inch, 0.5 * inch), hAlign='LEFT')
                self._table.setStyle(TableStyle([
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
                    ('LINEBELOW', (0, 0), (-1, -1), 0.4 if dark else 0.3, DARK_PANEL if dark else HexColor('#D4CFC3')),
                ] + [cmd for i, (lv, _, _, _) in enumerate(entries) if lv
                     for cmd in (('TOPPADDING', (0, i), (-1, i), 1.2), ('BOTTOMPADDING', (0, i), (-1, i), 1.2))]))
            else:
                rows = [[Paragraph(f'{esc(text)}&nbsp;&nbsp;\u00b7&nbsp;&nbsp;p.\u00a0{page}', st('toc0'))]
                        for level, text, page, key in entries]
                self._table = Table(rows, colWidths=(availWidth,), hAlign='LEFT')
                self._table.setStyle(TableStyle([
                    ('LEFTPADDING', (0, 0), (-1, -1), 0),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ]))
            self.width, self.height = self._table.wrapOn(self.canv, availWidth, availHeight)
            return self.width, self.height

    class AuthorBreak(PageBreak):
        """The page break a `<!-- pagebreak -->` mark sets: a PageBreak the back-matter divider can tell apart
        from the builder's own (the cover's), so only an author's break gives the divider its page-top form."""


    def contents_block(n_entries):
        """The contents page, built from the render (page numbers are read off the pass before, never
        typed) over the chapter rails and section headings that follow the mark. The page-break guard
        measures the block from its entry count, so the contents never straddle a page."""
        toc = LTContents()
        toc.levelStyles = [st('toc0')]
        toc.dark = COVER_DARK and IN_COVER      # a contents mark on a dark cover sets in the dark register
        need = 0.6 * inch + n_entries * (st('toc0').leading + 8)
        if GROUND == 'paper':
            need = 0.55 * inch + n_entries * (S['toc_entry'].leading + 6)
            tail = [Spacer(1, 38)]
            if CONTENTS_NOTE:
                need += 0.3 * inch
                tail = [Spacer(1, 10), Paragraph(esc(CONTENTS_NOTE.upper()), S['contents_note']), Spacer(1, 28)]
            return [CondPageBreak(min(need, 0.7 * FRAME_H)), dashed_heading('CONTENTS', st('h2')), toc] + tail
        return [CondPageBreak(min(need, 0.7 * FRAME_H)),
                Paragraph('CONTENTS', st('h2')),
                HRFlowable(width=1.1 * inch, thickness=1.4, color=BRASS, spaceAfter=8, hAlign='LEFT'),
                toc, Spacer(1, 38)]

    class LTDocTemplate(BaseDocTemplate):
        """Notifies the contents page of every tagged heading and tracks the running chapter."""
        def __init__(self, *a, **k):
            BaseDocTemplate.__init__(self, *a, **k)
            self.current_chapter = ''

        def handle_documentBegin(self):
            self.current_chapter = ''
            self._nav_last = -1
            BaseDocTemplate.handle_documentBegin(self)

        def afterFlowable(self, flowable):
            nav = getattr(flowable, '_nav', None) if NAV else None
            if nav:
                level, title, key = nav
                level = max(0, min(level, getattr(self, '_nav_last', -1) + 1))
                self._nav_last = level
                top = min(self.frame._y + getattr(flowable, 'height', 0) + 14, self.pagesize[1])
                self.canv.bookmarkHorizontalAbsolute(key, top)
                self.canv.addOutlineEntry(title, key, level=level, closed=level > 0)
                ANCHOR_PAGES[key] = self.page
            toc_text = getattr(flowable, '_toc_text', None)
            if toc_text:
                self.notify('TOCEntry', (getattr(flowable, '_toc_level', 0), toc_text, self.page, nav[2] if nav else None))
            for t in getattr(flowable, '_toc_texts', ()) or ():
                self.notify('TOCEntry', (0, t, self.page))
            running = getattr(flowable, '_running', None)
            if running:
                self.current_chapter = running

    # --- parse -----------------------------------------------------------------------

    story, first_para_done = [], False
    in_notes = False
    in_bullet = False
    bullet_text = '\u2022'
    NUMBERED_ITEM = re.compile(r'^\d{1,2}\. \S')
    title_done = False
    title_text = 'Latent Trace'
    pending = []
    meta = {}
    in_findings = False       # inside '## What matters': numbered items render as finding rows
    finding_num = None
    quote_buf = []
    band_stack = []           # the story outside an open band, while the band collects its own
    band_line = 0
    reporting_buf = []        # on paper: the Reporting value paragraphs, rendered as two labelled columns
    side_bufs, side_order, side_current = {}, [], None    # on paper: Landmines and Methodology side by side
    with open(SRC, encoding='utf-8') as _f:
        source_text = _f.read()
    # meta xref=PATH (2026-10-05): a {{annex:KEY}} token becomes the page on which KEY's anchor
    # landed in a companion's render, read from that render's <stem>.anchors.json at PATH (relative to the source),
    # so a page reference across two PDFs is read off the render and never typed. An unresolved token refuses the build.
    _xm = re.search(r'<!--\s*meta:[^>]*?\bxref=([^;\s>]+)', source_text)
    if _xm and '{{annex:' in source_text:
        import json as _json
        _xp = Path(SRC).resolve().parent / _xm.group(1)
        _xmap = _json.loads(_xp.read_text(encoding='utf-8')) if _xp.exists() else {}
        _miss = sorted({k for k in re.findall(r'\{\{annex:([A-Za-z0-9_.:-]+)\}\}', source_text) if k not in _xmap})
        if _miss:
            raise SystemExit(f'REFUSED: unresolved annex references {_miss} (anchors file {_xp})')
        source_text = re.sub(r'\{\{annex:([A-Za-z0-9_.:-]+)\}\}', lambda m: str(_xmap[m.group(1)]), source_text)
    _nm = re.search(r'<!--\s*meta:[^>]*?\bnav=(\d)', source_text)
    NAV = int(_nm.group(1)) if _nm else 0
    if NAV:
        _in_ledger = False
        for _l in source_text.split('\n'):
            _cells = [c.strip() for c in _l.strip().strip('|').split('|')] if _l.startswith('|') else None
            if not _cells:
                _in_ledger = False
                continue
            if dl.strip_bold(_cells[0]).strip().lower() == 'id':
                _in_ledger = True
                continue
            if _in_ledger:
                LEDGER_IDS.update(SOURCE_ID_RE.findall(dl.strip_bold(_cells[0])))
    refuse_if_unshippable(source_text, Path(SRC).resolve().parent)
    _parsed = dl.parse(source_text)
    band_positions = {b.open_line: b.position for b in _parsed.bands}
    # meta band=inline (on one briefing): on the paper ground a document that opens on its title may
    # carry its opening paragraph in a dark field at the top of page one, with the sections on paper beneath it. The
    # field is the synthesis field (inset, no label) and not the cover band, so nothing moves to the foot of page one
    # and the legend stays where the author put it. Absent, every shipped document renders as before.
    INLINE_BAND = (_parsed.meta.get('band') or '').strip().lower() == 'inline'
    COVER_BAND = any(b.position == 'cover' for b in _parsed.bands) and not INLINE_BAND   # the cover closes on the band; its foot carries the key
    KEY_TEXT = ''                      # on paper with a cover band: the legend, drawn as the cover's footer key at page end
    BACK_MATTER_DONE = False           # the divider is drawn once, before the first back-matter section
    GROUND = (_parsed.meta.get('ground') or 'white').lower()
    # meta brand=NAME: the masthead, the running heads, the footer and the PDF metadata carry NAME in
    # place of the house name. Absent, LATENT TRACE stands and every shipped document renders byte for
    # byte as before. The key exists for a document that wears the house form without the house name
    # (a vision or strategy piece that goes out unbranded); it changes the furniture
    # only, never a word of the body, so anything the prose names is the author's to scrub.
    BRAND_META = (_parsed.meta.get('brand') or '').strip()
    BRAND_UP = (BRAND_META or 'LATENT TRACE').upper()
    BRAND_AUTHOR = BRAND_META or 'Latent Trace'
    if BRAND_META:
        title_text = BRAND_META
    # meta cover=dark: page one is a charcoal field that closes on the black band, with no ivory
    # strip under it. The cover is orientation, the band is what is new, and the
    # first white a reader sees is the evidence on page two. Without a cover band (an annex, the maintainer,
    # 2026-09-17: "a similar first page color tone to the report, just including this info") the
    # charcoal page holds the masthead, the title, the dek, the stamp and the legend, and closes on
    # the legend with a gold hairline above it; the first section opens page two on paper.
    COVER_DARK = GROUND == 'paper' and (_parsed.meta.get('cover') or '').lower() in ('dark', 'black')
    # meta cover=black: the same cover, with page one on true black instead of charcoal, matching the
    # site's ground (the report on black, the annex on charcoal). The dark register's
    # tokens were set against black (DARK_BODY 12.1:1, DARK_MUTED 7.2:1), so nothing else changes.
    COVER_GROUND = black if (_parsed.meta.get('cover') or '').lower() == 'black' else CHARCOAL
    # the page the dark cover ends on, recorded by the CoverEnd mark as it is drawn. A band-less dark cover
    # in the owner's words can run past page one (one briefing, 2026-12-03: the dek's last three lines,
    # the tiles and the legend fell on page two in the dark register's pale ink on paper). main() reads this
    # after a build and builds again in the fit mode, so the cover is one black page.
    COVER_LAST = [1]
    COVER_PLAIN = COVER_DARK and not COVER_BAND      # the band-less dark cover
    if COVER_DARK:
        SD['title_display'].fontSize, SD['title_display'].leading = 34.0, 39.0
        SD['title_display'].spaceBefore, SD['title_display'].spaceAfter = 34, 6
        SD['title_sub'].fontSize, SD['title_sub'].leading = 15.6, 21.0
        SD['dek'].fontSize, SD['dek'].leading = 12.2, 18.4
        SD['dek'].textColor = HexColor('#DAD6CE')
        SD['dek'].spaceBefore = 14
        SD['dek'].rightIndent = 0.13 * AVAIL      # a reversed-out dek wants a measure it can be read at
        SD['title_sub'].textColor = HexColor('#D5D1C8')
        SD['title_sub'].spaceAfter = 2
    # the space under the title's second line when the cover's own text follows it with no dek: with it
    # the first paragraph's top sits about 17 pt under that line, as an italic dek's does (2 + 14 pt)
    TITLE_SUB_OPEN_AFTER = 14

    def dek_follows(k):
        """True when the first line after the title at line k that prints on a paper cover is the italic
        dek (the lockup line and comments print nothing there)."""
        for nl in lines[k + 1:]:
            s = nl.strip()
            if not s or s.startswith('<!--') or nl.startswith(_SUBTITLE_STARTS):
                continue
            return bool(dl.SUBTITLE_LINE.match(nl))
        return False
    if GROUND == 'paper':
        paper_scale()
    # meta dek=compact: a long cover dek in the owner's own words (the maintainer's cover for a partner briefing, 2026-11-08,
    # about 270 words in five paragraphs) sets a step smaller and to the full measure, so it stays on page one
    # instead of spilling its light ink onto page two's paper. Supplied text is verbatim, so the type gives way,
    # not the words. Absent, the reversed-out dek keeps its size and measure.
    DEK_COMPACT = COVER_DARK and (_parsed.meta.get('dek') or '').strip().lower() == 'compact'
    if DEK_COMPACT:
        SD['dek'].fontSize, SD['dek'].leading = 10.8, 14.8
        SD['dek'].rightIndent = 0
        SD['dek'].spaceBefore = 6
    FIT_TAIL = False       # true between the fit mode's early cover close and the legend that ends page two
    # meta toc_num=brass: the contents numbers take the brass of the chapter rails (#C9A227) instead of
    # the brass text token ("brass chapter numbers", the number on the
    # contents page reading as the same mark as the rail it points to). Absent, the token stands.
    if (_parsed.meta.get('toc_num') or '').strip().lower() == 'brass':
        S['toc_num'].textColor = BRASS
    # meta contents_note=TEXT: one small line under the contents, in the running-head face (the report whose
    # annexes and sources travel as a companion says so where a reader looks for them). Absent, nothing.
    CONTENTS_NOTE = (_parsed.meta.get('contents_note') or '').strip()
    # meta toc_letters=annex: an 'Annex A: Title' heading enters the contents as the letter in the number
    # column and the title beside it, the way a chapter's two digits do. Absent, the whole heading is the title.
    TOC_LETTERS = (_parsed.meta.get('toc_letters') or '').strip().lower() == 'annex'
    lines = source_text.split('\n')
    _SUBTITLE_STARTS = ('**Evidence memo prepared', '**Evidence report prepared', '**Prepared for', '**Companion to', '**Briefing')
    SUBTITLE_TEXT = next((l.strip().strip('*') for l in lines if l.startswith(_SUBTITLE_STARTS)), '')
    i = 0
    buf = []
    LAST_WAS_TABLE = False            # the flowable just emitted ended on a table's terminal rule


    def emit(flowable):
        global pending, LAST_WAS_TABLE
        if pending:
            group = pending + [flowable]
            prev = story[-1] if story else None
            if getattr(pending[0], '_subhead', False) and getattr(prev, '_short_open', False):
                story.pop()                       # the chapter's opening rides with its first subhead's block
                group = prev._content + group
            kt = KeepTogether(group)
            kt._short_open = short_open(pending, flowable)
            story.append(kt)
            pending = []
        else:
            story.append(flowable)
        LAST_WAS_TABLE = False
    def short_open(pending, flowable):
        """A chapter's opening group whose first paragraph runs two lines or fewer. When a subhead follows,
        that group is too small to anchor the chapter: KeepTogether held the rail and one sentence at the
        foot of a page while the subhead and its paragraph went overleaf (on chapter 02;
        the same fault reappeared at chapter 07 when the prose reflowed). emit() then keeps the opening
        with the subhead's block, so the chapter starts where its first section can."""
        if GROUND != 'paper' or not isinstance(flowable, Paragraph) or not any(getattr(f, '_chapter_rail', False) for f in pending):
            return False
        _, h = flowable.wrap(AVAIL, 10 ** 6)
        return h <= 2.5 * flowable.style.leading
    def cap(s):
        """A sentence that follows a stripped lead-in starts with a capital, whatever the source wrote."""
        return s[:1].upper() + s[1:] if s else s

    def noshort(t, n=3):
        """A subhead's last line carries at least n words: the last n are joined with non-breaking spaces,
        so a line that would end on the first of them breaks before them instead (the
        cover subhead's first line ran to 'around' and left 'both men' alone)."""
        words = t.split(' ')
        if len(words) <= n:
            return t
        return ' '.join(words[:-n]) + ' ' + '\xa0'.join(words[-n:])

    def nowidow(t):
        # no one-word last line: join the final two words with a non-breaking space
        if t.count(' ') >= 2:
            head, _, tail = t.rpartition(' ')
            t = head + ' ' + tail
        return t
    def flush(style=None):
        global buf, in_bullet, bullet_text, finding_num
        if buf and GROUND == 'paper' and finding_num is None and style is None:
            text = ' '.join(buf)
            if IN_REPORTING and not in_bullet:
                reporting_buf.append(text); buf = []; return
            if side_current:        # a paragraph or a bullet of a side column (What not to conclude takes bullets)
                side_bufs.setdefault(side_current, []).append(('bullet' if in_bullet else 'para', text))
                buf = []; in_bullet = False; bullet_text = '•'; return
            if not in_bullet and dl.STATUS_LEADIN.match(text):     # the status block, or a lone Why-it-matters line
                for fl in status_block(text, rule_above=not LAST_WAS_TABLE):
                    emit(fl)
                buf = []; return
        if buf:
            style = style or ('note' if in_notes else ('bullet' if in_bullet else 'body'))
            if style == 'body' and not HAS_CONTENTS and (_parsed.meta.get('lede') or '').strip().lower() == 'compact':
                style = 'body_lede'
            if finding_num is not None:
                emit(finding_row(finding_num, ' '.join(buf)))
            elif style == 'bullet':
                _t = inline(nowidow(' '.join(buf)))
                emit(Paragraph(_t, ragged(st('bullet'), _t), bulletText=bullet_text))
            else:
                _t = inline(nowidow(' '.join(buf)))
                emit(Paragraph(_t, ragged(st(style), _t)))
            buf = []
        in_bullet = False
        finding_num = None
        bullet_text = '\u2022'
    def flush_quote():
        global quote_buf
        if quote_buf:
            text = ' '.join(quote_buf); quote_buf = []
            if GROUND == 'paper' and in_findings:
                # the What-matters closer is the bottom line (the template critique, 2026-09-11): what the
                # record establishes and what remains, labelled as such on the field or on the pale callout
                lab = Paragraph('BOTTOM LINE', ParagraphStyle('bottom_line', parent=st('exlabel'), leftIndent=14, spaceAfter=3))
                emit(KeepTogether([lab, callout(text)]))
            else:
                emit(callout(text))
    def emit_reporting():
        """Reporting value on paper: SUPPORTED BY THE RECORD and REPORTING LEADS as two labelled columns
        (the intro sentence and the supported segment left; the leads and the open questions right).
        The handoff never says what a newsroom may publish: the record supports, the newsroom decides."""
        global reporting_buf
        if not reporting_buf:
            return
        text = ' '.join(reporting_buf); reporting_buf = []
        parts = REPORTING_LEADIN.split(text)
        if len(parts) < 5:
            emit(Paragraph(inline(nowidow(text)), S['body'])); return
        intro = parts[0].strip()
        segs = {}
        for lab, seg in zip(parts[1::2], parts[2::2]):
            key = 'now' if lab.lower().startswith(('established', 'supported', 'on the record')) else 'leads'
            segs.setdefault(key, []).append((lab, seg.strip()))
        cap = lambda seg: (seg[:1].upper() + seg[1:]) if seg else seg     # a segment stood after a colon; it opens a column now
        col1 = [inline(nowidow(' '.join(cap(x) for x in ([intro] if intro else []) + [s for _, s in segs.get('now', [])])))]
        leads = segs.get('leads', [])
        if len(leads) > 1:      # two or more segments on the right keep their lead-ins (Unresolved, To resolve) as bold words
            col2 = [f'<b>{esc(lab)}:</b> ' + inline(nowidow(cap(s))) for lab, s in leads]
        else:
            col2 = [inline(nowidow(cap(s))) for _, s in leads]
        def col(head, markups):
            return [Paragraph(head, S['colhead'])] + [Paragraph(m, S['side']) for m in markups]
        t = Table([[col(REPORTING_HEADS[0], col1), col(REPORTING_HEADS[1], col2)]], colWidths=[AVAIL * 0.5] * 2, hAlign='LEFT')
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LINEBEFORE', (1, 0), (1, 0), 0.4, HexColor('#B8B2A2')),
            ('LEFTPADDING', (0, 0), (0, 0), 0), ('LEFTPADDING', (1, 0), (1, 0), 14),
            ('RIGHTPADDING', (0, 0), (0, 0), 14), ('RIGHTPADDING', (1, 0), (1, 0), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        emit(t)
    def emit_side():
        """Landmines and Methodology on paper, side by side with a gold left rule each; one alone renders
        as a heading with its paragraphs."""
        global side_bufs, side_order, side_current, pending
        side_current = None
        if not side_order:
            return
        def col(name):
            out = [Paragraph(name.upper(), S['colhead'])]
            for kind, pg in side_bufs.get(name, []):
                if kind == 'bullet':
                    out.append(Paragraph(inline(nowidow(pg)), S['side_bullet'], bulletText='•'))
                else:
                    out.append(Paragraph(inline(nowidow(pg)), S['side']))
            return out
        cols = [col(name) for name in side_order]
        lead = DIVIDER_PENDING[:]; DIVIDER_PENDING[:] = []
        if len(cols) == 2:
            def side_table(cells):
                t = Table([[c or '' for c in cells]], colWidths=[AVAIL * 0.5] * 2, hAlign='LEFT')
                t.setStyle(TableStyle([
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LINEBEFORE', (0, 0), (0, 0), 1.6, BRASS), ('LINEBEFORE', (1, 0), (1, 0), 1.6, BRASS),
                    ('LEFTPADDING', (0, 0), (-1, -1), 12), ('RIGHTPADDING', (0, 0), (0, 0), 18), ('RIGHTPADDING', (1, 0), (1, 0), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ]))
                t.spaceBefore, t.spaceAfter = 16, 10
                return t

            def split_rows(first_space, first_gap):
                """The two columns cut at paragraph boundaries into rows that each fit their page: the
                first the space its page has left under the eyebrow, the rest a fresh frame. The columns
                are cut independently, so a row is two runs of continuous text. A continuation is never
                a sliver: while the last row would carry less than MIN_TAIL of a frame, the row before
                it gives up paragraphs until it does (bounded, one paragraph or more a pass)."""
                widths = [AVAIL * 0.5 - 30, AVAIL * 0.5 - 12]        # the cells less their paddings
                hs = [[_flow_h(f, w) for f in c] for c, w in zip(cols, widths)]
                pad = 2 + 4 + 4                                        # cell paddings and slack
                rest = FRAME_USABLE - 16 - pad                         # a fresh frame less a row's spaceBefore
                budgets = [first_space - (16 if first_gap is None else first_gap) - pad]

                def cut(budgets):
                    idx, rows = [0, 0], []
                    while idx[0] < len(cols[0]) or idx[1] < len(cols[1]):
                        budget = budgets[len(rows)] if len(rows) < len(budgets) else rest
                        cells, tall = [], 0.0
                        for k in (0, 1):
                            part, used = [], 0.0
                            while idx[k] < len(cols[k]) and (not part or used + hs[k][idx[k]] <= budget):
                                part.append(cols[k][idx[k]]); used += hs[k][idx[k]]; idx[k] += 1
                            cells.append(part); tall = max(tall, used)
                        rows.append((cells, tall))
                    return rows

                rows = cut(budgets)
                floor = MIN_TAIL * FRAME_USABLE
                for _ in range(6):
                    if len(rows) < 2 or rows[-1][1] >= floor:
                        break
                    n = len(rows) - 1                                  # a budget for every row but the last
                    budgets = (budgets + [rest] * n)[:n]
                    budgets[-1] = max(min(budgets[-1] - (floor - rows[-1][1]), rows[-2][1] - 0.5), floor)
                    rows = cut(budgets)
                tables = [side_table(cells) for cells, _ in rows]
                if first_gap is not None:
                    tables[0].spaceBefore = first_gap
                tables[0]._toc_texts = whole._toc_texts
                return tables

            whole = side_table(cols)
            whole._toc_texts = [n.capitalize() for n in side_order]
            if pending:
                story.append(KeepTogether(pending)); pending = []
            lead_top = back_matter_divider(cond=False, top=True) if lead else []
            story.append(BackMatterOpen(lead, lead_top, whole, split_rows))
        else:
            head = dashed_heading(side_order[0].upper(), st('h2'))
            head._toc_text = side_order[0].capitalize()
            if NAV:
                head._nav = (0, side_order[0].capitalize(), nav_key(side_order[0]))
            # The eyebrow, the heading and the first two paragraphs stay together; the rest flows. Kept whole,
            # a section taller than the space left jumped to a fresh page and stranded the one it left:
            # one briefing's page 15 held two list items, 14 percent of its frame.
            body = cols[0][1:]
            story.append(KeepTogether(lead + [head] + body[:2]))
            story.extend(body[2:])
        side_bufs, side_order = {}, []
    def close_cover_for_fit():
        """Fit mode only: close the band-less dark cover here, before the tiles or the adds strip, so page one
        is the title and the dek alone. Returns True when it closed the cover."""
        global IN_COVER
        if _FIT.get('close_after_dek') and COVER_PLAIN and IN_COVER:
            IN_COVER = False
            story.append(CoverEnd())
            story.append(PageBreak())
            return True
        return False

    class CoverEnd(Flowable):
        """Zero-height mark at the dark cover's close: records the page the cover ends on."""
        def wrap(self, availWidth, availHeight):
            return 0, 0

        def draw(self):
            COVER_LAST[0] = max(COVER_LAST[0], self.canv.getPageNumber())

    def close_plain_cover():
        """A band-less dark cover ends at the first section or chapter: the dark register stops there and
        page two opens on paper. Without this, a document whose first construct after the cover is a
        numbered chapter keeps the dark styles for its whole body, because CHAPTER_LINE is matched before
        the generic '## ' branch that used to close the cover (one source annex, the maintainer
        2026-09-21: "the text is gray and hard to read, whereas it should be black"; every page from two
        on was set in the dark register against the paper ground). Returns True when the cover closed."""
        global IN_COVER
        if COVER_PLAIN and IN_COVER and LOCKUP_DONE:
            IN_COVER = False
            story.append(CoverEnd())
            story.append(PageBreak())
            return True
        return False

    while i < len(lines):
        ln = lines[i].rstrip()
        m_meta = dl.META_LINE.match(ln)
        if quote_buf and not ln.startswith('>'):
            flush_quote()
        if dl.BAND_OPEN.match(ln):
            flush(); flush_quote(); emit_reporting(); emit_side()
            if pending:
                story.append(KeepTogether(pending)); pending = []
            band_stack.append(story); story = []; DARK = True; band_line = i + 1
        elif dl.BAND_CLOSE.match(ln):
            flush(); flush_quote()
            if pending:
                story.append(KeepTogether(pending)); pending = []
            inner = story; story = band_stack.pop(); DARK = False
            cover = band_positions.get(band_line) == 'cover' and not INLINE_BAND
            story.append(DarkField(inner, cover=cover, line=band_line))
            if cover:
                IN_COVER = False               # the cover ends on the band; page two is the evidence, on paper
                story.append(PageBreak())
        elif ln.startswith('# ') and ('LATENT TRACE' in ln or (BRAND_META and ln[2:].strip().upper() == BRAND_UP)):
            if GROUND == 'paper':
                story.extend(masthead_lockup()); LOCKUP_DONE = True
            else:
                story.append(Paragraph(esc(BRAND_UP).replace(' ', '&nbsp;'), st('masthead')))
                story.append(HRFlowable(width='100%', thickness=2.2, color=BRASS, spaceAfter=2))
                story.append(HRFlowable(width='100%', thickness=0.6, color=INK if DARK else black, spaceAfter=4))
        elif m_meta:
            flush(); meta.update(dl.parse_meta(m_meta.group(1)))
            if pending:
                story.append(KeepTogether(pending)); pending = []
            # `stamp=off` drops the strip (on a report whose lockup already carries the
            # date, the strip is a redundant dateline). Absent the key every document renders as before.
            if not (COVER_DARK and IN_COVER) and (meta.get('stamp') or '').strip().lower() not in ('off', 'no', 'none'):
                story.append(stamp_strip(meta))
        elif dl.TILES_MARK.match(ln):
            flush()
            FIT_TAIL = close_cover_for_fit() or FIT_TAIL
            tiles, j, _faults = dl.read_tiles_block(lines, i)
            if pending:
                story.append(KeepTogether(pending)); pending = []
            for fl in tile_band(tiles, FIELD_INNER if DARK else AVAIL):
                story.append(fl)
            i = j - 1
        elif dl.ADDS_MARK.match(ln):
            flush()
            FIT_TAIL = close_cover_for_fit() or FIT_TAIL
            adds, j, _faults = dl.read_adds_block(lines, i)
            if pending:
                story.append(KeepTogether(pending)); pending = []
            for fl in adds_band(adds, band_inner() if DARK else AVAIL, dl.ADDS_MARK.match(ln).group(1)):
                story.append(fl)
            i = j - 1
        elif dl.CONTENTS_MARK.match(ln):
            flush(); emit_reporting(); emit_side(); IN_REPORTING = False
            if pending:
                story.append(KeepTogether(pending)); pending = []
            HAS_CONTENTS = True
            story.extend(contents_block(sum(1 for n in _parsed.h2_lines if n > i + 1)))
        elif dl.PAGEBREAK_MARK.match(ln):
            # the author's page break: what follows opens a page of its own. Without the
            # mark nothing changes, so every shipped document renders as before.
            flush(); flush_quote(); emit_reporting(); emit_side()
            if pending:
                story.append(KeepTogether(pending)); pending = []
            story.append(AuthorBreak())
        elif dl.EXHIBIT_MARK.match(ln) or dl.EXHIBIT_IMAGE.match(ln):
            flush()
            ex, j = dl.read_exhibit_block(lines, i)
            block = exhibit_block(ex, Path(SRC).resolve().parent, AVAIL)
            k = j
            while k < len(lines) and not lines[k].strip():
                k += 1
            if k < len(lines) and dl.STATUS_LEADIN.match(lines[k]):
                # the interpretation paragraph rides with its exhibit (the maintainer's rule 9: primary evidence stays
                # close to the claim it supports), so the pair never splits across a page; on paper it is
                # the status block
                para = []
                while k < len(lines) and lines[k].strip():
                    para.append(lines[k].rstrip()); k += 1
                tail = (status_block(' '.join(para), rule_above=False) if GROUND == 'paper'
                        else [Paragraph(inline(nowidow(' '.join(para))), st('body'))])
                block = KeepTogether(list(block._content) + tail)
                j = k
            emit(block)
            i = j - 1
        elif dl.IMAGE_LINE.match(ln):
            flush()
            fig, j = dl.read_figure_block(lines, i)
            emit(figure_block(fig, Path(SRC).resolve().parent, AVAIL))
            i = j - 1
        elif ln.startswith('## ') and not title_done:
            flush(); title_done = True; title_text = ln[3:].strip()
            if GROUND == 'paper':
                head, sep, rest = title_text.partition(': ')
                if COVER_DARK and sep:
                    # the name, then what is in the envelope a step under it: a long descriptive second
                    # line set at headline size becomes the headline
                    sub = st('title_sub')
                    if not dek_follows(i):
                        # the cover's own text follows with no italic dek between: the second line keeps
                        # the air a dek would have opened, or it sits 5 pt above the first paragraph
                        # (on one briefing: "subheading on page 1 is very cramped")
                        sub = ParagraphStyle('title_sub_open', parent=sub, spaceAfter=TITLE_SUB_OPEN_AFTER)
                    pending = [Paragraph(esc(head), st('title_display')),
                               Paragraph(esc(noshort(rest)), sub)]
                else:
                    markup = f'{esc(head)}:<br/>{esc(rest)}' if sep else esc(title_text)
                    pending = [Paragraph(markup, st('title_display'))]
            else:
                pending = [Paragraph(esc(ln[3:]), st('title'))]
        elif GROUND == 'paper' and title_done and not meta and dl.SUBTITLE_LINE.match(ln) and not DARK:
            flush()                                   # the dek: an italic line between the title and the meta line
            if pending:
                story.append(KeepTogether(pending)); pending = []
            COVER_WORDS['dek'] = len(dl.SUBTITLE_LINE.match(ln).group(1).split())
            story.append(Paragraph(inline(nowidow(dl.SUBTITLE_LINE.match(ln).group(1))), st('dek')))
        elif dl.CHAPTER_LINE.match(ln):
            flush(); emit_reporting(); emit_side(); in_notes = False; in_findings = False; IN_REPORTING = False
            close_plain_cover()
            ch = dl.CHAPTER_LINE.match(ln)
            q = esc(ch.group(2)) if GROUND == 'paper' else esc(ch.group(2)).upper()   # sentence case on paper: a question is read, not scanned
            # a claim heading directly under the chapter line carries the chapter's weight; without one the
            # rail itself is the head and sets at title size
            nxt = next((l.strip() for l in lines[i + 1:] if l.strip() and not dl.QUESTION_MARK.match(l)), '')
            rail = Paragraph(f'<font color="#C9A227">{ch.group(1)}</font>&nbsp;&nbsp;&nbsp;{q}',
                             st('rail' if nxt.startswith('### ') else 'rail_head'))
            rail._chapter_rail = True
            if HAS_CONTENTS:
                rail._toc_text = f'{ch.group(1)}  {ch.group(2) if GROUND == "paper" else ch.group(2).upper()}'
                rail._running = f'{ch.group(1)} \u00b7 {ch.group(2).upper()}'
            if NAV:
                rail._nav = (0, f'{ch.group(1)} {ch.group(2)}', nav_key(f'{ch.group(1)} x', 'ch'))
            rule = HRFlowable(width='100%', thickness=0.4 if GROUND == 'paper' else 0.6,
                              color=HexColor('#B8B2A2') if GROUND == 'paper' else black, spaceBefore=14, spaceAfter=0)
            pending = [rule, rail]        # at a body page's top the rule gives way to the running head's (HRFlowable)
            if GROUND != 'paper':      # the legacy white render keeps its hairline under the rail (and its flow)
                pending.append(HRFlowable(width='100%', thickness=0.35, color=HexColor('#CCCCCC'), spaceAfter=4))
        elif ln.startswith('### '):
            flush()
            # a claim heading rides a chapter's rail; under What matters every section is one of the answers
            # page's peers, so the first takes the subsection style too, whatever the '##' head left pending
            # (one briefing set its first answer as a chapter claim)
            style = 'claim' if pending and not in_findings else 'h3'
            head = Paragraph(esc(nowidow(ln[4:])), st(style))                   # a heading never ends on one word either
            head._subhead = style == 'h3'
            if NAV:
                head._nav = (1, ln[4:].strip(), nav_key(ln[4:].strip()))
                if NAV >= 2 and HAS_CONTENTS:
                    head._toc_text, head._toc_level = ln[4:].strip(), 1
            pending = pending + [head]
            if not (style == 'claim' and GROUND == 'paper'):      # on paper a claim heading rides the chapter rule alone
                pending.append(HRFlowable(width=1.1 * inch, thickness=1.4, color=BRASS, spaceAfter=6, hAlign='LEFT'))
        elif ln.startswith('## '):
            flush(); emit_reporting(); in_notes = (ln[3:].strip() == 'Notes')
            close_plain_cover()                                  # no legend line: the cover ends at the first section
            name = dl.strip_bold(ln[3:]).strip()
            in_findings = bool(dl.WHAT_MATTERS_H2.match(name))
            IN_REPORTING = bool(re.match(r'reporting value', name, re.I))
            if GROUND == 'paper' and is_back_matter(name) and not BACK_MATTER_DONE:
                # the turn from analysis to documentation, drawn once before the first back-matter section
                if pending:
                    story.append(KeepTogether(pending)); pending = []
                if is_side(name):
                    DIVIDER_PENDING[:] = back_matter_divider(cond=False)   # emit_side lays it with its row
                else:
                    # after an author's page break the divider opens the page, so it takes the page-top form
                    story.extend(back_matter_divider(top=bool(story) and isinstance(story[-1], AuthorBreak)))
                BACK_MATTER_DONE = True
            if GROUND == 'paper' and is_side(name):
                if side_order and name.lower() in side_order:
                    emit_side()
                side_current = name.lower(); side_order.append(side_current)
                if pending:
                    story.append(KeepTogether(pending)); pending = []
            else:
                emit_side()
                if GROUND == 'paper':
                    head = dashed_heading(name.upper(), st('h2'))
                else:
                    head = Paragraph(esc(ln[3:]).upper(), st('h2'))
                if HAS_CONTENTS:
                    head._toc_text = name if GROUND == 'paper' else name.upper()
                    head._running = name.upper()
                if NAV:
                    head._nav = (0, name, nav_key(name))
                pending = [head] if GROUND == 'paper' else [head, HRFlowable(width=1.1 * inch, thickness=1.4, color=BRASS, spaceAfter=6, hAlign='LEFT')]
        elif ln.startswith(_SUBTITLE_STARTS):
            flush()
            if GROUND != 'paper':      # on paper the lockup carries the document class
                story.append(Paragraph(inline(ln).replace('<b>', '').replace('</b>', ''), st('subtitle')))
        elif dl.VERBATIM_OPEN.match(ln) or dl.VERBATIM_CLOSE.match(ln):
            # the owner's verbatim block: a block boundary for the lints, nothing on the page
            flush(); flush_quote()
        elif dl.QUESTION_MARK.match(ln):
            # the q mark under a front section's heading: which of the
            # partner's questions the section answers, read by the frame gate; nothing on the page
            pass
        elif ln.startswith('<!-- widths:') and ln.endswith('-->'):
            try:
                width_hint = [float(x) for x in ln[len('<!-- widths:'):-len('-->')].strip().split(',')]
            except ValueError:
                width_hint = None
        elif ln.startswith('|'):
            flush()
            tbl_rows, j = dl.read_table_rows(lines, i)
            i = j - 1
            if tbl_rows:
                t = build_table(tbl_rows, AVAIL, fracs=width_hint)
                width_hint = None
                # A heading stays with its table. A short table is kept whole with the
                # heading; a tall one would be pushed to a fresh page by KeepTogether
                # (leaving a near-empty page behind), so it instead gets a conditional
                # page break that guarantees room for the heading, the header row and
                # the first rows, then splits normally across pages.
                _, tbl_h = t.wrap(AVAIL, 10000)
                if pending and tbl_h <= 0.45 * FRAME_H:
                    story.append(KeepTogether(pending + [Spacer(1, 3), t]))
                    pending = []
                else:
                    if pending:
                        story.append(CondPageBreak(1.7 * inch))
                        story.extend(pending)
                        pending = []
                    story.append(Spacer(1, 3)); story.append(t)
                story.append(Spacer(1, 7))
                LAST_WAS_TABLE = True
        elif ln.strip() == '---':
            flush(); story.append(Spacer(1, 2))
        elif ln.startswith('Source labels used') or (GROUND == 'paper' and _parsed.legend_line == i + 1):
            buf.append(ln);
            while i + 1 < len(lines) and lines[i+1].strip() and not lines[i+1].startswith('#') and lines[i+1].strip() != '---':
                i += 1; buf.append(lines[i].rstrip())
            if GROUND == 'paper' and COVER_BAND and not COVER_DARK and not KEY_TEXT:
                # the legend is the cover's footer key (the template critique, 2026-09-11): page two opens
                # on What matters, and the label mechanics never compete with the findings
                KEY_TEXT = ' '.join(buf); buf = []
            elif _FIT.get('close_after_dek') and COVER_PLAIN and IN_COVER:
                # fit mode, and the legend is what follows the cover's text: the cover closes before it, and
                # the legend opens page two on paper with the body directly under it. A page holding the
                # legend alone is a wasted page ("this page is worthless; get rid of it").
                close_cover_for_fit()
                flush('legend')
            elif COVER_PLAIN and IN_COVER:
                # the band-less dark cover closes on the legend: a gold hairline, the legend in the dark
                # register, then page two on paper
                story.append(HRFlowable(width='100%', thickness=0.9, color=BRASS, spaceBefore=16, spaceAfter=10))
                flush('legend')
                IN_COVER = False
                story.append(CoverEnd())
                story.append(PageBreak())
            elif FIT_TAIL:
                # fit mode: the legend closes page two on paper, and the body opens page three as before
                story.append(HRFlowable(width='100%', thickness=0.6, color=HexColor('#B8B2A2'), spaceBefore=16, spaceAfter=10))
                flush('legend')
                FIT_TAIL = False
                story.append(PageBreak())
            elif side_current:
                # a legend carried in the back matter belongs to its side column, not beside it
                side_bufs.setdefault(side_current, []).append(('para', ' '.join(buf))); buf = []
            else:
                flush('legend')
        elif ln.startswith('- '):
            flush()
            in_bullet = True
            buf.append(ln[2:])
        elif NUMBERED_ITEM.match(ln):
            # a numbered action item is its own paragraph, set like a bullet with its number;
            # inside '## What matters' it is a finding row (the numeral large, the proposition bold)
            flush()
            num, rest = ln.split('. ', 1)
            if in_findings:
                finding_num = num
            else:
                in_bullet = True
                bullet_text = num + '.'
            buf.append(rest)
        elif ln.startswith('>'):
            flush()
            quote_buf.append(ln[1:].strip())
        elif not ln.strip():
            flush()
        else:
            buf.append(ln)
        i += 1
    flush()
    flush_quote()
    emit_reporting()
    emit_side()
    if band_stack:
        sys.stderr.write('lt_doc_pdf: a dark band never closed\n')
        sys.exit(2)

    if DOC_LABEL is None:
        DOC_LABEL = (meta.get('label') or 'EVIDENCE MEMO').upper()
        if meta.get('number'):
            DOC_LABEL += ' ' + meta['number']
    if DOC_DATE is None:
        DOC_DATE = dl.format_date(meta['published']).upper() if meta.get('published') else 'AUGUST 19, 2026'
    FOOTER_SEP = '  ·  '
    FOOTER_FIELDS = [BRAND_UP, DOC_LABEL, DOC_DATE]
    if meta.get('asof'):
        FOOTER_FIELDS = [BRAND_UP, DOC_LABEL, f'{stamp_verb(meta)} {DOC_DATE}',
                         f'RECORD CURRENT THROUGH {dl.format_date(meta["asof"]).upper()}']
        if meta.get('version'):
            FOOTER_FIELDS.append(f'v{meta["version"]}')
    FOOTER = FOOTER_SEP.join(FOOTER_FIELDS)
    FOOTER_PT = 7.2

    def footer_fitted(canvas, page_no):
        """The white footer drops its trailing fields until it clears the page-number column. The full
        field set is wider than the measure once a document carries brand, label, published, as-of and
        version: on the one-page summary it ran to x=549 while 'PAGE 1' starts at x=525, and the two
        strings overprinted (on the white mockup: the footer piled up at the right
        edge). Fields drop from the end, so the brand and the label survive and the version goes first."""
        gutter = 0.9 * inch
        room = (letter[0] - gutter) - canvas.stringWidth(f'PAGE {page_no}', 'Chakra', FOOTER_PT) - 14 - gutter
        fields = list(FOOTER_FIELDS)
        while len(fields) > 1 and canvas.stringWidth(FOOTER_SEP.join(fields), 'Chakra', FOOTER_PT) > room:
            fields.pop()
        return FOOTER_SEP.join(fields)

    SERIES_UP = (meta.get('series') or DOC_LABEL).upper()
    LABEL_UP = (meta.get('label') or 'BRIEFING').upper()
    TAGLINE = (meta.get('tagline') or '').strip()

    def on_page(canvas, doc):
        canvas.saveState()
        if GROUND == 'paper':
            canvas.setFillColor(COVER_GROUND if (COVER_DARK and doc.page == 1) else PAPER)
            canvas.rect(0, 0, letter[0], letter[1], stroke=0, fill=1)
            canvas.restoreState()
            return                      # the paper furniture is drawn at page end (on_page_end), after the body
        canvas.setFont('Chakra', FOOTER_PT)
        canvas.setFillColor(HexColor('#555555'))
        canvas.drawString(0.9 * inch, 0.55 * inch, footer_fitted(canvas, doc.page))
        canvas.drawRightString(letter[0] - 0.9 * inch, 0.55 * inch, f'PAGE {doc.page}')
        canvas.setStrokeColor(BRASS); canvas.setLineWidth(0.7)
        canvas.line(0.9 * inch, 0.72 * inch, letter[0] - 0.9 * inch, 0.72 * inch)
        canvas.restoreState()

    def on_page_end(canvas, doc):
        """The running header: the current chapter, top right, on every page after the first, only
        when the document carries a contents page (the two 'find your place' devices arrive together).
        On paper: the mockup's quiet furniture, drawn after the body so the page number is the last
        line of the page's text layer: LATENT TRACE and 'SERIES · LABEL · NN' with a hairline on every
        page after the first; the footer 'LATENT TRACE · SERIES' with the bare number at the right, and
        on the cover a short gold rule with the tagline in its place."""
        if GROUND == 'paper':
            n = f'{doc.page:02d}'
            lm, rm = LEFT_MARGIN, letter[0] - LEFT_MARGIN
            top_y, foot_y = letter[1] - 0.5 * inch, 0.55 * inch
            canvas.saveState()
            if doc.page >= 2:
                canvas.setFont('Chakra-Bold', 8.0); canvas.setFillColor(HexColor('#333333'))
                canvas.drawString(lm, top_y, BRAND_UP)
                canvas.setFont('Chakra', 7.8); canvas.setFillColor(HexColor('#555555'))
                canvas.drawRightString(rm, top_y, f'{SERIES_UP}  \u00b7  {LABEL_UP}  \u00b7  {n}')
                canvas.setStrokeColor(HexColor('#B8B2A2')); canvas.setLineWidth(0.4)
                canvas.line(lm, top_y - 5, rm, top_y - 5)
                canvas.setFont('Chakra', 7.4); canvas.setFillColor(HexColor('#555555'))
                canvas.drawString(lm, foot_y, f'{BRAND_UP}  \u00b7  {SERIES_UP}')
            elif COVER_DARK:
                # no colophon, no tagline rule, no ivory strip: the band runs to the page edge and the
                # number sits inside it. Everything else the cover said is on page two.
                canvas.setFont('Chakra', 7.4); canvas.setFillColor(DARK_MUTED)
                canvas.drawRightString(rm, foot_y, n)
                canvas.restoreState()
                return
            else:
                if KEY_TEXT:
                    # the cover's colophon: the legend as one quiet line above the tagline, drawn before
                    # the page number so the number stays the page's last line. No eyebrow and no rule
                    # under a foot-set band the old HOW TO READ block read as a second
                    # ivory field, and the label mechanics were competing with the findings before the
                    # reader met one. It stays on the cover only because the legend precedes the first
                    # chip and the findings wear chips; the reading note itself lives in Methodology.
                    p = Paragraph(inline(KEY_TEXT), S['key'])
                    p.wrapOn(canvas, rm - lm, 200)
                    p.drawOn(canvas, lm, KEY_FOOT_Y)       # the band rises to clear it (DarkField._key_lift)
                if TAGLINE:
                    canvas.setStrokeColor(BRASS); canvas.setLineWidth(1.2)
                    canvas.line(lm, foot_y + 2.6, lm + 30, foot_y + 2.6)
                    canvas.setFont('Chakra', 7.4); canvas.setFillColor(HexColor('#444444'))
                    canvas.drawString(lm + 40, foot_y, TAGLINE.upper())
            canvas.setFont('Chakra', 7.8); canvas.setFillColor(HexColor('#333333'))
            canvas.drawRightString(rm, foot_y, n)
            canvas.restoreState()
            return
        if not HAS_CONTENTS or doc.page < 2 or not getattr(doc, 'current_chapter', ''):
            return
        canvas.saveState()
        canvas.setFont('Chakra', 7.2)
        canvas.setFillColor(HexColor('#555555'))
        canvas.drawRightString(letter[0] - 0.9 * inch, letter[1] - 0.5 * inch, doc.current_chapter)
        canvas.restoreState()

    doc = LTDocTemplate(OUT, pagesize=letter, leftMargin=0.9 * inch, rightMargin=0.9 * inch, topMargin=0.75 * inch, bottomMargin=0.95 * inch,
                        title=title_text, author=BRAND_AUTHOR)
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id='f')
    doc.addPageTemplates([PageTemplate(id='p', frames=frame, onPage=on_page, onPageEnd=on_page_end)])
    if HAS_CONTENTS:
        doc.multiBuild(story)     # the contents page needs the page numbers of the pass before
    else:
        doc.build(story)
    print('written', OUT, os.path.getsize(OUT), 'bytes')
    if NAV:
        import json as _json
        _ap = Path(OUT).with_suffix('.anchors.json')
        _ap.write_text(_json.dumps(ANCHOR_PAGES, indent=1, sort_keys=True), encoding='utf-8')
        print('anchors', _ap, len(ANCHOR_PAGES))

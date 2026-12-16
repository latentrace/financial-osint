"""Deterministic templated renderer: claim rows -> content.md.

Emits the dossier skill's line-syntax (frontmatter; # Title; methodology lead-in;
## EXECUTIVE SUMMARY with the central-tension black box + Key-confirmed-findings
BLUF; ## N. SECTION bodies). v1 phrasing is one templated sentence per canon claim
row (chip prefix from tier - NO model in the phrasing loop, byte-golden-testable).

An earlier job codifies the structure Cowork hand-built in an earlier dossier:
  * Executive Summary (BLUF narrative + > black box + Key-confirmed-findings) - the
    synthesis PROSE comes from a committed sidecar (wt.dossier.synthesis), never
    invented; the cover lead-in, the exec narrative, and the black box are link-free.
  * the chip OPENS every claim line (no trailing / mid-line chip);
  * no _italic_ / *italic* - only **bold**;
  * per-line dates (edge startDate) + each section sorted recent->oldest;
  * the donations rendered as a Date|Recipient|Amount|Note table;
  * user-friendly name-only treatment (no "(unresolved ...)" marker - the ER signal
    lives on the claim row's [UNRESOLVED_ID] flag);
  * inline source hyperlinks (RDP style) on the minimal identifying span, in the
    Key-confirmed-findings bullets and the body sections - NOT the cover / exec
    narrative / black box (those stay clean, link-free prose).
The synthesis sidecar supplies prose only; all structure, counts, dates, the table,
chips, and the hyperlink targets are generated from canon.
"""
from __future__ import annotations

import re

from wt.dossier import claims, classify, counts
from wt.dossier.loader import Subgraph, split_ids
from wt.dossier.synthesis import Synthesis

SECTION_CAP = 12          # max claims rendered per section (full sheet keeps all)
CLUSTER_CAP = 24          # max spine edges rendered in the Core-issue cluster
LITIGATION_CAP = 24       # max litigation dockets rendered (recorded-disposition first)
POWERMAP_CAP = 8          # max ranked power-map edges rendered (long tail -> claim sheet)

_TIER_RANK = {"ground_truth": 3, "corroborated": 2, "tentative": 1, "lead": 0}
# Source-type chip vocabulary; Do Not Publish is the legal-hold override.
_CHIP_WORDS = {"Primary", "Secondary", "Inferred", "Do Not Publish"}

# A bolded link anchor (**[anchor](url)**) renders as plain text in the docx builder,
# so the projector stops bolding anchors (design spec 2026-06-17 s4): emit the anchor
# unbolded as a true hyperlink. Matches only a fully bold-wrapped markdown link.
_BOLD_LINK_RE = re.compile(r"\*\*(\[[^\]]+\]\([^)]+\))\*\*")


def _unbold_links(md: str) -> str:
    """Strip the bold wrapper around any link anchor so it renders as a real
    hyperlink (no `**[x](url)**`). The link-validation checker guards against
    regressions; this is the fix."""
    return _BOLD_LINK_RE.sub(r"\1", md)

# doc_type -> the record-system family named in the methodology lead-in.
_DOC_FAMILY = {
    "official_filing": "official filings and records",
    "official_record": "official filings and records",
    "official_document": "official filings and records",
    "primary_document": "official filings and records",
    "disclosure_document": "official filings and records",
    "corporate_disclosure": "official filings and records",
    "sec_filing": "SEC and EDGAR filings",
    "sec_submissions": "SEC and EDGAR filings",
    "edgar_bulk": "SEC and EDGAR filings",
    "edgar_formd": "SEC and EDGAR filings",
    "edgar_submissions": "SEC and EDGAR filings",
    "form_adv": "SEC and EDGAR filings",
    "fec_schedule_a": "campaign-finance filings",
    "campaign_finance_filing": "campaign-finance filings",
    "nonprofit_990": "IRS and ethics filings",
    "ethics_filing": "IRS and ethics filings",
    "litigation": "court records",
    "court_ruling": "court records",
    "court_opinion": "court records",
    "congressional": "government and congressional records",
    "congressional_record": "government and congressional records",
    "sasc_testimony": "government and congressional records",
    "executive_order": "government and congressional records",
    "government_record": "government and congressional records",
    "state_government": "government and congressional records",
    "regulatory": "government and congressional records",
    "usaspending_award": "government and congressional records",
    "fara_registrant": "FARA registrations",
    "fara_foreign_principal": "FARA registrations",
    "gleif_lei": "the GLEIF LEI registry",
}


def _methodology(sg: Subgraph, syn: Synthesis | None) -> str:
    if syn and syn.methodology:
        return syn.methodology          # sidecar override (link-free); must lead "This document synthesizes"
    fams = sorted({_DOC_FAMILY[d["doc_type"]] for d in sg.documents.values()
                   if d.get("doc_type") in _DOC_FAMILY})
    systems = ", ".join(fams) if fams else "the canonical record"
    return (
        f"This document synthesizes {systems}. Each claim is labeled by the kind of "
        "source it rests on: **Primary** (an original record we hold, such as a court "
        "opinion, a securities or ethics filing, or a contracting record), **Secondary** (an "
        "account reporting on such a record, such as journalism or oversight-group "
        "analysis), or **Inferred** (a derivation not yet tied to a direct source). "
        "These labels describe which source a fact rests on, not whether we vouch for "
        "its truth; a claim labeled Inferred is flagged for sourcing, not asserted as "
        "established."
    )


def _frontmatter(sg: Subgraph, compiled: str, syn: Synthesis | None) -> str:
    name = sg.subject["name"]
    descriptor = (syn.descriptor if syn and syn.descriptor else
                  "A power map of holdings, positions, donations, appointments, "
                  "and documented relationships, drawn one-way from the canonical record.")
    return "\n".join([
        "---",
        f"subject: {name}",
        f"compiled: {compiled}",
        "author: Compiled with the toolkit's dossier projector.",
        f"descriptor: {descriptor}",
        "toc: false",
        "---",
    ])


# --- inline-hyperlink helpers --------------------------------------------------

def _edge_index(sg: Subgraph) -> dict:
    idx = {}
    for e in sg.core_edges:
        idx[e["edge_id"]] = e
    for e in sg.leaf_edges:
        idx[e["edge_id"]] = e
    return idx


def _block_url(block: dict, sg: Subgraph) -> str:
    """URL for a synthesis block, resolved against the FULL subgraph doc map (anchor +
    spine + litigation overlay) so a source_id citing a spine/overlay doc still links."""
    return classify.block_url(block, sg.all_documents())


def _render_prose(block, sg: Subgraph) -> str:
    """A synthesis prose line (lead-in): text with an optional inline link on its
    minimal span. NO chip (a section intro is prose, not a discrete claim - so it is
    not captured by the claim-tracing extraction)."""
    if isinstance(block, str):
        return block
    return classify.link_span(block.get("text", ""), block.get("anchor", ""),
                              _block_url(block, sg))


def _render_bullet(block, sg: Subgraph) -> str:
    """A synthesis bullet: '- [[Chip]] text' (chip opens the bullet) with an optional
    inline link. A '- ' bullet is never captured as a canon claim by the gate."""
    text = classify.link_span(block.get("text", ""), block.get("anchor", ""),
                              _block_url(block, sg))
    chip = (block.get("chip") or "").strip()
    if chip:
        return f"- [[{chip}]] {text}"
    return f"- {text}"


def _key_findings(syn: Synthesis, sg: Subgraph) -> list:
    lines = ["**Key confirmed findings:**"]
    for kf in syn.key_findings:
        text = classify.link_span(kf.get("text", ""), kf.get("anchor", ""),
                                  _block_url(kf, sg))
        lines.append(f"- {text}")
    return lines


def _section_rows(rows, claim_type, edge_idx):
    """Section claim rows, sorted recent->oldest by the edge startDate (dated first,
    date desc), then tier desc, then edge_id. Capped."""
    sel = [r for r in rows if r["claim_type"] == claim_type]

    def _key(r):
        e = edge_idx.get(r["edge_ids"], {})
        dk = classify.parse_date_key(e.get("startDate"))
        date_rank = tuple(-x for x in (dk or (0, 0, 0)))
        return (dk is None, date_rank, -_TIER_RANK.get(r["tier"], 0), r["edge_ids"])

    sel.sort(key=_key)
    return sel[:SECTION_CAP]


def _render_claim_line(r, sg: Subgraph, edge_idx) -> str:
    """A canon claim line: '[[Chip]] {statement}' with the chip opening the line, an
    inline source link on the minimal identifying span (the neighbour entity name, or
    the verb phrase), and a trailing per-line date stamp when the edge carries one."""
    e = edge_idx.get(r["edge_ids"], {})
    stmt = r["statement"]
    sids = split_ids(r["source_ids"])
    url = classify.resolve_url(sids, sg.documents, e.get("notes", ""))
    if url:
        # minimal span: the non-anchor neighbour's display name, else the verb phrase.
        a, _, b = r["node_ids"].partition(";")
        neigh = b if a == sg.anchor else a
        anchor = sg.display_name(neigh)
        if anchor and anchor in stmt:
            stmt = classify.link_span(stmt, anchor, url)
        else:
            phrase, _f = classify.verb_phrase(e.get("relationship_canonical", ""))
            stmt = classify.link_span(stmt, phrase, url)
    line = f"{r['chip']} {stmt}"
    dd = classify.display_date(e.get("startDate"))
    if dd:
        line += f" - {dd}"
    return line


def _powermap_lines(rows, sg: Subgraph, edge_idx) -> list:
    """The Power-map section body, RANKED by significance: publishable relationship edges, excluding litigation-event neighbours (those
    render in the litigation rollup, so a personal-litigation DEFENDANT edge does not
    double-render). Each rendered edge leads with a one-line, canon-derived "why you
    are looking at this"; the long tail points to the claim sheet (the appendix).

    The chipped claim line is the unchanged canon statement (still traces, fidelity
    #2); the "Why this edge:" note is canon-derived section metadata (it does not open
    '[[' / '- ' / '> ', so it is never captured as a claim or an overlay line)."""
    cands = []
    for r in rows:
        if r["claim_type"] != classify.RELATIONSHIP or not claims.renders_as_claim(r):
            continue
        a, _, b = r["node_ids"].partition(";")
        neigh = b if a == sg.anchor else a
        nn = sg.nodes.get(neigh, {})
        if classify.is_powermap_event(nn):       # litigation event -> rollup, not power map
            continue
        e = edge_idx.get(r["edge_ids"], {})
        verb = e.get("relationship_canonical", "")
        dk = classify.parse_date_key(e.get("startDate"))
        date_rank = tuple(-x for x in (dk or (0, 0, 0)))
        cands.append((-classify.powermap_rank(verb, nn), dk is None, date_rank,
                      r["edge_ids"], r, e, nn, verb))
    cands.sort(key=lambda c: c[:4])
    out = []
    for _rank, _undated, _dr, _eid, r, _e, nn, verb in cands[:POWERMAP_CAP]:
        out.append(_render_claim_line(r, sg, edge_idx))
        out.append(f"Why this edge: {classify.powermap_reason(verb, nn)}")
    if len(cands) > POWERMAP_CAP:
        out.append(f"+{len(cands) - POWERMAP_CAP} more power-map edges in the claim "
                   "sheet (the appendix).")
    return out


def _cluster_section(sg: Subgraph) -> list:
    """The 'Core issue / Key cluster' section: sourced 2-hop mission chains. Each line
    is a single canon edge in its recorded direction, chip-FIRST (no trailing chip),
    carrying its source ids; OWNS/CONTROLS edges flag a polarity check."""
    spine = claims.spine_claim_rows(sg)
    if not spine:
        return []
    blocks = [
        "## Core issue - Key cluster",
        "Sourced multi-hop chains from the subject through a portfolio entity to a "
        "mission-relevant target (a named public body, foreign government / "
        "sovereign-wealth, or foreign principal). Each line is a single canon edge in "
        "its recorded direction.",
    ]
    for r in spine[:CLUSTER_CAP]:
        if not claims.renders_as_claim(r):   # publishable allowlist; unknown tiers fail closed
            continue
        src = "; ".join(r["source_ids"]) if r["source_ids"] else "NONE"
        extra = f"; {r['polarity']}" if r["polarity"] else ""
        blocks.append(f"- {r['chip']} {r['statement']} (src: {src}{extra})")
    if len(spine) > CLUSTER_CAP:
        blocks.append(f"+{len(spine) - CLUSTER_CAP} more spine edges in the claim sheet.")
    return blocks


def _litigation_line(r) -> str:
    """One litigation docket bullet: chip-FIRST '- ' carrying its source_id + role +
    disposition (shared by the firm-level and personal layers)."""
    src = "; ".join(r["source_ids"]) if r["source_ids"] else "NONE"
    dispo = f"; {r['disposition']}" if r["disposition"] else ""
    return f"- {r['chip']} {r['case']} (src: {src}; {r['role']}{dispo})"


def _litigation_block(sg: Subgraph, sec: dict | None = None) -> list:
    """The litigation sub-section inside ADVERSE RECORDS. Each docket is a
    chip-FIRST '- ' bullet carrying its CL:<docket> source_id + role + disposition;
    recorded-disposition cases sort first. The PERSONAL layer (P5) - matters naming
    the subject individually - renders as a labeled sub-block below the firm-level
    dockets; its so-what is supplied by the synthesis sidecar (court.litigation_so_what),
    that personal exposure not being derivable from the firm-level template."""
    sec = sec or {}
    lit = claims.litigation_rows(sg)
    personal = claims.personal_litigation_rows(sg)
    if not lit and not personal:
        return []
    s = counts.litigation_summary(sg)
    # Rollup, not an enumeration: the stat line (count,
    # dispositions, how many for the defense) + the personal cases in detail + a
    # patterns line. The 78-case docket list is dropped; the full set lives in the
    # litigation overlay and the claim sheet.
    blocks = ([f"### Litigation (via {s.via})",
               counts.format_litigation_count_line(s)] if lit else ["### Litigation"])
    personal = [r for r in personal if claims.renders_as_claim(r)]
    if personal:
        blocks.append(f"**Personally named:** the record names {sg.subject['name']} "
                      f"individually as a party in {len(personal)} matter(s):")
        blocks += [_litigation_line(r) for r in personal]
    if lit:                 # the firm-level rollup says nothing where no firm-level case exists
        blocks.append(counts.format_litigation_patterns_line(s))
        blocks.append(counts.format_litigation_sowhat_line(
            s, sec.get("litigation_so_what", "")))
    return blocks


def _source_coverage_block(sg: Subgraph, rows, n: int) -> list:
    """Coverage and gaps: a short honesty box - the
    OGE primary-disclosure basis + a found/proven-zero summary of the
    sweeps. The full per-source matrix is moved to an internal QA artifact (the CLI
    writes coverage_matrix.csv); it is no longer reproduced in the dossier. The
    section opens with a so-what (the gaps-are-stated honesty line). Omitted only if
    neither the OGE basis nor a coverage summary is present."""
    overseas_ids = counts.overseas_node_ids(sg)
    oge = counts.oge_disclosure(rows, sg, overseas_ids)
    oge_lines = counts.format_oge_lines(oge) if oge.holdings else []
    cov_summary = counts.format_coverage_summary(sg.coverage_rows)
    if not oge_lines and not cov_summary:
        return []
    blocks = [f"## {n}. COVERAGE AND GAPS",
              counts.format_coverage_sowhat(sg.coverage_rows)]
    return blocks + oge_lines + cov_summary


def render_content_md(sg: Subgraph, rows, compiled: str,
                      syn: Synthesis | None = None) -> str:
    edge_idx = _edge_index(sg)
    blocks = [
        _frontmatter(sg, compiled, syn),
        f"# {sg.subject['name']} - Public-Education Power Map & Dossier",
        _methodology(sg, syn),
    ]

    # Executive Summary (synthesis sidecar) - BLUF + black box + Key findings.
    if syn and (syn.exec_bluf or syn.black_box or syn.key_findings):
        blocks.append("## EXECUTIVE SUMMARY")
        # The BLUF is a multi-fact synthesis narrative, NOT a single traced claim, so
        # it renders as clean prose WITHOUT a confidence chip - a chip here would imply
        # a per-claim trace the gate cannot give synthesis prose (the discrete chips
        # live on the body claim lines and the conduct / key-finding bullets).
        if syn.exec_bluf:
            blocks.append(syn.exec_bluf)
        if syn.exec_narrative:
            blocks.append(syn.exec_narrative)
        if syn.black_box:
            blocks.append("> " + syn.black_box)
        if syn.key_findings:
            blocks += _key_findings(syn, sg)
    else:
        # Fallback (no sidecar): the canon central-tension callout, as before.
        callout = _callout(sg, rows)
        if callout:
            blocks.append(callout)

    blocks += _cluster_section(sg)

    overseas_ids = counts.overseas_node_ids(sg)
    n = 0
    for claim_type, title in classify.SECTION_ORDER:
        sel = _section_rows(rows, claim_type, edge_idx)
        sec = syn.section(claim_type) if syn else {}
        lit_block = _litigation_block(sg, sec) if claim_type == classify.COURT else []
        if not sel and not lit_block and not sec.get("bullets"):
            continue
        n += 1
        blocks.append(f"## {n}. {title}")
        # so-what FIRST: every section opens with its
        # labeled so-what lead-in (why-matters / what-it-establishes / what-we-don't-yet-
        # know), then the contextual lead-in, then the count line. The so-what fold
        # (wt/checkers/prose.sowhat_coverage) hard-reds the build if a section lacks one.
        sc = None
        if sel:
            ov = overseas_ids if claim_type == classify.HOLDING else None
            sc = counts.section_count(rows, sg, claim_type, ov)
        if sc is not None:
            blocks.append(counts.format_sowhat_line(sc, sec.get("so_what", "")))
        if sec.get("lead_in"):
            blocks.append(_render_prose(sec["lead_in"], sg))
        if sc is not None:
            blocks.append(counts.format_count_line(sc))

        # body: the donation table, the ranked power map, or the canon claim lines
        # (unless the sidecar suppresses them), THEN any sidecar bullets (the
        # revolving-door cadre / the curated conduct write-ups). Additive, so the
        # merged revolving-door section shows the path-in canon edges AND the cadre.
        if claim_type == classify.DONATION and sel:
            notes = syn.donation_notes if syn else {}
            # one contiguous block: a markdown table must not have blank lines between
            # its rows (the docx builder stops gathering at the first non-pipe line).
            blocks.append("\n".join(
                counts.format_donation_table(counts.donation_table(sg, notes))))
        elif claim_type == classify.RELATIONSHIP and sel:
            blocks += _powermap_lines(rows, sg, edge_idx)
        elif sel and not sec.get("suppress_lines"):
            for r in sel:
                if not claims.renders_as_claim(r):   # lead/tentative are not body claims
                    continue
                blocks.append(_render_claim_line(r, sg, edge_idx))
        if sec.get("bullets"):
            blocks += [_render_bullet(b, sg) for b in sec["bullets"]]

        if claim_type == classify.HOLDING and sel:
            fp = counts.overseas_footprint(rows, sg, overseas_ids)
            blocks += counts.format_footprint_lines(fp, sec.get("overseas_so_what", ""))

        blocks += lit_block

    cov_block = _source_coverage_block(sg, rows, n + 1)
    if cov_block:
        n += 1
        blocks += cov_block

    return _unbold_links("\n\n".join(blocks) + "\n")


def _callout(sg: Subgraph, rows) -> str | None:
    """Fallback central-tension callout (no sidecar): the highest-ranked
    HAS_CONFLICT_WITH claim, as a > block."""
    conflict_ids = {e["edge_id"] for e in sg.core_edges
                    if e["relationship_canonical"] == classify.CONFLICT_VERB}
    cand = [r for r in rows if r["edge_ids"] in conflict_ids]
    if not cand:
        return None
    cand.sort(key=lambda r: (-_TIER_RANK.get(r["tier"], 0), r["edge_ids"]))
    return "> " + cand[0]["statement"]

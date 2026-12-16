"""SUPERSEDED 2026-10-04 by wt.security.safe_merge: it refuses to run
against canon (wt/graph/superseded.py).

Dedup safe-tier apply, batch 2 / Job 11 -- lt-entity-resolution +
lt-graph-mutation.

Applies the the maintainer-disk-reviewed safe-tier merge plan work/dedup_safe_merge_plan.csv
(sha256 pinned below; the dedup kickoff, leg-4
apply). 36 clusters / 41 victims tiered safe in leg-1 (pure case / punctuation /
word-order / annotation-variant; no security/SICAV/family/LP-vs-LLC markers;
all schema=Organization; disjoint from Job-9's verify-tier clusters).

This is the SECOND safe-tier batch; the first (9 clusters) belongs to an earlier dedup applier
(left untouched, with its frozen test). Scope is selected per-run by --clusters so
the same driver serves the pilot (5 clusters incl. C072/C073) then the remainder.

Two name-hygiene fixes baked in per the brief (ER name-normalization rule):
  1. ALL-CAPS gov survivor names normalized to clean mixed-case
     (C072 DOJ, C073 SEC).
  2. Junk alias fragments stripped (C072 "(C)", C073 "( an address fragment)") --
     never carried into the canonical name or alias. Legitimate annotation
     aliases (C001 "(EDU)", C010 "RTX", etc.) are preserved by the fold.
Survivor NAME takes the cleanest variant; the displaced spelling (incl. an
ALL-CAPS casing variant) is carried into alias per ER skill step 4 / leg-4
precedent. Use --drop-case-aliases to instead discard alias entries that differ
from the survivor name by ASCII case only (reviewable knob for the pilot gate).

DEFAULT = DRY-RUN: stages full proposed CSVs + a changed-nodes summary + a
human-readable runlog under work/<stage-name>/, asserts everything in-memory,
writes NO canonical and makes NO .bak. Pass --apply to .bak alongside canonical,
write canonical, and re-assert on disk.

Expected deltas are asserted EXACTLY before write: nodes -(#victims selected);
core/leaf row deltas == -(#dedup drops), pinned via --expect-core-drops /
--expect-leaf-drops (default none); documents + deals byte-identical (sha);
residual exact-token refs to any victim = 0 across ALL pointer spaces incl.
deals + documents; every victim id present in exactly one survivor [MERGED] line.
"""
import argparse, sys, re, shutil, hashlib
import pandas as pd
from wt import paths

if __name__ != "__main__":  # layout hygiene: run-on-execute script
    raise ImportError(f"{__name__} is a run-on-execute script; invoke via python -m, never import")
from wt.graph.superseded import refuse_live_canon  # noqa 
refuse_live_canon("wt.graph.merge_safe2")

TODAY = "2026-06-13"  # pinned (determinism + cp1252-safe stdout)
PLAN = paths.WORK / "dedup_safe_merge_plan.csv"
PLAN_SHA = "2c2287aa6729ce73fec07a545a343c1690c5d09865d8c76b5a941147c30cafbf"

# Brief-mandated survivor-name overrides (ALL-CAPS gov -> clean mixed-case).
NAME_OVERRIDE = {
    "C072": "U.S. Department of Justice",
    "C073": "U.S. Securities and Exchange Commission",
}
# Brief-mandated junk alias fragments to strip (per cluster).
JUNK_ALIAS = {
    "C072": ["(C)"],
    "C073": ["( an address fragment)"],
}
FILL_COLS = ["classification", "ownership_context", "person_role", "jurisdiction",
             "nationality", "incorporationDate", "address", "address_normalized",
             "key_identifier", "leiCode", "taxNumber", "registrationNumber",
             "legalForm", "external_ids", "subtype_legacy"]
TIER_RANK = {"": 0, "lead": 1, "tentative": 2, "corroborated": 3, "ground_truth": 4}

# ----------------------------------------------------------------------------- args
ap = argparse.ArgumentParser()
ap.add_argument("--clusters", required=True, help="comma-separated cluster_ids from the plan")
ap.add_argument("--apply", action="store_true")
ap.add_argument("--bak-suffix", default="pre_job11_pilot")
ap.add_argument("--stage-name", default="job11_staged_pilot")
ap.add_argument("--expect-node-delta", type=int, required=True)
ap.add_argument("--expect-core-drops", default="", help="comma edge_ids expected to drop")
ap.add_argument("--expect-leaf-drops", default="")
ap.add_argument("--drop-case-aliases", action="store_true",
                help="discard alias entries differing from the name by ASCII case only")
A = ap.parse_args()
SEL = [c.strip() for c in A.clusters.split(",") if c.strip()]
EXP_CORE_DROPS = sorted([x.strip() for x in A.expect_core_drops.split(",") if x.strip()])
EXP_LEAF_DROPS = sorted([x.strip() for x in A.expect_leaf_drops.split(",") if x.strip()])
STAGE = paths.WORK / A.stage_name
STAGE.mkdir(exist_ok=True)

log = []
def w(s=""): log.append(s)
def uniq(parts):
    out = []
    for p in parts:
        p = p.strip()
        if p and p not in out: out.append(p)
    return out
def edge_num(eid):
    return int(re.sub(r"\D", "", eid) or 0)

# ----------------------------------------------------------------------------- plan
plan_sha = hashlib.sha256(open(str(PLAN), "rb").read()).hexdigest()
assert plan_sha == PLAN_SHA, f"plan sha mismatch: {plan_sha} != {PLAN_SHA}"
plan = pd.read_csv(str(PLAN), dtype=str).fillna("")
prows = {r["cluster_id"]: r for _, r in plan.iterrows()}
for c in SEL:
    assert c in prows, f"cluster {c} not in plan"

# victim -> survivor (explicit), and cluster -> (survivor, [victims], new_name)
PAIRS, CLUSTERS = {}, {}
for c in SEL:
    r = prows[c]
    sur = r["survivor"].strip()
    vics = [v.strip() for v in r["victims"].split(";") if v.strip()]
    new_name = NAME_OVERRIDE.get(c, r["survivor_name_proposed"].strip())
    CLUSTERS[c] = (sur, vics, new_name)
    for v in vics:
        assert v not in PAIRS, f"victim {v} in two clusters"
        PAIRS[v] = sur

def remap_token(s):
    return re.sub(r"\bO\d+\b", lambda m: PAIRS.get(m.group(0), m.group(0)), s) if s else s
def strip_junk(parts, cid):
    out = []
    for p in parts:
        for frag in JUNK_ALIAS.get(cid, []):
            p = p.replace(frag, "")
        out.append(re.sub(r"\s+", " ", p).strip())
    return out

# ============================================================================= load
n    = pd.read_csv(str(paths.NODES), dtype=str).fillna("")
core = pd.read_csv(str(paths.EDGES), dtype=str).fillna("")
leaf = pd.read_csv(str(paths.EDGES_LEAF), dtype=str).fillna("")
docs_sha_pre  = hashlib.sha256(open(str(paths.DOCUMENTS), "rb").read()).hexdigest()
deals_sha_pre = hashlib.sha256(open(str(paths.DEALS), "rb").read()).hexdigest()
N0, C0, L0 = len(n), len(core), len(leaf)
idx = {oid: i for i, oid in zip(n.index, n["id"])}
vic, survivors = set(PAIRS), set(PAIRS.values())

# ---- pre-flight existence + safety gate ----
for v, su in PAIRS.items():
    assert v in idx, f"victim {v} missing"; assert su in idx, f"survivor {su} missing"
assert vic.isdisjoint(survivors), f"victim-is-survivor chaining: {vic & survivors}"
for c, (sur, vics, _) in CLUSTERS.items():
    for o in [sur] + vics:
        assert n.at[idx[o], "schema"] == "Organization", f"{o} schema != Organization (safe-tier violation)"
w(f"==== JOB 11 SAFE-TIER BATCH 2 ({TODAY}) ====")
w(f"plan sha256 OK: {plan_sha[:16]}...  clusters={SEL}")
w(f"victims={sorted(vic)} survivors={sorted(survivors)}")

# ============================================================================= fold
w("\n==== MERGE FOLDS ====")
for c, (sur, vics, new_name) in CLUSTERS.items():
    si = idx[sur]
    old_name = n.at[si, "name"]
    w(f"  {c}: survivor {sur} {old_name!r} -> {new_name!r}; victims {vics}")
    for v in vics:
        vi = idx[v]
        vrow, srow = n.loc[vi].copy(), n.loc[si]
        parts = srow["alias"].split("|") + [vrow["name"], srow["name"]] + vrow["alias"].split("|")
        parts = strip_junk(parts, c)
        al = [a for a in uniq(parts) if a and a != new_name]
        if A.drop_case_aliases:
            al = [a for a in al if a.lower() != new_name.lower()]
        n.at[si, "alias"]  = "|".join(al)
        n.at[si, "topics"] = "|".join(uniq(srow["topics"].split("|") + vrow["topics"].split("|")))
        filled = []
        for col in FILL_COLS:
            if col in n.columns and not srow[col].strip() and vrow[col].strip():
                n.at[si, col] = vrow[col]; filled.append(f"{col}={vrow[col]!r}")
        n.at[si, "name"] = new_name
        disc = f"; victim_status={vrow['status']}" if vrow["status"] != srow["status"] else ""
        basis = (f"safe-tier name-quirk variant of {sur} ({c}); case/punctuation/annotation "
                 f"merge, no external-ID needed; dedup leg-1 safe-tier, applied Job 11")
        merged = f"[MERGED {TODAY}: absorbed {v}; {basis}{disc}]"
        s_notes, vn = srow["notes"].strip(), vrow["notes"].strip()
        n.at[si, "notes"] = " ".join(x for x in [s_notes, (f"[from {v}] {vn}" if vn else ""), merged] if x)
        w(f"      {v}: alias={al}  filled={filled or 'none'}")
        w(f"          MERGED={merged}")
    w(f"      final survivor alias={n.at[si,'alias']!r}")

# ============================================================================= rewire
touched_core = set(core[(core.source.isin(PAIRS)) | (core.target.isin(PAIRS))]["edge_id"])
touched_leaf = set(leaf[(leaf.source.isin(PAIRS)) | (leaf.target.isin(PAIRS))]["edge_id"])
w(f"\n==== REWIRE ====\n  touched_core={sorted(touched_core)}\n  touched_leaf={sorted(touched_leaf)}")
for e in (core, leaf):
    e["source"]     = e["source"].map(lambda x: PAIRS.get(x, x))
    e["target"]     = e["target"].map(lambda x: PAIRS.get(x, x))
    e["source_ids"] = e["source_ids"].map(remap_token)
    e["notes"]      = e["notes"].map(remap_token)
# structural id-spaces on ALL rows; survivor [MERGED] notes keep victim ids literal
n["canonical_node_id"] = n["canonical_node_id"].map(lambda x: PAIRS.get(x, x))
for col in ("key_identifier", "external_ids", "alias"):
    n[col] = n[col].map(remap_token)
third = ~n["id"].isin(vic | survivors)
n.loc[third, "notes"] = n.loc[third, "notes"].map(remap_token)

# touched-set-only edge dedup, keep-one with TIER-MAX + sid-union + provenance (leg-4 logic)
def clean_edges(e, touched, name):
    loops = e[(e.edge_id.isin(touched)) & (e.source == e.target)]
    e = e[~e.edge_id.isin(loops["edge_id"])].copy() if len(loops) else e.copy()
    e["_k"] = e["source"] + "|" + e["target"] + "|" + e["relationship_canonical"]
    drop_ids = []
    for _, grp in e.groupby("_k", sort=False):
        t = grp[grp.edge_id.isin(touched)]
        if t.empty or len(grp) < 2:
            continue
        u = grp[~grp.edge_id.isin(touched)]
        if len(u):
            keep_id = u.loc[u.edge_id.map(edge_num).idxmin(), "edge_id"]; drop = t
        else:
            keep_id = t.loc[t.edge_id.map(edge_num).idxmin(), "edge_id"]
            drop = t[t.edge_id != keep_id]
        if not len(drop):
            continue
        ki = e.index[e.edge_id == keep_id][0]
        allrows = pd.concat([e.loc[[ki]], drop])
        e.at[ki, "source_ids"] = ";".join(uniq([p for s in allrows["source_ids"] for p in s.split(";")]))
        best = max(allrows["tier"], key=lambda x: TIER_RANK.get(x, 0))
        if TIER_RANK.get(best, 0) > TIER_RANK.get(e.at[ki, "tier"], 0):
            w(f"  {name} dedup: {keep_id} tier {e.at[ki,'tier']!r} -> {best!r} (from absorbed dup)")
            e.at[ki, "tier"] = best
        prov = "; ".join(f"{r.edge_id}(tier={r.tier or '-'},src={r.source_ids})" for r in drop.itertuples())
        e.at[ki, "notes"] = (e.at[ki, "notes"] + f" [DEDUP {TODAY}: absorbed {prov} into {keep_id}]").strip()
        drop_ids += drop["edge_id"].tolist()
        w(f"  {name} dedup [{grp.iloc[0]['_k']}]: keep {keep_id}, drop {drop['edge_id'].tolist()}, sids->{e.at[ki,'source_ids']}")
    e = e[~e.edge_id.isin(drop_ids)].drop(columns="_k")
    w(f"  {name}: touched={len(touched)} self-loops={len(loops)} dup-dropped={len(drop_ids)}")
    return e, sorted(loops["edge_id"]), sorted(drop_ids)

core, core_loops, core_drops = clean_edges(core, touched_core, "core")
leaf, leaf_loops, leaf_drops = clean_edges(leaf, touched_leaf, "leaf")
n = n[~n["id"].isin(vic)].copy()

# ============================================================================= assertions
w("\n==== EXPECTED-DELTA ASSERTIONS (before write) ====")
assert len(n) == N0 + A.expect_node_delta, f"nodes delta {len(n)-N0} != {A.expect_node_delta}"
assert A.expect_node_delta == -len(vic), f"--expect-node-delta {A.expect_node_delta} != -#victims {-len(vic)}"
assert core_loops == [] and leaf_loops == [], f"unexpected self-loops core={core_loops} leaf={leaf_loops}"
assert core_drops == EXP_CORE_DROPS, f"core drops {core_drops} != expected {EXP_CORE_DROPS}"
assert leaf_drops == EXP_LEAF_DROPS, f"leaf drops {leaf_drops} != expected {EXP_LEAF_DROPS}"
assert len(core) == C0 - len(core_drops), f"core count {len(core)} != {C0 - len(core_drops)}"
assert len(leaf) == L0 - len(leaf_drops), f"leaf count {len(leaf)} != {L0 - len(leaf_drops)}"
assert vic.isdisjoint(set(n["id"])), "victim row survived"
# no victim id survives as an endpoint anywhere
for e in (core, leaf):
    assert not e["source"].isin(vic).any() and not e["target"].isin(vic).any(), "victim endpoint survived"
w(f"  nodes {N0}->{len(n)} ({A.expect_node_delta}) | core {C0}->{len(core)} (-{len(core_drops)}) | "
  f"leaf {L0}->{len(leaf)} (-{len(leaf_drops)})")

# residual: zero exact-token refs to any victim across ALL pointer spaces incl. deals/docs
docs  = pd.read_csv(str(paths.DOCUMENTS), dtype=str).fillna("")
deals = pd.read_csv(str(paths.DEALS), dtype=str).fillna("")
struct = ["id", "canonical_node_id", "key_identifier", "external_ids"]
non_sur = ~n["id"].isin(survivors)
resid = []
for v in vic:
    pat = re.compile(rf"(?<![A-Za-z0-9]){re.escape(v)}(?![0-9])")
    for col in struct:
        if n[col].apply(lambda s: bool(pat.search(s))).any(): resid.append((v, "nodes." + col))
    if n.loc[non_sur, "notes"].apply(lambda s: bool(pat.search(s))).any(): resid.append((v, "nodes.notes(non-survivor)"))
    if n["alias"].apply(lambda s: bool(pat.search(s))).any(): resid.append((v, "nodes.alias"))
    for nm, e in [("core", core), ("leaf", leaf)]:
        for col in ["source", "target", "source_ids", "notes"]:
            if e[col].apply(lambda s: bool(pat.search(s))).any(): resid.append((v, nm + "." + col))
    for nm, df in [("documents", docs), ("deals", deals)]:
        for col in df.columns:
            if df[col].apply(lambda s: bool(pat.search(s))).any(): resid.append((v, nm + "." + col))
assert not resid, f"RESIDUAL victim references: {resid}"
prov = [v for v in vic if not n["notes"].str.contains(rf"absorbed {v}(?![0-9])").any()]
assert not prov, f"LOST merge provenance: {prov}"
w(f"\n==== RESIDUAL / PROVENANCE ====\n  residual exact-token refs to victims: 0 (incl. deals + documents)")
w(f"  provenance lines intact: {len(vic)}/{len(vic)}")
assert hashlib.sha256(open(str(paths.DOCUMENTS), 'rb').read()).hexdigest() == docs_sha_pre, "documents changed"
assert hashlib.sha256(open(str(paths.DEALS), 'rb').read()).hexdigest() == deals_sha_pre, "deals changed"
w(f"  documents + deals byte-identical (sha256 stable)")

# ============================================================================= stage / write
def changed_nodes_df(orig, new):
    rows = []
    o = orig.set_index("id"); m = new.set_index("id")
    for nid in sorted(set(o.index) | set(m.index)):
        if nid not in m.index:   rows.append({"id": nid, "change": "DROPPED"})
        elif nid not in o.index: rows.append({"id": nid, "change": "ADDED"})
        else:
            diffs = [col for col in m.columns if str(o.at[nid, col]) != str(m.at[nid, col])]
            if diffs: rows.append({"id": nid, "change": "MODIFIED:" + ",".join(diffs)})
    return pd.DataFrame(rows)

orig_nodes = pd.read_csv(str(paths.NODES), dtype=str).fillna("")
chg = changed_nodes_df(orig_nodes, n)
chg.to_csv(str(STAGE / "nodes_changed_summary.csv"), index=False, encoding="utf-8")
n.to_csv(str(STAGE / "nodes_v2.csv"), index=False, encoding="utf-8")
core.to_csv(str(STAGE / "edges_v2.csv"), index=False, encoding="utf-8")
leaf.to_csv(str(STAGE / "edges_v2_leaf.csv"), index=False, encoding="utf-8")
w(f"\n==== STAGED ==== work/{A.stage_name}/ (nodes, edges core+leaf) + nodes_changed_summary.csv")
w(f"  changed nodes: {len(chg)} -> {dict(chg['change'].str.split(':').str[0].value_counts())}")
# semantic spot-check echo: each survivor's name/alias
w("\n==== SEMANTIC SPOT-CHECK (survivors) ====")
for c, (sur, vics, new_name) in CLUSTERS.items():
    r = n[n["id"] == sur].iloc[0]
    w(f"  {c} {sur}: name={r['name']!r} alias={r['alias']!r}")

open(str(paths.WORK / f"{A.stage_name}_runlog.txt"), "w", encoding="utf-8").write("\n".join(log))
print("\n".join(log))

if not A.apply:
    print(f"\nDRY-RUN complete. Staged work/{A.stage_name}/ + runlog. No canonical write, no .bak.")
    print("Re-run with --apply to .bak + write canonical.")
    sys.exit(0)

# ---- APPLY: .bak then write canonical, then re-assert on disk ----
for p in (paths.NODES, paths.EDGES, paths.EDGES_LEAF):
    shutil.copy(str(p), f"{p}.{A.bak_suffix}.bak")
n.to_csv(str(paths.NODES), index=False, encoding="utf-8")
core.to_csv(str(paths.EDGES), index=False, encoding="utf-8")
leaf.to_csv(str(paths.EDGES_LEAF), index=False, encoding="utf-8")
dn = pd.read_csv(str(paths.NODES), dtype=str).fillna("")
dc = pd.read_csv(str(paths.EDGES), dtype=str).fillna("")
dl = pd.read_csv(str(paths.EDGES_LEAF), dtype=str).fillna("")
assert (len(dn), len(dc), len(dl)) == (N0 + A.expect_node_delta, C0 - len(core_drops), L0 - len(leaf_drops)), "on-disk delta mismatch"
assert vic.isdisjoint(set(dn["id"])), "on-disk victim survived"
assert hashlib.sha256(open(str(paths.DOCUMENTS), 'rb').read()).hexdigest() == docs_sha_pre, "documents changed on apply"
assert hashlib.sha256(open(str(paths.DEALS), 'rb').read()).hexdigest() == deals_sha_pre, "deals changed on apply"
print(f"\nAPPLY complete. Canonical written + re-asserted on disk. Backups: data/*.{A.bak_suffix}.bak")
print(f"nodes {N0}->{len(dn)} | core {C0}->{len(dc)} | leaf {L0}->{len(dl)} | docs/deals byte-identical")

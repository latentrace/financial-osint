"""wt.security.digest - the INDEPENDENT post-commit detective digest.

The single highest-value piece. On every `data/*.csv` commit, a HOOK (not the executing
agent) emits a deterministic summary - files, row/attr counts, tier, A/B/C class, diff hash,
timestamp - to a tamper-evident log AND the maintainer's phone channel. This is the detection surface
that makes Tier-A reversibility real; "report-after" authored by a possibly-injected agent
is NOT it. Because the digest is hook-authored from `git show HEAD`, an injected agent cannot
suppress or forge it.

This module builds the digest text deterministically from commit metadata the hook computes;
the .git/hooks/post-commit wiring that gathers the metadata + ships the line is STAGED for
the maintainer (Tier-C, .git/**) in the Part B apply note. ASCII-only.
"""
import hashlib


def _abc(meta):
    return meta.get("abc_class") or meta.get("tier") or "?"


def build_digest(meta):
    """Deterministic one-block digest. Same meta -> byte-identical output (no clock, no
    randomness read here; the timestamp is passed in from the commit)."""
    files = ",".join(meta.get("files", []) or [])
    parts = [
        "LATENTRACE CANON-WRITE DIGEST (independent)",
        "commit:     %s" % meta.get("commit", "?"),
        "timestamp:  %s" % meta.get("timestamp", "?"),
        "files:      %s" % files,
        "rows_added: %s" % meta.get("rows_added", "?"),
        "rows_changed: %s" % meta.get("rows_changed", "?"),
        "tier:       %s" % meta.get("tier", "?"),
        "abc_class:  %s" % _abc(meta),
        "diff_hash:  %s" % meta.get("diff_hash", "?"),
    ]
    body = "\n".join(parts)
    # self-checksum so a tampered log line is detectable
    chk = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
    return body + "\ndigest_sha: %s\n" % chk

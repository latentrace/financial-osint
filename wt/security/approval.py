"""wt.security.approval - the human-factor, diff-bound, single-use canon-write token.

the canon-write approval model Part B.2. The token attests *form + the approval event*; it does NOT attest
content (content integrity is the diff-hash match + the provenance rule, Part B.5).

THE DESIGN (the canon-write approval model Decision 4). The agent both proposes and executes, so a token the
agent can MINT binds nothing. A non-forgeable token requires a key the agent CANNOT read,
so the key is kept in an OS-protected file outside the repository and never in `.env`.

THIS MODULE'S POSTURE (fail-closed, never ship a forgeable token as a boundary):
  token = HMAC-SHA256(K, sha256(staged_diff) || expected_delta || tier || job_id)
  - diff-bound: verify_token() is given the CURRENT staged-diff hash and refuses on
    mismatch, so the diff that commits is the diff that was approved (Part B.2).
  - single-use: a `used_log` of spent tokens; replay -> refused.
  - load_key() FAILS CLOSED. The non-forgeable configuration is K in an OS-protected file
    (path via WT_APPROVAL_KEY_FILE) that the agent's working context cannot read. If the env
    var is unset, the file is missing, or the path resolves INTO the repo / an agent-readable
    `.env`, load_key() returns honored=False -> the gate HONORS NO TOKEN -> Tier-A stays
    INERT and every write runs Tier B on the maintainer's live in-session "go" (which binds against
    prompt injection because the maintainer types it after reading the human-readable [APPROVE]).
    A forgeable secret is therefore NEVER treated as a live boundary.

OS-level key protection is the recommended hardening (see the Part B apply note);
until the maintainer provisions it, no token is honored and Part B autonomy is inert. ASCII-only.
"""
import hashlib
import hmac
import os
import pathlib
from collections import namedtuple

Verdict = namedtuple("Verdict", ["ok", "reason"])
KeyLoad = namedtuple("KeyLoad", ["key", "honored", "reason"])

# repo-resident / secret-file locations a key must NOT live in: an agent-readable key is
# not an asymmetry, so honoring one would be shipping a forgeable boundary.
_AGENT_READABLE_NAMES = (".env",)


def staged_diff_hash(diff_text):
    """sha256 hex of the staged diff body. The commit boundary passes the CURRENT
    `git diff --staged` output as raw bytes (tools/commit_canon.py::_staged_diff_hash);
    a minter must hash the same bytes. Any post-approval swap changes this hash."""
    if isinstance(diff_text, str):
        diff_text = diff_text.encode("utf-8")
    return hashlib.sha256(diff_text).hexdigest()


def _payload(diff_hash, expected_delta, tier, job_id):
    # NUL-join (cannot appear in any field) so concatenation is unambiguous.
    return "\x00".join([str(diff_hash), str(expected_delta), str(tier), str(job_id)]).encode("utf-8")


def make_token(key, diff_hash, expected_delta, tier, job_id):
    """HMAC-SHA256 over the diff hash + approval form. `key` is bytes (the maintainer's secret)."""
    if isinstance(key, str):
        key = key.encode("utf-8")
    return hmac.new(key, _payload(diff_hash, expected_delta, tier, job_id), hashlib.sha256).hexdigest()


def verify_token(key, token, diff_hash, expected_delta, tier, job_id, used_log=None):
    """Recompute and constant-time compare. `diff_hash` is the CURRENT staged hash, so a
    diff swapped after approval mismatches (TOCTOU). Optional `used_log` (a mutable set)
    enforces single-use: a token already in it is refused, and a freshly-accepted token is
    recorded. Returns Verdict(ok, reason)."""
    if not token:
        return Verdict(False, "no token")
    if used_log is not None and token in used_log:
        return Verdict(False, "replay: token already used")
    expected = make_token(key, diff_hash, expected_delta, tier, job_id)
    if not hmac.compare_digest(str(token), expected):
        return Verdict(False, "token mismatch (forged, wrong key, or diff swapped after approval)")
    if used_log is not None:
        used_log.add(token)
    return Verdict(True, "ok")


def _world_or_group_readable(p):
    """POSIX: True if the key file is group/other-readable (best-effort). On Windows the
    mode bits are not meaningful; OS ACLs are the control there (documented in the apply
    doc), so we do not block on mode but still require an out-of-repo path."""
    try:
        mode = p.stat().st_mode
    except OSError:
        return False
    if os.name == "nt":
        return False
    return bool(mode & 0o077)


def load_key(env=None, repo_root=None):
    """Fail-closed key load. Honors a key ONLY if WT_APPROVAL_KEY_FILE points at a readable
    file OUTSIDE the repo tree and not a `.env`, and (POSIX) not group/other-readable.
    Otherwise KeyLoad(None, honored=False, reason). When honored is False, callers MUST NOT
    honor any token -> Tier-A inert, Tier-B on the maintainer's live go."""
    env = os.environ if env is None else env
    if repo_root is None:
        repo_root = pathlib.Path(__file__).resolve().parents[2]
    repo_root = pathlib.Path(repo_root).resolve()

    raw = env.get("WT_APPROVAL_KEY_FILE", "").strip()
    if not raw:
        return KeyLoad(None, False, "WT_APPROVAL_KEY_FILE unset; no token honored (Tier-A inert)")
    p = pathlib.Path(raw)
    try:
        rp = p.resolve()
    except OSError:
        return KeyLoad(None, False, "key path unresolvable")

    if rp.name in _AGENT_READABLE_NAMES:
        return KeyLoad(None, False, "key path is a .env (agent-readable); refused")
    # inside the repo tree -> agent-readable -> not an asymmetry
    try:
        rp.relative_to(repo_root)
        inside = True
    except ValueError:
        inside = False
    if inside:
        return KeyLoad(None, False, "key path is inside the repo (agent-readable); refused")
    if not rp.exists():
        return KeyLoad(None, False, "key file missing; no token honored (Tier-A inert)")
    if _world_or_group_readable(rp):
        return KeyLoad(None, False, "key file is group/other-readable; tighten to 0600; refused")
    try:
        data = rp.read_bytes().strip()
    except OSError as e:
        return KeyLoad(None, False, "key file unreadable: %s" % e.__class__.__name__)
    if len(data) < 16:
        return KeyLoad(None, False, "key too short (<16 bytes); refused")
    return KeyLoad(data, True, "ok")

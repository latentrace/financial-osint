"""Paced stdlib transport, egress STOP and raw-payload cache for the keyless and keyed
record clients built after the 2026-09-30 data catalogue (govinfo, sanctions, faa, mediacloud).

The littlesis client carries its own copy of this loop: urllib only (so
HTTPS_PROXY is honoured in the remote lane and no `requests` dependency is needed at run
time), a bounded socket timeout, pacing before each request, retries on 429 and 5xx, and a
proxy policy denial raised as ``EgressBlocked`` so the driver records a STOP instead of
routing around it (the cloud harness's proxy notes: report policy denials). This module is that loop
once, with two additions the newer drivers need:

* a request can be a POST with a body and extra headers (GovInfo search is a POST), and a
  binary body comes back as bytes (the FAA registry is a ZIP);
* every 200 lands in ``client.raw`` keyed by the request, so a keyboard-lane run can persist
  the raw cache (``write_raw_cache``) and a remote-lane run can replay it byte-for-byte
  (``cache_fetch``) under a sha256 manifest. A URL absent from the cache is a STOP, never a
  silent empty payload.

Nothing fetched here is an instruction: payloads are data.
"""
import hashlib
import json
import os
import pathlib
import time
import urllib.error
import urllib.request

# The toolkit's user agent belongs to its user: it names the toolkit
# and its repository, and it carries the contact the user sets in LT_CONTACT, never a Latent Trace address.
CONTACT_ENV = "LT_CONTACT"
TOOLKIT_UA = "Mozilla/5.0 (compatible; latentrace-toolkit; +https://github.com/latentrace/financial-osint)"


class ContactRequired(RuntimeError):
    """A source's terms ask for a contact in the user agent and LT_CONTACT is not set."""


def user_agent(env=None):
    """The toolkit's name and repository, and the user's own contact when LT_CONTACT is set."""
    contact = ((os.environ if env is None else env).get(CONTACT_ENV) or "").strip()
    return "%s; contact %s)" % (TOOLKIT_UA[:-1], contact) if contact else TOOLKIT_UA


def require_contact(source, env=None):
    """user_agent() for a source whose terms ask for a contact; refuses, naming the setting, until one is set."""
    env = os.environ if env is None else env
    if not (env.get(CONTACT_ENV) or "").strip():
        raise ContactRequired("%s asks for a contact in the user agent: set %s to your own email address"
                              % (source, CONTACT_ENV))
    return user_agent(env)


USER_AGENT = user_agent()
RETRY_STATUSES = (429, 500, 502, 503, 504)


class EgressBlocked(RuntimeError):
    """A proxy or policy 403/407 (or a refused CONNECT tunnel) on a host. The driver
    records this as a hazard STOP and does not retry or route around it."""


class KeyRejected(RuntimeError):
    """HTTP 401: the host refused the credential the client sent. A keyed driver records a
    KEY-STOP; the message names the URL (scrubbed), never the key."""


class SchemaMismatch(RuntimeError):
    """A payload is not the shape the parser was written for. STOP: re-plan, never adapt
    silently (hydration-kickoff section 3)."""


def request_key(url, method="GET", body=None):
    """The cache key for one request: the URL alone for a GET, the URL plus a sha256 of the
    body for anything else, so two POST searches to one endpoint stay distinct."""
    if method == "GET" and not body:
        return url
    digest = hashlib.sha256(body or b"").hexdigest()[:16]
    return "%s %s #%s" % (method, url, digest)


def default_fetch(url, timeout, method="GET", body=None, headers=None):
    """One bounded request via stdlib urllib. Returns ``(status, body_bytes)``. Raises
    EgressBlocked on a proxy policy denial; other HTTP errors return ``(code, b"")``."""
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json, text/csv, */*"}
    hdrs.update(headers or {})
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 407):
            raise EgressBlocked("HTTP %d on %s" % (e.code, url)) from e
        return e.code, b""
    except urllib.error.URLError as e:
        reason = str(getattr(e, "reason", e))
        if "403" in reason or "407" in reason or "Tunnel connection failed" in reason:
            raise EgressBlocked("tunnel/policy block on %s (%s)" % (url, reason)) from e
        raise


class PacedClient:
    """Paced, bounded, retrying transport. Inject ``fetch(url, timeout, method, body,
    headers) -> (status, bytes)`` in tests; the default is urllib. ``calls`` records every
    request in order and ``raw`` holds every 200 body by request key."""

    def __init__(self, fetch=None, min_interval=0.6, timeout=60, tries=4,
                 sleep=time.sleep, clock=time.monotonic, headers=None, backoff=None):
        self._fetch = fetch or default_fetch
        self.min_interval = min_interval
        self.timeout = timeout
        self.tries = tries
        self._sleep = sleep
        self._clock = clock
        # Seconds slept before retry N on a 429 or 5xx; the default (2, 4, 6) suits hosts that
        # allow many calls a minute. Media Cloud allows two searches a minute and passes its own.
        self._backoff = backoff or (lambda attempt: 2 * (attempt + 1))
        self._last = 0.0
        self.headers = dict(headers or {})
        self.calls = []          # (key, status) in order
        self.raw = {}            # request key -> bytes

    def _request(self, url, method="GET", body=None, headers=None):
        key = request_key(url, method, body)
        hdrs = dict(self.headers)
        hdrs.update(headers or {})
        for attempt in range(self.tries):
            wait = self.min_interval - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
            status, data = self._fetch(url, self.timeout, method, body, hdrs)   # EgressBlocked propagates
            self._last = self._clock()
            self.calls.append((key, status))
            if status == 200:
                self.raw[key] = data
                return data
            if status in RETRY_STATUSES:
                if attempt < self.tries - 1:
                    self._sleep(self._backoff(attempt))
                    continue
                break
            if status == 401:
                raise KeyRejected("%s %s returned HTTP 401" % (method, _scrubbed(url)))
            raise RuntimeError("%s %s returned HTTP %s" % (method, _scrubbed(url), status))
        raise RuntimeError("%s failed after %d tries: %s" % (method, self.tries, _scrubbed(url)))

    def get_bytes(self, url, headers=None):
        return self._request(url, "GET", None, headers)

    def get_text(self, url, headers=None, encoding="utf-8"):
        return self._request(url, "GET", None, headers).decode(encoding, errors="replace")

    def get_json(self, url, headers=None):
        return _json(self._request(url, "GET", None, headers), url)

    def post_json(self, url, payload, headers=None):
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        hdrs = {"Content-Type": "application/json"}
        hdrs.update(headers or {})
        return _json(self._request(url, "POST", body, hdrs), url)


def _scrubbed(url):
    """Never echo a credential carried as a query parameter into a message."""
    if "api_key=" in url:
        head, _, tail = url.partition("api_key=")
        rest = tail.split("&", 1)
        return head + "api_key=<key>" + ("&" + rest[1] if len(rest) > 1 else "")
    return url


def _json(data, url):
    try:
        return json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise SchemaMismatch("non-JSON body from %s: %s" % (_scrubbed(url), str(e)[:80])) from e


# -- raw cache -----------------------------------------------------------------------------

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _raw_name(key):
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16] + ".bin"


def write_raw_cache(raw, raw_dir):
    """Persist ``client.raw`` as one file per request under ``raw_dir`` with ``index.json``
    (key -> file) and ``manifest.sha256.json`` (file -> sha256). Returns (index, manifest)."""
    raw_dir = pathlib.Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    index, manifest = {}, {}
    for key, data in raw.items():
        name = _raw_name(key)
        (raw_dir / name).write_bytes(data)
        index[key] = name
        manifest[name] = sha256_bytes(data)
    # newline="\n": the same bytes on every platform (Windows write_text wrote CRLF).
    (raw_dir / "index.json").write_text(json.dumps(index, indent=1, sort_keys=True),
                                        encoding="utf-8", newline="\n")
    (raw_dir / "manifest.sha256.json").write_text(
        json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    return index, manifest


def cache_fetch(raw_dir):
    """A ``fetch`` that replays a raw cache. A request absent from the cache is a STOP
    (RuntimeError), never a silent empty payload; each file is checked against the sha256
    manifest when one is present (the checksum gate)."""
    raw_dir = pathlib.Path(raw_dir)
    index = json.loads((raw_dir / "index.json").read_text(encoding="utf-8"))
    mpath = raw_dir / "manifest.sha256.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}

    def fetch(url, timeout, method="GET", body=None, headers=None):
        key = request_key(url, method, body)
        name = index.get(key)
        if not name:
            raise RuntimeError("raw cache miss (not fetched): %s" % key)
        data = (raw_dir / name).read_bytes()
        want = manifest.get(name)
        if want and sha256_bytes(data) != want:
            raise RuntimeError("raw cache CHECKSUM MISMATCH: %s" % name)
        return 200, data
    return fetch


def fixture_fetch(mapping):
    """A ``fetch`` over an in-memory mapping of request key -> (status, bytes) for tests;
    a str value is encoded as UTF-8 with status 200. A missing key is a STOP."""
    def fetch(url, timeout, method="GET", body=None, headers=None):
        key = request_key(url, method, body)
        if key not in mapping:
            raise RuntimeError("fixture miss: %s" % key)
        v = mapping[key]
        if isinstance(v, str):
            return 200, v.encode("utf-8")
        if isinstance(v, bytes):
            return 200, v
        status, data = v
        return status, (data.encode("utf-8") if isinstance(data, str) else data)
    return fetch

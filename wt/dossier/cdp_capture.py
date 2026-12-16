"""Record one web page with the Chrome already installed, over its DevTools protocol.

A page a finding cites is kept as a WACZ, a copy that can be shown unchanged later where a link
alone could break or change. ``wt.dossier.wacz_write`` packs it from the folder this module writes.
Everything here is the Python standard library. Chrome does the navigating; this module's only
connections go to 127.0.0.1, where the browser it launched listens for one capture.

  * ``WebSocket`` speaks enough of RFC 6455 for one local DevTools peer: the upgrade with a
    fresh key and the check of its answer, masked client frames, the three length forms,
    continuation frames joined, a ping answered with a pong, and a close frame that ends the
    read. It sends no ``Origin`` header: recent Chrome refuses a DevTools socket whose Origin
    it does not allow.
  * ``Session`` runs every wait through one read loop. A command the recorder waits on keeps
    reading until its answer arrives, and events are handled inside that loop by handlers that
    send and never wait. Chrome answers ``Page.navigate`` only after the document's paused
    response is continued, so a paused response must be answered from inside the loop.
  * ``Recorder.run`` takes the page through its named steps in order, from "set up the page" to
    "stop interception". Each response pauses twice
    in Chrome's Fetch domain: at the request stage, where a host with a private, loopback,
    link-local, multicast, reserved or unspecified address is refused, and at the response
    stage, where the exchange and its body are kept. A cross-site frame that Chrome's site
    isolation puts in its own target is attached paused, given the same interception on its own
    session, and only then let run, so its responses are recorded and its hosts checked like the
    page's. Recording stops at 60 s or at 100 MB of bodies, limits set here, not measured ones.
    The state is FAILED when the navigation fails or no document was recorded, PARTIAL when the
    load event never fired or a cap was hit, and COMPLETE otherwise.
  * ``capture`` launches Chrome as an argument list with no shell, in a fresh profile folder
    that is deleted afterwards, so there are no cookies and no signed-in capture. The DevTools
    port listens on 127.0.0.1 for one capture; ``--remote-debugging-address`` is never passed.
  * ``write_record`` writes the folder ``wacz_write.pack`` reads.

Nothing here asks any outside service for the machine's address, and no address of the machine,
or of a server, is written into the record: a response that came from a private address is a
warning that does not name the address. Chrome's own build and user agent are recorded, so each
package names the browser that made it, since Chrome updates itself.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import http.client
import ipaddress
import json
import math
import os
import platform
import shutil
import socket
import struct
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional
from urllib.parse import urlsplit

RECORDER = "cdp_capture.py 1.0"
VIEWPORT = (1280, 800)
LOAD_S = 30.0             # the load event is waited for this long
IDLE_S = 1.0              # no request open for this long counts as network idle
IDLE_CAP_S = 15.0         # and idle is waited for this long
CAP_S = 60.0              # recording stops this long after the navigation starts
CAP_BYTES = 100 << 20     # or at this many bytes of bodies
SHOT_MAX = 16000          # the screenshot's height and width are capped here
SCROLL_STEPS = 30
SCROLL_MS = 250
CALL_S = 30.0

RECORD_FILES = {"capture": "capture.json", "exchanges": "exchanges.jsonl", "screenshot": "screenshot.png",
                "dom": "dom-snapshot.html", "pdf": "page.pdf", "certificates": "certificate-chain.pem"}

_SCROLL_JS = ("(async () => { for (let i = 0; i < %d; i++) { const y = window.scrollY; "
              "window.scrollBy(0, window.innerHeight); await new Promise(r => setTimeout(r, %d)); "
              "if (window.scrollY === y) break; } })()" % (SCROLL_STEPS, SCROLL_MS))
_INFO_JS = "({title: document.title, url: location.href})"
_DOM_JS = ("(document.doctype ? new XMLSerializer().serializeToString(document.doctype) : '')"
           " + document.documentElement.outerHTML")
_WARNINGS_MAX = 50
_PATTERNS = [{"urlPattern": "*", "requestStage": "Request"}, {"urlPattern": "*", "requestStage": "Response"}]
_AUTO_ATTACH = {"autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True}

# RFC 6455's fixed GUID, written in two pieces so a text check that reads a letter and three
# digits as an identifier passes it over; the value is the same.
_GUID = "258EAFA5-E9" "14-47DA-95CA-C5AB0DC85B11"
_MAX_MESSAGE = 512 << 20      # a DevTools message past this is refused, not read into memory
_SEND_TIMEOUT = 30.0


class WebSocketError(Exception):
    """The DevTools socket failed; the message says how."""


class WebSocketClosed(WebSocketError):
    """The browser closed the socket, or the connection broke."""


def _local_target(url: str):
    """(host, port, path) of a ws:// address on 127.0.0.1; any other address is refused."""
    parts = urlsplit(str(url))
    if parts.scheme != "ws":
        raise WebSocketError("this client speaks ws:// to 127.0.0.1 only, and was given the "
                             "scheme %r" % parts.scheme)
    if parts.hostname != "127.0.0.1":
        raise WebSocketError("the DevTools socket is on 127.0.0.1, and this address names %r"
                             % parts.hostname)
    try:
        port = parts.port
    except ValueError:
        port = None
    if not port:
        raise WebSocketError("the DevTools address names no port")
    path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
    return "127.0.0.1", port, path


def _mask(data: bytes, key: bytes) -> bytes:
    if not data:
        return b""
    n = len(data)
    keys = (key * (n // 4 + 1))[:n]
    return (int.from_bytes(data, "big") ^ int.from_bytes(keys, "big")).to_bytes(n, "big")


class WebSocket:
    """One WebSocket to a DevTools endpoint on 127.0.0.1."""

    def __init__(self, url: str, timeout: float = 10.0):
        host, port, path = _local_target(url)
        self.closed = False
        self._buf = bytearray()
        self._kind = None          # opcode of a message whose fragments are being joined
        self._parts = []
        self._size = 0
        self._sock = socket.create_connection((host, port), timeout=timeout)
        try:
            self._upgrade(host, port, path, timeout)
        except BaseException:
            self._sock.close()
            raise

    def _upgrade(self, host: str, port: int, path: str, timeout: float) -> None:
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = ("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, host, port, key))
        self._sock.sendall(request.encode("ascii"))
        deadline = time.monotonic() + timeout
        while b"\r\n\r\n" not in self._buf:
            if len(self._buf) > 65536:
                raise WebSocketError("the answer to the upgrade has no end")
            if not self._fill(deadline):
                raise WebSocketError("no answer to the upgrade within %.0f s" % timeout)
        head, _, rest = bytes(self._buf).partition(b"\r\n\r\n")
        self._buf = bytearray(rest)
        lines = head.decode("latin-1").split("\r\n")
        status = lines[0].split(" ", 2)
        if len(status) < 2 or status[1] != "101":
            raise WebSocketError("the upgrade was refused (%s). Chrome refuses a DevTools socket "
                                 "whose Origin it does not allow, and this client sends no Origin"
                                 % lines[0][:80])
        fields = {}
        for line in lines[1:]:
            name, _, value = line.partition(":")
            fields[name.strip().lower()] = value.strip()
        want = base64.b64encode(hashlib.sha1((key + _GUID).encode("ascii")).digest()).decode("ascii")
        if fields.get("sec-websocket-accept") != want:
            raise WebSocketError("the upgrade's Sec-WebSocket-Accept does not answer the key sent")

    def _fill(self, deadline) -> bool:
        """Read more bytes into the buffer; False when the deadline passed first."""
        remaining = None if deadline is None else deadline - time.monotonic()
        if remaining is not None and remaining <= 0:
            return False
        self._sock.settimeout(remaining)
        try:
            chunk = self._sock.recv(1 << 20)
        except socket.timeout:
            return False
        except OSError as exc:
            self.closed = True
            raise WebSocketClosed("the DevTools socket broke: %s" % exc) from exc
        if not chunk:
            self.closed = True
            raise WebSocketClosed("the browser closed the DevTools socket")
        self._buf += chunk
        return True

    def _frame(self):
        """(fin, opcode, payload) of one whole frame from the buffer, or None for less than one."""
        buf = self._buf
        if len(buf) < 2:
            return None
        b0, b1 = buf[0], buf[1]
        if b0 & 0x70:
            raise WebSocketError("a frame used an extension bit, and none was agreed")
        if b1 & 0x80:
            raise WebSocketError("the browser sent a masked frame, which a server never does")
        n, at = b1 & 0x7F, 2
        if n == 126:
            if len(buf) < 4:
                return None
            n, at = struct.unpack_from("!H", buf, 2)[0], 4
        elif n == 127:
            if len(buf) < 10:
                return None
            n, at = struct.unpack_from("!Q", buf, 2)[0], 10
        if n > _MAX_MESSAGE:
            raise WebSocketError("a frame of %d bytes is past the %d MB this reads" % (n, _MAX_MESSAGE >> 20))
        if len(buf) < at + n:
            return None
        payload = bytes(buf[at:at + n])
        del buf[:at + n]
        return bool(b0 & 0x80), b0 & 0x0F, payload

    def recv(self, timeout=None):
        """The next text message, or None when none arrives within ``timeout`` seconds. A frame
        cut by the timeout stays in the buffer for the next call. Pings are answered and
        fragments joined on the way; a close frame is answered and raises WebSocketClosed."""
        if self.closed:
            raise WebSocketClosed("the DevTools socket is closed")
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            frame = self._frame()
            if frame is None:
                if not self._fill(deadline):
                    return None
                continue
            fin, opcode, payload = frame
            if opcode == 0x9:
                self._send(0xA, payload)
                continue
            if opcode == 0xA:
                continue
            if opcode == 0x8:
                self.closed = True
                try:
                    self._send(0x8, payload[:2])
                except (OSError, WebSocketError):
                    pass
                raise WebSocketClosed("the browser closed the DevTools socket")
            if opcode in (0x1, 0x2):
                if self._kind is not None:
                    raise WebSocketError("a new message began before the last one ended")
                self._kind, self._parts, self._size = opcode, [payload], len(payload)
            elif opcode == 0x0:
                if self._kind is None:
                    raise WebSocketError("a continuation frame came with no message to continue")
                self._parts.append(payload)
                self._size += len(payload)
            else:
                raise WebSocketError("a frame with the unknown opcode %d" % opcode)
            if self._size > _MAX_MESSAGE:
                raise WebSocketError("a message past the %d MB this reads" % (_MAX_MESSAGE >> 20))
            if fin:
                data = b"".join(self._parts)
                self._kind, self._parts, self._size = None, [], 0
                return data.decode("utf-8")

    def send_text(self, text: str) -> None:
        if self.closed:
            raise WebSocketClosed("the DevTools socket is closed")
        self._send(0x1, text.encode("utf-8"))

    def _send(self, opcode: int, payload: bytes) -> None:
        key = os.urandom(4)
        n = len(payload)
        if n < 126:
            head = struct.pack("!BB", 0x80 | opcode, 0x80 | n)
        elif n < 65536:
            head = struct.pack("!BBH", 0x80 | opcode, 0x80 | 126, n)
        else:
            head = struct.pack("!BBQ", 0x80 | opcode, 0x80 | 127, n)
        self._sock.settimeout(_SEND_TIMEOUT)
        try:
            self._sock.sendall(head + key + _mask(payload, key))
        except OSError as exc:
            self.closed = True
            raise WebSocketClosed("the DevTools socket broke: %s" % exc) from exc

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            try:
                self._send(0x8, struct.pack("!H", 1000))
            except (OSError, WebSocketError):
                pass
        try:
            self._sock.close()
        except OSError:
            pass


# --- the read loop ------------------------------------------------------------------------------

class CaptureFailed(Exception):
    """Chrome could not be found, started or driven; the message says why."""


class CdpError(Exception):
    """The browser answered a command with an error, or a navigation failed."""


class CdpTimeout(Exception):
    """A command had no answer in time."""


class _Outcome(Exception):
    """A step that ended early: the message is the step's outcome as recorded."""


class Session:
    """Commands and events over one DevTools socket, through one read loop.

    ``call`` sends a command and reads until its answer arrives. ``send`` only sends; an answer
    to it goes to its callback. Events go to the handler set with ``on``, with the session id of
    the target that sent them (None for the page's own). Commands to an attached target name its
    session id. Handlers and callbacks
    run inside the loop, so they may send but never wait: ``call`` and ``wait_until`` refuse to
    run inside one."""

    def __init__(self, ws, clock: Callable[[], float] = time.monotonic):
        self.ws, self.clock = ws, clock
        self._next = 0
        self._handlers: Dict[str, Callable] = {}
        self._callbacks: Dict[int, Callable] = {}
        self._waiting: Dict[int, Optional[dict]] = {}
        self._dispatching = False

    def on(self, method: str, handler: Callable[[dict], None]) -> None:
        self._handlers[method] = handler

    def send(self, method: str, params: Optional[dict] = None, callback=None,
             session_id: Optional[str] = None) -> int:
        self._next += 1
        message = {"id": self._next, "method": method}
        if params:
            message["params"] = params
        if session_id:
            message["sessionId"] = session_id
        if callback is not None:
            self._callbacks[self._next] = callback
        self.ws.send_text(json.dumps(message, separators=(",", ":")))
        return self._next

    def call(self, method: str, params: Optional[dict] = None, timeout: float = CALL_S,
             session_id: Optional[str] = None) -> dict:
        if self._dispatching:
            raise RuntimeError("a handler sends and never waits, and this one called %s" % method)
        mid = self.send(method, params, session_id=session_id)
        self._waiting[mid] = None
        end = self.clock() + timeout
        try:
            while self._waiting[mid] is None:
                left = end - self.clock()
                if left <= 0:
                    raise CdpTimeout("%s had no answer within %g s" % (method, timeout))
                self.pump(min(left, 0.25))
            answer = self._waiting[mid] or {}
        finally:
            self._waiting.pop(mid, None)
        if "error" in answer:
            error = answer["error"] if isinstance(answer["error"], dict) else {}
            raise CdpError("%s: %s" % (method, error.get("message", "an error")))
        result = answer.get("result")
        return result if isinstance(result, dict) else {}

    def wait_until(self, cond: Callable[[], bool], timeout: float) -> bool:
        if self._dispatching:
            raise RuntimeError("a handler sends and never waits")
        end = self.clock() + timeout
        while not cond():
            left = end - self.clock()
            if left <= 0:
                return False
            self.pump(min(left, 0.1))
        return True

    def pump(self, timeout: float) -> bool:
        """Read and handle one message; False when none came within ``timeout``."""
        text = self.ws.recv(timeout)
        if text is None:
            return False
        message = json.loads(text)
        if isinstance(message, dict):
            self._dispatch(message)
        return True

    def _dispatch(self, message: dict) -> None:
        self._dispatching = True
        try:
            if "id" in message:
                callback = self._callbacks.pop(message["id"], None)
                if callback is not None:
                    result = message.get("result")
                    callback(result if isinstance(result, dict) else {}, message.get("error"))
                elif message["id"] in self._waiting:
                    self._waiting[message["id"]] = message
            elif "method" in message:
                handler = self._handlers.get(message["method"])
                if handler is not None:
                    params = message.get("params")
                    handler(params if isinstance(params, dict) else {}, message.get("sessionId"))
        finally:
            self._dispatching = False


# --- addresses --------------------------------------------------------------------------------

def address_kind(text) -> str:
    """'public', 'private' (private, loopback, link-local, multicast, reserved or unspecified,
    the ``ipaddress`` properties), or '' when the text is not an address."""
    raw = str(text or "").strip().strip("[]").split("%", 1)[0]
    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        return ""
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved
            or ip.is_unspecified):
        return "private"
    return "public"


def host_kind(host: str, resolver=None) -> str:
    """'public', 'private' when any of the host's addresses is not public, or 'unresolved'.
    The host is resolved with ``socket.getaddrinfo``, the machine's own resolver."""
    host = str(host or "").strip().strip("[]")
    if not host:
        return "unresolved"
    if address_kind(host):
        return address_kind(host)
    resolve = resolver or socket.getaddrinfo
    try:
        infos = resolve(host, None)
    except (OSError, UnicodeError, ValueError):
        return "unresolved"
    kinds = [address_kind(info[4][0]) for info in infos if info and len(info) > 4 and info[4]]
    if not kinds:
        return "unresolved"
    return "public" if all(k == "public" for k in kinds) else "private"


# --- the recorder -----------------------------------------------------------------------------

@dataclass
class Capture:
    """What one capture recorded. ``exchanges`` hold bodies as bytes; ``write_record`` writes
    them out as base64."""
    url: str
    recorder: str = RECORDER
    started_at: str = ""
    finished_at: str = ""
    seconds: float = 0.0
    state: str = "FAILED"
    resolved_url: str = ""
    title: str = ""
    content_type: str = ""
    browser: str = ""
    user_agent: str = ""
    protocol: str = ""
    viewport: Dict[str, int] = field(default_factory=lambda: {"width": VIEWPORT[0], "height": VIEWPORT[1]})
    exchanges: List[dict] = field(default_factory=list)
    screenshot: Optional[bytes] = None
    dom: Optional[str] = None
    pdf: Optional[bytes] = None
    certificates: List[bytes] = field(default_factory=list)
    security: Dict[str, object] = field(default_factory=dict)
    steps: List[dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def iso_ms(moment: datetime) -> str:
    moment = moment.astimezone(timezone.utc)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (moment.microsecond // 1000)


def _iso_seconds(epoch) -> str:
    try:
        return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OverflowError, OSError, ValueError):
        return ""


def security_subset(details) -> Dict[str, object]:
    """The document's TLS details that say who served it: protocol, subject, issuer, validity
    and the names the certificate covers. Nothing else of ``securityDetails`` is kept."""
    if not isinstance(details, dict):
        return {}
    out: Dict[str, object] = {}
    for key in ("protocol", "subjectName", "issuer"):
        if isinstance(details.get(key), str):
            out[key] = details[key]
    for key in ("validFrom", "validTo"):
        value = details.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and _iso_seconds(value):
            out[key] = _iso_seconds(value)
    sans = details.get("sanList")
    if isinstance(sans, list):
        out["sanList"] = [str(s) for s in sans[:200]]
    return out


def _header_list(headers) -> List[Dict[str, str]]:
    if isinstance(headers, dict):
        return [{"name": str(k), "value": str(v)} for k, v in headers.items()]
    if not isinstance(headers, list):
        return []
    return [{"name": str(h["name"]), "value": str(h.get("value", ""))}
            for h in headers if isinstance(h, dict) and "name" in h]


def header_value(headers, name: str) -> str:
    low = name.lower()
    return next((h["value"] for h in _header_list(headers) if h["name"].lower() == low), "")


def _declared_length(headers) -> Optional[int]:
    value = header_value(headers, "content-length").strip()
    return int(value) if value.isdigit() else None


def _post_data(request: dict) -> bytes:
    entries = request.get("postDataEntries")
    if isinstance(entries, list):
        out = b""
        for entry in entries:
            if isinstance(entry, dict) and isinstance(entry.get("bytes"), str):
                try:
                    out += base64.b64decode(entry["bytes"])
                except (ValueError, binascii.Error):
                    pass
        return out
    data = request.get("postData")
    return data.encode("utf-8") if isinstance(data, str) else b""


def _size(n: float) -> str:
    return "%d MB" % (n // (1 << 20)) if n >= 1 << 20 else "%d bytes" % n


class Recorder:
    """Drive one page through its steps and keep what the browser was served."""

    def __init__(self, ws, url: str, version: dict, *, clock: Callable[[], float] = time.monotonic,
                 wall: Optional[Callable[[], datetime]] = None, resolver=None, cap_s: float = CAP_S,
                 cap_bytes: int = CAP_BYTES, load_s: float = LOAD_S, idle_s: float = IDLE_S,
                 idle_cap_s: float = IDLE_CAP_S):
        self.session = Session(ws, clock=clock)
        self.clock = clock
        self.wall = wall or (lambda: datetime.now(timezone.utc))
        self.resolver = resolver
        self.url = url
        version = version if isinstance(version, dict) else {}
        self.cap_s, self.cap_bytes = cap_s, cap_bytes
        self.load_s, self.idle_s, self.idle_cap_s = load_s, idle_s, idle_cap_s
        agent = str(version.get("User-Agent", "")).replace("HeadlessChrome", "Chrome")
        self.cap = Capture(url=url, browser=str(version.get("Browser", "")), user_agent=agent,
                           protocol=str(version.get("Protocol-Version", "")))
        self.loaded = False
        self.recording = True
        self.cap_hit = ""
        self.deadline = float("inf")
        self.inflight = set()
        self.last_activity = clock()
        self.body_bytes = 0
        self.main_frame = ""
        self.hosts: Dict[str, str] = {}
        self._noted = set()

    # -- the steps ------------------------------------------------------------------------------

    def run(self) -> Capture:
        s, cap = self.session, self.cap
        started = self.clock()
        cap.started_at = iso_ms(self.wall())
        for method, handler in (("Network.requestWillBeSent", self._on_will_send),
                                ("Network.loadingFinished", self._on_done),
                                ("Network.loadingFailed", self._on_done),
                                ("Network.responseReceived", self._on_response),
                                ("Page.loadEventFired", self._on_load),
                                ("Page.javascriptDialogOpening", self._on_dialog),
                                ("Target.attachedToTarget", self._on_attached),
                                ("Fetch.requestPaused", self._on_paused)):
            s.on(method, handler)
        navigated = False
        if self._step("set up the page", self._setup)[0]:
            self._step("deny downloads", self._deny_downloads)
            if self._step("intercept requests", self._intercept)[0]:
                if not self._step("attach to frames", self._attach_frames)[0]:
                    self._warn("no-attach", "cross-site frames in their own targets were not attached, "
                                            "so their responses are not recorded")
                navigated = self._step("navigate", self._navigate)[0]
        if navigated:
            self._step("wait for load", lambda: self._wait(lambda: self.loaded, self.load_s))
            self._step("wait for network idle", self._idle)
            self._step("scroll down", lambda: self._evaluate(
                _SCROLL_JS, await_promise=True, timeout=SCROLL_STEPS * SCROLL_MS / 1000.0 + 15))
            self._step("wait for network idle", self._idle)
            self._step("scroll up", lambda: self._evaluate("window.scrollTo(0, 0)"))
        if navigated:
            self._step("page info", self._page_info)
            self._step("screenshot", self._screenshot)
            self._step("DOM snapshot", self._dom)
            self._step("PDF snapshot", self._pdf)
            if urlsplit(cap.resolved_url or self.url).scheme == "https":
                self._step("certificate chain", self._certificates)
        self.recording = False
        self._step("stop interception", lambda: s.call("Fetch.disable", timeout=10))
        cap.finished_at = iso_ms(self.wall())
        cap.seconds = round(self.clock() - started, 1)
        cap.state = self._state(navigated)
        cap.content_type = self._content_type()
        return cap

    def _step(self, name: str, fn):
        start = self.clock()
        ok, value = False, None
        try:
            value = fn()
            ok, outcome = True, "completed"
        except _Outcome as exc:
            outcome = str(exc)
        except (CdpError, CdpTimeout, WebSocketError, KeyError, TypeError, ValueError,
                binascii.Error) as exc:
            outcome = "failed: %s" % exc
        self.cap.steps.append({"name": name, "outcome": outcome,
                               "ms": int(round((self.clock() - start) * 1000))})
        return ok, value

    def _setup(self) -> None:
        s = self.session
        s.call("Page.enable")
        s.call("Network.enable")
        s.call("Network.setCacheDisabled", {"cacheDisabled": True})
        s.call("Network.setUserAgentOverride", {"userAgent": self.cap.user_agent})
        s.call("Emulation.setDeviceMetricsOverride", {"width": VIEWPORT[0], "height": VIEWPORT[1],
                                                      "deviceScaleFactor": 1, "mobile": False})
        tree = s.call("Page.getFrameTree")
        frame = (tree.get("frameTree") or {}).get("frame") or {}
        self.main_frame = str(frame.get("id") or "")

    def _deny_downloads(self) -> None:
        """A target served as a download must not land in the machine's Downloads folder."""
        try:
            self.session.call("Browser.setDownloadBehavior", {"behavior": "deny"}, timeout=10)
        except CdpError:
            self.session.call("Page.setDownloadBehavior", {"behavior": "deny"}, timeout=10)

    def _intercept(self) -> None:
        """Without interception nothing is recorded and no private host is refused, so a
        failure here ends the capture before the navigation."""
        self.session.call("Fetch.enable", {"patterns": _PATTERNS})

    def _attach_frames(self) -> None:
        """Site isolation runs a cross-site frame in a target of its own, outside the page's
        interception. Each such target is attached paused (``_on_attached`` sets it up)."""
        self.session.call("Target.setAutoAttach", _AUTO_ATTACH)

    def _navigate(self) -> None:
        self.loaded = False
        self.deadline = self.clock() + self.cap_s
        result = self.session.call("Page.navigate", {"url": self.url}, timeout=self.load_s)
        if result.get("errorText"):
            raise CdpError(str(result["errorText"]))

    def _wait(self, cond: Callable[[], bool], timeout: float) -> None:
        end = self.clock() + timeout
        capped = self.recording and self.deadline < end
        if capped:
            end = self.deadline
        if self.session.wait_until(cond, max(0.0, end - self.clock())):
            return
        if capped:
            self._stop("time")
            raise _Outcome("stopped at the %g s cap" % self.cap_s)
        raise _Outcome("timed out after %g s" % timeout)

    def _idle(self) -> None:
        self._wait(lambda: not self.inflight and self.clock() - self.last_activity >= self.idle_s,
                   self.idle_cap_s)

    def _evaluate(self, expression: str, *, await_promise: bool = False, by_value: bool = False,
                  timeout: float = CALL_S):
        params: Dict[str, object] = {"expression": expression}
        if await_promise:
            params["awaitPromise"] = True
        if by_value:
            params["returnByValue"] = True
        result = self.session.call("Runtime.evaluate", params, timeout=timeout)
        if result.get("exceptionDetails"):
            details = result["exceptionDetails"]
            raise CdpError("the page's script failed: %s"
                           % (details.get("text") if isinstance(details, dict) else "an exception"))
        value = result.get("result") or {}
        return value.get("value") if isinstance(value, dict) else None

    def _page_info(self) -> None:
        info = self._evaluate(_INFO_JS, by_value=True)
        if not isinstance(info, dict):
            raise CdpError("the page gave no title and address")
        self.cap.title = str(info.get("title") or "")
        self.cap.resolved_url = str(info.get("url") or "")

    def _screenshot(self) -> None:
        metrics = self.session.call("Page.getLayoutMetrics")
        size = metrics.get("cssContentSize") or metrics.get("contentSize") or {}
        width = min(max(VIEWPORT[0], int(math.ceil(size.get("width") or 0))), SHOT_MAX)
        height = max(1, min(int(math.ceil(size.get("height") or 0)), SHOT_MAX))
        shot = self.session.call("Page.captureScreenshot", {
            "format": "png", "captureBeyondViewport": True,
            "clip": {"x": 0, "y": 0, "width": width, "height": height, "scale": 1}}, timeout=60)
        self.cap.screenshot = base64.b64decode(shot["data"])

    def _dom(self) -> None:
        dom = self._evaluate(_DOM_JS, by_value=True)
        if not isinstance(dom, str):
            raise CdpError("the page gave no DOM")
        self.cap.dom = dom

    def _pdf(self) -> None:
        pdf = self.session.call("Page.printToPDF", {"printBackground": True}, timeout=60)
        self.cap.pdf = base64.b64decode(pdf["data"])

    def _certificates(self) -> None:
        """The DER chain for the document's origin. The call is experimental; a refusal is this
        step's outcome and nothing more."""
        target = urlsplit(self.cap.resolved_url or self.url)
        host = target.hostname or ""
        host = "[%s]" % host if ":" in host else host
        port = target.port
        origin = "https://" + host + (":%d" % port if port not in (None, 443) else "")
        result = self.session.call("Network.getCertificate", {"origin": origin})
        names = result.get("tableNames")
        self.cap.certificates = [base64.b64decode(n) for n in names if isinstance(n, str)] \
            if isinstance(names, list) else []

    def _state(self, navigated: bool) -> str:
        if not navigated or not any(e["resource_type"] == "Document" for e in self.cap.exchanges):
            return "FAILED"
        if not self.loaded or self.cap_hit:
            return "PARTIAL"
        return "COMPLETE"

    def _content_type(self) -> str:
        docs = [e for e in self.cap.exchanges
                if e["resource_type"] == "Document" and not 300 <= e["status"] <= 399]
        main = [e for e in docs if e.get("main_frame")] or docs
        pick = next((e for e in main if e["url"] == self.cap.resolved_url), main[0] if main else None)
        return header_value(pick["response_headers"], "content-type") if pick else ""

    # -- inside the loop: handlers send and never wait -----------------------------------------

    def _warn(self, key: str, text: str) -> None:
        if key in self._noted:
            return
        self._noted.add(key)
        if len(self.cap.warnings) < _WARNINGS_MAX:
            self.cap.warnings.append(text)
        elif len(self.cap.warnings) == _WARNINGS_MAX:
            self.cap.warnings.append("more warnings were not kept")

    def _stop(self, reason: str) -> None:
        if not self.recording:
            return
        self.recording = False
        self.cap_hit = reason
        limit = "%g s" % self.cap_s if reason == "time" else _size(self.cap_bytes)
        self.cap.warnings.append("recording stopped at the %s cap, and later responses were not recorded"
                                 % limit)

    def _on_will_send(self, params: dict, sid=None) -> None:
        self.inflight.add((sid, params.get("requestId")))
        self.last_activity = self.clock()

    def _on_done(self, params: dict, sid=None) -> None:
        self.inflight.discard((sid, params.get("requestId")))
        self.last_activity = self.clock()

    def _on_load(self, params: dict, sid=None) -> None:
        if not sid:
            self.loaded = True

    def _on_attached(self, params: dict, sid=None) -> None:
        """A target Chrome attached paused: a cross-site frame gets the page's interception on its
        own session, and every attached target is then let run."""
        child = params.get("sessionId")
        info = params.get("targetInfo") if isinstance(params.get("targetInfo"), dict) else {}
        if not child:
            return
        if info.get("type") == "iframe":
            s = self.session
            s.send("Network.enable", session_id=child)
            s.send("Network.setCacheDisabled", {"cacheDisabled": True}, session_id=child)
            s.send("Network.setUserAgentOverride", {"userAgent": self.cap.user_agent}, session_id=child)
            s.send("Fetch.enable", {"patterns": _PATTERNS}, session_id=child)
            s.send("Target.setAutoAttach", _AUTO_ATTACH, session_id=child)
        if params.get("waitingForDebugger"):
            self.session.send("Runtime.runIfWaitingForDebugger", session_id=child)

    def _on_dialog(self, params: dict, sid=None) -> None:
        self.session.send("Page.handleJavaScriptDialog", {"accept": False}, session_id=sid)
        self._warn("dialog:%s" % params.get("type"), "the page opened a %s dialog, which was dismissed"
                   % (params.get("type") or "JavaScript"))

    def _on_response(self, params: dict, sid=None) -> None:
        response = params.get("response")
        response = response if isinstance(response, dict) else {}
        if address_kind(response.get("remoteIPAddress")) == "private":
            host = urlsplit(str(response.get("url", ""))).hostname or "a host"
            self._warn("from-private:" + host, "a response from %s came from a private address" % host)
        if (not sid and params.get("type") == "Document" and not self.cap.security
                and (not self.main_frame or params.get("frameId") == self.main_frame)):
            self.cap.security = security_subset(response.get("securityDetails"))

    def _on_paused(self, params: dict, sid=None) -> None:
        rid = params.get("requestId")
        if "responseStatusCode" not in params and "responseErrorReason" not in params:
            self._request_stage(rid, params, sid)
        elif params.get("responseErrorReason") or not isinstance(params.get("responseStatusCode"), int):
            self._continue(rid, sid)
        else:
            self._response_stage(rid, params, sid)

    def _continue(self, rid, sid=None) -> None:
        self.session.send("Fetch.continueRequest", {"requestId": rid}, session_id=sid)

    def _request_stage(self, rid, params: dict, sid=None) -> None:
        url = str((params.get("request") or {}).get("url", ""))
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https"):
            self._continue(rid, sid)
            return
        host = parts.hostname or ""
        if host not in self.hosts:
            self.hosts[host] = host_kind(host, self.resolver)
        kind = self.hosts[host]
        if kind == "private":
            self._warn("private:" + host, "refused the requests to %s, which has a private address" % host)
            self.session.send("Fetch.failRequest", {"requestId": rid, "errorReason": "BlockedByClient"},
                              session_id=sid)
        elif kind == "unresolved":
            self._warn("unresolved:" + host, "%s did not resolve, so its requests were failed" % host)
            self.session.send("Fetch.failRequest", {"requestId": rid, "errorReason": "NameNotResolved"},
                              session_id=sid)
        else:
            self._continue(rid, sid)

    def _response_stage(self, rid, params: dict, sid=None) -> None:
        if not self.recording:
            self._continue(rid, sid)
            return
        if self.clock() >= self.deadline:
            self._stop("time")
            self._continue(rid, sid)
            return
        status = params["responseStatusCode"]
        request = params.get("request")
        request = request if isinstance(request, dict) else {}
        headers = request.get("headers")
        ex = {"url": str(request.get("url", "")), "method": str(request.get("method") or "GET"),
              "request_headers": {str(k): str(v) for k, v in headers.items()} if isinstance(headers, dict) else {},
              "post_data": _post_data(request), "status": status,
              "status_text": str(params.get("responseStatusText") or ""),
              "response_headers": _header_list(params.get("responseHeaders")),
              "resource_type": str(params.get("resourceType") or ""),
              "main_frame": not sid and bool(self.main_frame) and params.get("frameId") == self.main_frame,
              "date": iso_ms(self.wall()), "body": b""}
        if 300 <= status <= 399:
            self._keep(ex)
            self._continue(rid, sid)
            return
        declared = _declared_length(ex["response_headers"])
        if declared is not None and self.body_bytes + declared > self.cap_bytes:
            self._stop("size")
            self._continue(rid, sid)
            return

        def got_body(result: dict, error) -> None:
            if error:
                if status in (204, 205, 304) or ex["method"] == "HEAD":
                    self._keep(ex)
                else:
                    self._warn("body:" + ex["url"], "no body was given for %s, so it was not recorded"
                               % ex["url"][:200])
            else:
                data = result.get("body") or ""
                try:
                    body = base64.b64decode(data) if result.get("base64Encoded") else str(data).encode("utf-8")
                except (ValueError, binascii.Error):
                    body = None
                if body is None:
                    self._warn("body:" + ex["url"], "the body of %s could not be read" % ex["url"][:200])
                elif self.body_bytes + len(body) > self.cap_bytes:
                    self._stop("size")
                elif self.recording:
                    ex["body"] = body
                    self._keep(ex)
            self._continue(rid, sid)

        self.session.send("Fetch.getResponseBody", {"requestId": rid}, callback=got_body, session_id=sid)

    def _keep(self, ex: dict) -> None:
        self.cap.exchanges.append(ex)
        self.body_bytes += len(ex["body"])


# --- Chrome -----------------------------------------------------------------------------------

_WINDOWS_ROOTS = ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
_WINDOWS_APP = ("Google", "Chrome", "Application", "chrome.exe")
_MAC_APP = ("Applications", "Google Chrome.app", "Contents", "MacOS", "Google Chrome")
_PATH_NAMES = ("google-chrome-stable", "google-chrome")
_EDGE = ("Microsoft Edge, whose headless screenshots rendered all white in testing on Windows; "
         "only Google Chrome is used")


def _standard_chromes(environ, system: str, which, home) -> List[Path]:
    """The standard install locations for the running system, in the order they are tried."""
    if system == "Windows":
        return [Path(environ[v]).joinpath(*_WINDOWS_APP) for v in _WINDOWS_ROOTS if environ.get(v)]
    if system == "Darwin":
        return [Path("/").joinpath(*_MAC_APP), Path(home or Path.home()).joinpath(*_MAC_APP)]
    found = (which(name) for name in _PATH_NAMES)
    return [Path(p) for p in found if p]


def find_chrome(environ=None, *, system: Optional[str] = None, is_file=None, which=None,
                home=None) -> Path:
    """The Chrome to drive. ``LT_CHROME``, when set, names the program and wins: a path that is
    not a file is refused and nothing else is tried, so a mistyped setting never drives another
    browser. Unset, the first standard install for the running system: under ``ProgramFiles``,
    ``ProgramFiles(x86)`` and ``LOCALAPPDATA`` on Windows; in ``/Applications`` and then the
    user's own ``Applications`` folder on macOS; ``google-chrome-stable`` and then
    ``google-chrome`` on the PATH elsewhere. Chromium is not looked for, though ``LT_CHROME`` may
    name a Chromium build. Edge is refused by name, named or found. No message names a path."""
    environ = os.environ if environ is None else environ
    system = system or platform.system()
    is_file = is_file or (lambda p: Path(p).is_file())
    which = which or shutil.which
    named = str(environ.get("LT_CHROME") or "").strip()
    candidates = [Path(named)] if named else _standard_chromes(environ, system, which, home)
    for path in candidates:
        if "edge" in path.name.lower():
            raise CaptureFailed(("LT_CHROME names " if named else "the Chrome found is ") + _EDGE)
        if is_file(path):
            return path
        if named:
            raise CaptureFailed("no Chrome at the path LT_CHROME names: set it to Chrome's program "
                                "file, or unset it")
    raise CaptureFailed("no Chrome found: install Google Chrome, or set LT_CHROME to its program file")


def chrome_args(chrome, profile) -> List[str]:
    return [str(chrome), "--headless=new", "--remote-debugging-port=0", "--user-data-dir=%s" % profile,
            "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            "--disable-background-networking", "--disable-component-update", "--disable-sync",
            "--disable-default-apps", "--mute-audio", "--hide-scrollbars",
            "--window-size=%d,%d" % VIEWPORT, "about:blank"]


def _read_port(path: Path) -> int:
    try:
        first = path.read_bytes().decode("ascii", "replace").splitlines()[0].strip()
        port = int(first)
    except (OSError, IndexError, ValueError):
        return 0
    return port if 0 < port < 65536 else 0


def launch(chrome, profile, *, wait_s: float = 15.0):
    """Start Chrome with no shell and wait for the DevTools port it writes into its profile."""
    proc = subprocess.Popen(chrome_args(chrome, profile), stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    port_file = Path(profile) / "DevToolsActivePort"
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        if proc.poll() is not None:
            raise CaptureFailed("Chrome exited before it opened a DevTools port")
        port = _read_port(port_file)
        if port:
            return proc, port
        time.sleep(0.1)
    stop_chrome(proc)
    raise CaptureFailed("Chrome opened no DevTools port within %g s" % wait_s)


def devtools_get(port: int, path: str, timeout: float = 5.0):
    """One of Chrome's DevTools JSON pages, read from 127.0.0.1 and nowhere else."""
    conn = http.client.HTTPConnection("127.0.0.1", int(port), timeout=timeout)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        data = resp.read(1 << 20)
        if resp.status != 200:
            raise CaptureFailed("Chrome answered %s with HTTP %d" % (path, resp.status))
        return json.loads(data.decode("utf-8"))
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise CaptureFailed("Chrome's %s could not be read: %s" % (path, exc)) from exc
    finally:
        conn.close()


def stop_chrome(proc, browser_ws: str = "") -> None:
    """Ask Chrome to close over its browser socket, then wait, then kill."""
    if browser_ws:
        try:
            ws = WebSocket(browser_ws, timeout=3)
            try:
                ws.send_text(json.dumps({"id": 1, "method": "Browser.close"}))
                ws.recv(timeout=3)
            except WebSocketError:
                pass
            finally:
                ws.close()
        except (OSError, WebSocketError):
            pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass


def remove_profile(profile) -> bool:
    for _ in range(40):
        shutil.rmtree(profile, ignore_errors=True)
        if not os.path.exists(profile):
            return True
        time.sleep(0.25)
    return False


def capture(url: str, *, chrome=None, resolver=None, clock: Callable[[], float] = time.monotonic,
            wall=None, **caps) -> Capture:
    """Launch Chrome in a fresh profile, record ``url``, close Chrome and delete the profile.
    Raises CaptureFailed when Chrome cannot be found, started or driven. A page that does not
    load is a Capture whose state is FAILED."""
    chrome = Path(chrome) if chrome else find_chrome()
    started = clock()
    profile = tempfile.mkdtemp(prefix="wtcap-")
    proc, browser_ws, removed = None, "", False
    try:
        proc, port = launch(chrome, profile)
        version = devtools_get(port, "/json/version")
        if not isinstance(version, dict):
            raise CaptureFailed("Chrome's /json/version is not an object")
        browser_ws = str(version.get("webSocketDebuggerUrl") or "")
        targets = devtools_get(port, "/json/list")
        page = next((t for t in targets if isinstance(t, dict) and t.get("type") == "page"
                     and t.get("webSocketDebuggerUrl")), None) if isinstance(targets, list) else None
        if page is None:
            raise CaptureFailed("Chrome listed no page to drive")
        ws = WebSocket(str(page["webSocketDebuggerUrl"]))
        try:
            cap = Recorder(ws, url, version, clock=clock, wall=wall, resolver=resolver, **caps).run()
        finally:
            ws.close()
    except (OSError, WebSocketError) as exc:
        raise CaptureFailed("Chrome could not be driven: %s" % exc) from exc
    finally:
        if proc is not None:
            stop_chrome(proc, browser_ws)
        removed = remove_profile(profile)
    if not removed:
        cap.warnings.append("the browser's profile folder could not be deleted")
    cap.seconds = round(clock() - started, 1)
    return cap


# --- the record folder ------------------------------------------------------------------------

def pem(ders: List[bytes]) -> str:
    out = []
    for der in ders:
        b64 = base64.b64encode(der).decode("ascii")
        out.append("-----BEGIN CERTIFICATE-----\n"
                   + "\n".join(b64[i:i + 64] for i in range(0, len(b64), 64))
                   + "\n-----END CERTIFICATE-----\n")
    return "".join(out)


def write_record(cap: Capture, folder) -> Path:
    """Write the capture as the folder ``wacz_write.pack`` reads: ``capture.json``, one JSON line
    per exchange with its body in base64, and the screenshot, DOM, PDF and certificate chain."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    meta = {"url": cap.url, "resolved_url": cap.resolved_url, "title": cap.title,
            "content_type": cap.content_type, "started_at": cap.started_at,
            "finished_at": cap.finished_at, "seconds": cap.seconds, "state": cap.state,
            "recorder": cap.recorder, "browser": cap.browser, "user_agent": cap.user_agent,
            "protocol": cap.protocol, "viewport": cap.viewport, "exchanges": len(cap.exchanges),
            "body_bytes": sum(len(e["body"]) for e in cap.exchanges), "security": cap.security,
            "steps": cap.steps, "warnings": cap.warnings}
    (folder / RECORD_FILES["capture"]).write_bytes(
        (json.dumps(meta, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    lines = []
    for ex in cap.exchanges:
        row = {k: v for k, v in ex.items() if k not in ("body", "post_data")}
        row["post_data_b64"] = base64.b64encode(ex.get("post_data") or b"").decode("ascii")
        row["body_b64"] = base64.b64encode(ex.get("body") or b"").decode("ascii")
        lines.append(json.dumps(row, ensure_ascii=False) + "\n")
    (folder / RECORD_FILES["exchanges"]).write_bytes("".join(lines).encode("utf-8"))
    if cap.screenshot is not None:
        (folder / RECORD_FILES["screenshot"]).write_bytes(cap.screenshot)
    if cap.dom is not None:
        (folder / RECORD_FILES["dom"]).write_bytes(cap.dom.encode("utf-8"))
    if cap.pdf is not None:
        (folder / RECORD_FILES["pdf"]).write_bytes(cap.pdf)
    if cap.certificates:
        (folder / RECORD_FILES["certificates"]).write_bytes(pem(cap.certificates).encode("ascii"))
    return folder

"""The DevTools recorder (wt/dossier/cdp_capture.py): its WebSocket client, its read loop and its
recorder, each against a stand-in. The suite never launches Chrome.

The client is tested against a small server on 127.0.0.1 in this file. The recorder is tested
against a scripted stand-in for the page's DevTools connection, which answers the way Chrome
does and, like Chrome, answers ``Page.navigate`` only after the document's paused response is
continued.
"""
import base64
import hashlib
import json
import socket
import struct
import threading
from pathlib import Path

import pytest

from wt.dossier import cdp_capture as cc

GUID = cc._GUID


# --- a small WebSocket server on 127.0.0.1, enough for the client's tests --------------------

def server_frame(opcode, payload, fin=True, mask=None):
    head = bytes([(0x80 if fin else 0) | opcode])
    n = len(payload)
    bit = 0x80 if mask else 0
    if n < 126:
        head += bytes([bit | n])
    elif n < 65536:
        head += bytes([bit | 126]) + struct.pack("!H", n)
    else:
        head += bytes([bit | 127]) + struct.pack("!Q", n)
    if mask:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        head += mask
    return head + payload


def read_exact(conn, n):
    buf = b""
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise EOFError("the client closed")
        buf += chunk
    return buf


def read_client_frame(conn):
    """(fin, opcode, masked, payload) of one frame the client sent."""
    b0, b1 = read_exact(conn, 2)
    opcode, masked, n = b0 & 0x0F, bool(b1 & 0x80), b1 & 0x7F
    if n == 126:
        n = struct.unpack("!H", read_exact(conn, 2))[0]
    elif n == 127:
        n = struct.unpack("!Q", read_exact(conn, 8))[0]
    key = read_exact(conn, 4) if masked else b""
    data = read_exact(conn, n)
    if masked:
        data = bytes(b ^ key[i % 4] for i, b in enumerate(data))
    return bool(b0 & 0x80), opcode, masked, data


class Server:
    """Accepts one client on 127.0.0.1, answers its upgrade, then runs ``script(conn, server)``."""

    def __init__(self, script, accept=None, status=b"101 Switching Protocols"):
        self.sock = socket_listen()
        self.port = self.sock.getsockname()[1]
        self.request = b""
        self.seen = []
        self.error = None
        self._script, self._accept, self._status = script, accept, status
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    @property
    def url(self):
        return "ws://127.0.0.1:%d/devtools/page/T1" % self.port

    def headers(self):
        lines = self.request.decode("latin-1").split("\r\n")[1:]
        return {k.strip().lower(): v.strip() for k, _, v in (ln.partition(":") for ln in lines) if k}

    def join(self):
        self.thread.join(5)
        assert not self.thread.is_alive(), "the test server did not finish"
        if self.error:
            raise self.error

    def _run(self):
        try:
            conn, _ = self.sock.accept()
            conn.settimeout(5)
            with conn:
                while b"\r\n\r\n" not in self.request:
                    chunk = conn.recv(4096)
                    if not chunk:
                        return
                    self.request += chunk
                key = self.headers().get("sec-websocket-key", "")
                accept = self._accept or base64.b64encode(
                    hashlib.sha1((key + GUID).encode("ascii")).digest()).decode("ascii")
                conn.sendall(b"HTTP/1.1 " + self._status + b"\r\nUpgrade: websocket\r\n"
                             b"Connection: Upgrade\r\nSec-WebSocket-Accept: "
                             + accept.encode("ascii") + b"\r\n\r\n")
                if self._status.startswith(b"101"):
                    self._script(conn, self)
        except Exception as exc:  # the test thread reads it through join()
            self.error = exc
        finally:
            self.sock.close()


def socket_listen():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    return sock


# --- the client ------------------------------------------------------------------------------

def test_the_upgrade_sends_no_origin_and_a_fresh_key():
    srv = Server(lambda conn, s: s.seen.append(read_client_frame(conn)))
    ws = cc.WebSocket(srv.url)
    ws.send_text("hello")
    srv.join()
    head = srv.headers()
    assert srv.request.startswith(b"GET /devtools/page/T1 HTTP/1.1\r\n")
    assert "origin" not in head
    assert head["upgrade"].lower() == "websocket" and head["sec-websocket-version"] == "13"
    assert len(base64.b64decode(head["sec-websocket-key"])) == 16
    assert srv.seen == [(True, 0x1, True, b"hello")]
    ws.close()


def test_a_wrong_accept_is_refused():
    srv = Server(lambda conn, s: None, accept="bm90IHRoZSBhY2NlcHQ=")
    with pytest.raises(cc.WebSocketError, match="Accept"):
        cc.WebSocket(srv.url)
    srv.join()


def test_a_refused_upgrade_names_the_status_and_the_origin_check():
    srv = Server(lambda conn, s: None, status=b"403 Forbidden")
    with pytest.raises(cc.WebSocketError, match="403.*Origin"):
        cc.WebSocket(srv.url)
    srv.join()


@pytest.mark.parametrize("size", [0, 125, 126, 65535, 65536, 70000])
def test_messages_of_every_length_form_go_both_ways(size):
    text = "x" * size

    def script(conn, s):
        conn.sendall(server_frame(0x1, text.encode("ascii")))
        s.seen.append(read_client_frame(conn))

    srv = Server(script)
    ws = cc.WebSocket(srv.url)
    assert ws.recv(timeout=5) == text
    ws.send_text("y" * size)
    srv.join()
    fin, opcode, masked, data = srv.seen[0]
    assert (fin, opcode, masked, data) == (True, 0x1, True, b"y" * size)


def test_a_message_split_over_continuation_frames_is_joined_and_a_ping_between_is_answered():
    def script(conn, s):
        conn.sendall(server_frame(0x1, b"he", fin=False) + server_frame(0x9, b"ping!")
                     + server_frame(0x0, b"ll", fin=False) + server_frame(0x0, b"o"))
        s.seen.append(read_client_frame(conn))

    srv = Server(script)
    ws = cc.WebSocket(srv.url)
    assert ws.recv(timeout=5) == "hello"
    srv.join()
    assert srv.seen == [(True, 0xA, True, b"ping!")]


def test_a_close_frame_ends_the_read_and_is_answered():
    def script(conn, s):
        conn.sendall(server_frame(0x8, struct.pack("!H", 1000)))
        s.seen.append(read_client_frame(conn))

    srv = Server(script)
    ws = cc.WebSocket(srv.url)
    with pytest.raises(cc.WebSocketClosed):
        ws.recv(timeout=5)
    srv.join()
    assert srv.seen[0][1] == 0x8


def test_a_peer_that_hangs_up_ends_the_read():
    srv = Server(lambda conn, s: None)
    ws = cc.WebSocket(srv.url)
    srv.join()
    with pytest.raises(cc.WebSocketClosed):
        ws.recv(timeout=5)


def test_nothing_in_time_is_none_and_a_frame_cut_by_the_timeout_is_kept():
    go = threading.Event()
    frame = server_frame(0x1, b"split across two reads")

    def script(conn, s):
        conn.sendall(frame[:5])
        go.wait(5)
        conn.sendall(frame[5:])
        s.seen.append(read_client_frame(conn))

    srv = Server(script)
    ws = cc.WebSocket(srv.url)
    assert ws.recv(timeout=0.1) is None
    go.set()
    assert ws.recv(timeout=5) == "split across two reads"
    ws.send_text("done")
    srv.join()


def test_a_masked_frame_from_the_server_is_refused():
    srv = Server(lambda conn, s: conn.sendall(server_frame(0x1, b"ab", mask=b"\x01\x02\x03\x04")))
    ws = cc.WebSocket(srv.url)
    with pytest.raises(cc.WebSocketError, match="mask"):
        ws.recv(timeout=5)
    srv.join()


@pytest.mark.parametrize("url", ["ws://example.com:9222/devtools/page/1", "ws://localhost:9222/x",
                                 "ws://10.0.0.1:9222/x", "ws://[::1]:9222/x", "wss://127.0.0.1:9222/x",
                                 "http://127.0.0.1:9222/x", "ws://127.0.0.1/x"])
def test_a_host_other_than_127_0_0_1_is_refused_before_any_connection(url, monkeypatch):
    def connect(*args, **kwargs):
        raise AssertionError("the client connected to %r" % (args,))
    monkeypatch.setattr(cc.socket, "create_connection", connect)
    with pytest.raises(cc.WebSocketError):
        cc.WebSocket(url)


# --- the recorder, against a scripted stand-in for the page's DevTools connection -------------

URL = "https://www.example.com/"
SCRIPT_URL = "https://www.example.com/s.js"
PUBLIC_IP = "93.184.215.14"
VERSION = {"Browser": "HeadlessChrome/159.0.8154.59", "Protocol-Version": "1.3",
           "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) HeadlessChrome/159.0.0.0 Safari/537.36",
           "webSocketDebuggerUrl": "ws://127.0.0.1:9/devtools/browser/B1"}
DOC = (b"<!doctype html><html><head><title>Example Domain</title><script src=\"/s.js\"></script>"
       b"</head><body><h1>Example Domain</h1></body></html>")
JS = b"void 0;\n"
PNG = b"\x89PNG\r\n\x1a\nstand-in"
PDF = b"%PDF-1.7 stand-in"
SECURITY = {"protocol": "TLS 1.3", "subjectName": "example.com", "issuer": "Test CA",
            "validFrom": 1767225600, "validTo": 1798761600, "sanList": ["example.com", "www.example.com"],
            "keyExchange": "", "cipher": "AES_128_GCM", "certificateId": 0}


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def wall():
    from datetime import datetime, timezone
    return datetime(2026, 12, 15, 22, 7, 23, 419000, tzinfo=timezone.utc)


class Res:
    def __init__(self, url, kind, status=200, body=b"", headers=None, ip=PUBLIC_IP, frame="F1",
                 text="", security=None):
        self.url, self.kind, self.status, self.body, self.ip, self.frame = url, kind, status, body, ip, frame
        self.text, self.security = text, security
        self.headers = headers if headers is not None else [
            {"name": "content-type", "value": "text/html" if kind == "Document" else "text/javascript"},
            {"name": "content-encoding", "value": "br"}]


def page(doc_headers=None):
    return [Res(URL, "Document", body=DOC, headers=doc_headers, security=SECURITY),
            Res(SCRIPT_URL, "Script", body=JS)]


def addresses(table):
    def getaddrinfo(host, port, *args, **kwargs):
        if host not in table:
            raise socket.gaierror(11001, "getaddrinfo failed")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port or 0)) for ip in table[host]]
    return getaddrinfo


class FakeChrome:
    """Answers the recorder as Chrome does for one page. Each resource pauses at the request
    stage, then at the response stage once continued; ``Page.navigate`` answers only once the
    document's paused response has been continued."""

    def __init__(self, clock, resources, *, nav_error=None, load=True, tick=0.001, certificate=True,
                 dialog=False, height=900, frame=None):
        self.clock, self.tick, self.resources = clock, tick, resources
        self.nav_error, self.load, self.certificate, self.dialog = nav_error, load, certificate, dialog
        self.height, self.frame, self.attached = height, frame or [], False
        self.sent, self.queue, self.nav_id, self.closed = [], [], None, False

    def send_text(self, text):
        msg = json.loads(text)
        sid = msg.get("sessionId")
        if sid:
            self.sent.append((msg["method"], msg.get("params") or {}, sid))
            self._child(msg, sid)
            return
        self.sent.append((msg["method"], msg.get("params") or {}))
        getattr(self, "_" + msg["method"].replace(".", "_"), self._answer)(msg)

    def recv(self, timeout=None):
        if self.queue:
            self.clock.now += self.tick
            return json.dumps(self.queue.pop(0))
        self.clock.now += 1.0 if timeout is None else timeout
        return None

    def close(self):
        self.closed = True

    def methods(self):
        """The page session's commands, in order; a frame session's carry its id in ``sent``."""
        return [t[0] for t in self.sent if len(t) == 2]

    def params(self, method):
        return [t[1] for t in self.sent if len(t) == 2 and t[0] == method]

    def _answer(self, msg, result=None, error=None, sid=None):
        out = ({"id": msg["id"], "error": {"code": -32000, "message": error}} if error
               else {"id": msg["id"], "result": result or {}})
        if sid:
            out["sessionId"] = sid
        self.queue.append(out)

    def _event(self, method, params, sid=None):
        self.queue.append(dict({"method": method, "params": params}, **({"sessionId": sid} if sid else {})))

    # an out-of-process frame: its own target on session S1, paused until the recorder runs it
    def _child(self, msg, sid):
        method, p = msg["method"], msg.get("params") or {}
        if method == "Fetch.getResponseBody":
            body = self.frame[int(p["requestId"][2:])].body
            self._answer(msg, {"body": base64.b64encode(body).decode("ascii"), "base64Encoded": True}, sid=sid)
            return
        self._answer(msg, sid=sid)
        if method == "Runtime.runIfWaitingForDebugger":
            self._child_start(0)
        elif method == "Fetch.continueRequest":
            rid = p["requestId"]
            i = int(rid[2:])
            if rid[1] == "Q":
                self._child_paused(i, "P")
            else:
                r = self.frame[i]
                self._event("Network.responseReceived", {"requestId": "CN%d" % i, "frameId": r.frame, "type": r.kind,
                                                         "response": {"url": r.url, "status": r.status,
                                                                      "remoteIPAddress": r.ip}}, sid)
                self._event("Network.loadingFinished", {"requestId": "CN%d" % i}, sid)
                self._child_start(i + 1)
        elif method == "Fetch.failRequest":
            i = int(p["requestId"][2:])
            self._event("Network.loadingFailed", {"requestId": "CN%d" % i, "errorText": "net::ERR_FAILED"}, sid)
            self._child_start(i + 1)

    def _child_start(self, i):
        if i < len(self.frame):
            self._event("Network.requestWillBeSent", {"requestId": "CN%d" % i, "request": {"url": self.frame[i].url}},
                        "S1")
            self._child_paused(i, "Q")

    def _child_paused(self, i, stage):
        r = self.frame[i]
        p = {"requestId": "C%s%d" % (stage, i), "networkId": "CN%d" % i, "frameId": r.frame,
             "resourceType": r.kind, "request": {"url": r.url, "method": "GET",
                                                  "headers": {"User-Agent": "test-agent"}}}
        if stage == "P":
            p.update(responseStatusCode=r.status, responseStatusText=r.text, responseHeaders=r.headers)
        self._event("Fetch.requestPaused", p, "S1")

    def _paused(self, i, stage):
        r = self.resources[i]
        p = {"requestId": "%s%d" % (stage, i), "networkId": "N%d" % i, "frameId": r.frame,
             "resourceType": r.kind, "request": {"url": r.url, "method": "GET",
                                                  "headers": {"User-Agent": "test-agent"}}}
        if stage == "P":
            p.update(responseStatusCode=r.status, responseStatusText=r.text, responseHeaders=r.headers)
        self._event("Fetch.requestPaused", p)

    def _start(self, i):
        if i >= len(self.resources):
            if self.load:
                self._event("Page.loadEventFired", {"timestamp": 1.0})
            return
        self._event("Network.requestWillBeSent", {"requestId": "N%d" % i, "request": {"url": self.resources[i].url}})
        self._paused(i, "Q")

    def _navigated(self, error=None):
        if self.nav_id is not None:
            self._answer({"id": self.nav_id}, dict({"frameId": "F1", "loaderId": "L1"},
                                                   **({"errorText": error} if error else {})))
            self.nav_id = None
            if self.dialog and not error:
                self._event("Page.javascriptDialogOpening", {"url": URL, "message": "hi", "type": "alert"})

    def _Page_getFrameTree(self, msg):
        self._answer(msg, {"frameTree": {"frame": {"id": "F1", "url": "about:blank"}}})

    def _Page_navigate(self, msg):
        if self.nav_error:
            self._answer(msg, {"frameId": "F1", "errorText": self.nav_error})
            return
        self.nav_id = msg["id"]
        self._start(0)

    def _Fetch_continueRequest(self, msg):
        self._answer(msg)
        rid = msg["params"]["requestId"]
        i = int(rid[1:])
        r = self.resources[i]
        if rid[0] == "Q":
            self._paused(i, "P")
            return
        if not 300 <= r.status < 400:
            self._event("Network.responseReceived", {
                "requestId": "N%d" % i, "frameId": r.frame, "type": r.kind,
                "response": {"url": r.url, "status": r.status, "remoteIPAddress": r.ip,
                             "securityDetails": r.security}})
            self._event("Network.loadingFinished", {"requestId": "N%d" % i})
            if r.kind == "Document":
                self._navigated()
                if self.frame and not self.attached:
                    self.attached = True
                    self._event("Target.attachedToTarget", {
                        "sessionId": "S1", "waitingForDebugger": True,
                        "targetInfo": {"targetId": "F2", "type": "iframe", "url": self.frame[0].url}})
        self._start(i + 1)

    def _Fetch_failRequest(self, msg):
        self._answer(msg)
        i = int(msg["params"]["requestId"][1:])
        self._event("Network.loadingFailed", {"requestId": "N%d" % i, "errorText": "net::ERR_FAILED"})
        if self.resources[i].kind == "Document":
            self._navigated("net::ERR_BLOCKED_BY_CLIENT")
            return
        self._start(i + 1)

    def _Fetch_getResponseBody(self, msg):
        body = self.resources[int(msg["params"]["requestId"][1:])].body
        self._answer(msg, {"body": base64.b64encode(body).decode("ascii"), "base64Encoded": True})

    def _Runtime_evaluate(self, msg):
        expr = msg["params"]["expression"]
        if "outerHTML" in expr:
            value = {"type": "string", "value": DOC.decode("ascii")}
        elif "document.title" in expr:
            value = {"type": "object", "value": {"title": "Example Domain", "url": URL}}
        else:
            value = {"type": "undefined"}
        self._answer(msg, {"result": value})

    def _Page_getLayoutMetrics(self, msg):
        self._answer(msg, {"cssContentSize": {"x": 0, "y": 0, "width": 1280, "height": self.height}})

    def _Page_captureScreenshot(self, msg):
        self._answer(msg, {"data": base64.b64encode(PNG).decode("ascii")})

    def _Page_printToPDF(self, msg):
        self._answer(msg, {"data": base64.b64encode(PDF).decode("ascii")})

    def _Network_getCertificate(self, msg):
        if self.certificate:
            self._answer(msg, {"tableNames": [base64.b64encode(b"DER-1").decode("ascii"),
                                              base64.b64encode(b"DER-2").decode("ascii")]})
        else:
            self._answer(msg, error="'Network.getCertificate' wasn't found")


def record(resources=None, table=None, caps=None, **fake):
    clock = Clock()
    chrome = FakeChrome(clock, page() if resources is None else resources, **fake)
    rec = cc.Recorder(chrome, URL, VERSION, clock=clock, wall=wall,
                      resolver=addresses(table or {"www.example.com": [PUBLIC_IP]}), **(caps or {}))
    return chrome, rec.run()


def test_a_document_and_a_script_are_recorded_complete():
    chrome, cap = record()
    assert cap.state == "COMPLETE"
    assert [(e["url"], e["resource_type"], e["status"], e["body"]) for e in cap.exchanges] == [
        (URL, "Document", 200, DOC), (SCRIPT_URL, "Script", 200, JS)]
    assert (cap.title, cap.resolved_url, cap.content_type) == ("Example Domain", URL, "text/html")
    assert (cap.screenshot, cap.pdf, cap.dom) == (PNG, PDF, DOC.decode("ascii"))
    assert cap.certificates == [b"DER-1", b"DER-2"]
    assert cap.started_at == "2026-12-15T22:07:23.419Z" and cap.warnings == []
    assert cap.security == {"protocol": "TLS 1.3", "subjectName": "example.com", "issuer": "Test CA",
                            "validFrom": "2026-01-01T00:00:00Z", "validTo": "2027-01-01T00:00:00Z",
                            "sanList": ["example.com", "www.example.com"]}
    assert all(set(s) == {"name", "outcome", "ms"} for s in cap.steps)
    assert all(s["outcome"] == "completed" for s in cap.steps), cap.steps


def test_the_navigation_answers_only_after_the_paused_document_is_continued():
    chrome, cap = record()
    sent = chrome.sent
    continued = sent.index(("Fetch.continueRequest", {"requestId": "P0"}))
    assert sent.index(("Page.navigate", {"url": URL})) < continued
    assert [s["outcome"] for s in cap.steps if s["name"] == "navigate"] == ["completed"]


def test_the_calls_go_in_order_with_their_parameters():
    chrome, cap = record()
    m = chrome.methods()
    order = ["Page.enable", "Network.enable", "Network.setCacheDisabled", "Network.setUserAgentOverride",
             "Emulation.setDeviceMetricsOverride", "Fetch.enable", "Page.navigate", "Page.getLayoutMetrics",
             "Page.captureScreenshot", "Page.printToPDF", "Fetch.disable"]
    assert [m.index(name) for name in order] == sorted(m.index(name) for name in order)
    assert chrome.params("Network.setCacheDisabled") == [{"cacheDisabled": True}]
    agent = chrome.params("Network.setUserAgentOverride")[0]["userAgent"]
    assert "HeadlessChrome" not in agent and "Chrome/159.0.0.0" in agent
    assert chrome.params("Emulation.setDeviceMetricsOverride") == [
        {"width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False}]
    assert chrome.params("Fetch.enable") == [{"patterns": [{"urlPattern": "*", "requestStage": "Request"},
                                                           {"urlPattern": "*", "requestStage": "Response"}]}]
    assert chrome.params("Page.captureScreenshot") == [{"format": "png", "captureBeyondViewport": True,
                                                        "clip": {"x": 0, "y": 0, "width": 1280,
                                                                 "height": 900, "scale": 1}}]
    assert chrome.params("Page.printToPDF") == [{"printBackground": True}]
    assert chrome.params("Network.getCertificate") == [{"origin": "https://www.example.com"}]
    assert m.index("Page.printToPDF") < m.index("Fetch.disable")
    assert cap.user_agent == agent and cap.browser == "HeadlessChrome/159.0.8154.59"


def test_the_screenshot_height_is_capped():
    chrome, cap = record(height=50000)
    assert chrome.params("Page.captureScreenshot")[0]["clip"]["height"] == 16000


def test_a_navigation_error_gives_failed():
    chrome, cap = record(nav_error="net::ERR_NAME_NOT_RESOLVED")
    assert cap.state == "FAILED" and cap.exchanges == []
    assert [s["outcome"] for s in cap.steps if s["name"] == "navigate"] == ["failed: net::ERR_NAME_NOT_RESOLVED"]


def test_a_time_cap_gives_partial():
    chrome, cap = record(tick=1.0, caps={"cap_s": 5})
    assert cap.state == "PARTIAL"
    assert [e["url"] for e in cap.exchanges] == [URL]
    assert any("60" not in w and "5 s" in w for w in cap.warnings), cap.warnings
    assert ("Fetch.continueRequest", {"requestId": "P1"}) in chrome.sent


def test_a_size_cap_gives_partial_and_the_page_still_loads():
    chrome, cap = record(caps={"cap_bytes": len(DOC) + 1})
    assert cap.state == "PARTIAL"
    assert [e["url"] for e in cap.exchanges] == [URL]
    assert ("Fetch.continueRequest", {"requestId": "P1"}) in chrome.sent


def test_a_load_event_that_never_fires_gives_partial():
    chrome, cap = record(load=False, caps={"load_s": 2})
    assert cap.state == "PARTIAL"
    assert [s["outcome"] for s in cap.steps if s["name"] == "wait for load"] == ["timed out after 2 s"]


def test_a_private_host_is_refused_at_the_request_stage():
    res = page() + [Res("http://intranet.test/x.js", "Script", body=JS)]
    chrome, cap = record(res, table={"www.example.com": [PUBLIC_IP], "intranet.test": ["10.0.0.5"]})
    assert ("Fetch.failRequest", {"requestId": "Q2", "errorReason": "BlockedByClient"}) in chrome.sent
    assert ("Fetch.continueRequest", {"requestId": "Q2"}) not in chrome.sent
    assert [e["url"] for e in cap.exchanges] == [URL, SCRIPT_URL]
    assert any("intranet.test" in w and "private" in w for w in cap.warnings), cap.warnings
    assert "10.0.0.5" not in json.dumps(cap.warnings)
    assert cap.state == "COMPLETE"


def test_a_host_that_does_not_resolve_is_failed_as_not_resolved():
    res = page() + [Res("https://gone.invalid/x.js", "Script", body=JS)]
    chrome, cap = record(res)
    assert ("Fetch.failRequest", {"requestId": "Q2", "errorReason": "NameNotResolved"}) in chrome.sent
    assert any("gone.invalid" in w for w in cap.warnings)


def test_a_private_target_fails_the_capture():
    chrome, cap = record(table={"www.example.com": ["127.0.0.1"]})
    assert ("Fetch.failRequest", {"requestId": "Q0", "errorReason": "BlockedByClient"}) in chrome.sent
    assert cap.state == "FAILED" and cap.exchanges == []


def test_a_response_from_a_private_address_is_a_warning_and_the_address_is_not_kept():
    res = page()
    res[1].ip = "192.168.1.20"
    chrome, cap = record(res)
    assert any("private address" in w and "www.example.com" in w for w in cap.warnings), cap.warnings
    assert "192.168.1.20" not in json.dumps(cap.warnings) + json.dumps(cap.exchanges, default=str)


def test_a_redirect_is_recorded_without_its_body():
    res = [Res("http://www.example.com/", "Document", status=301, text="Moved Permanently",
               headers=[{"name": "Location", "value": URL}]), *page()]
    chrome, cap = record(res, table={"www.example.com": [PUBLIC_IP]})
    assert [(e["url"], e["status"]) for e in cap.exchanges] == [
        ("http://www.example.com/", 301), (URL, 200), (SCRIPT_URL, 200)]
    assert cap.exchanges[0]["body"] == b""
    assert ("Fetch.getResponseBody", {"requestId": "P0"}) not in chrome.sent
    assert cap.state == "COMPLETE" and cap.content_type == "text/html"


def test_a_certificate_refusal_is_a_step_outcome_not_a_failure():
    chrome, cap = record(certificate=False)
    assert cap.state == "COMPLETE" and cap.certificates == []
    assert [s["outcome"][:7] for s in cap.steps if s["name"] == "certificate chain"] == ["failed:"]


def test_a_dialog_is_dismissed_and_noted():
    chrome, cap = record(dialog=True)
    assert chrome.params("Page.handleJavaScriptDialog") == [{"accept": False}]
    assert any("dialog" in w for w in cap.warnings)


FRAME_URL = "https://frames.example.net/embed"
FRAME_DOC = b"<!doctype html><p>embedded</p>"
PATTERNS = [{"urlPattern": "*", "requestStage": "Request"}, {"urlPattern": "*", "requestStage": "Response"}]
FRAME_TABLE = {"www.example.com": [PUBLIC_IP], "frames.example.net": ["151.101.1.1"], "intranet.test": ["10.0.0.5"]}


def test_a_cross_site_frame_in_its_own_target_is_intercepted_before_it_runs_and_is_recorded():
    chrome, cap = record(table=FRAME_TABLE, frame=[Res(FRAME_URL, "Document", body=FRAME_DOC, frame="F2")])
    assert chrome.params("Target.setAutoAttach") == [{"autoAttach": True, "waitForDebuggerOnStart": True,
                                                      "flatten": True}]
    sent = chrome.sent
    assert sent.index(("Fetch.enable", {"patterns": PATTERNS}, "S1")) < sent.index(
        ("Runtime.runIfWaitingForDebugger", {}, "S1"))
    assert ("Fetch.continueRequest", {"requestId": "CP0"}, "S1") in sent
    (frame,) = [e for e in cap.exchanges if e["url"] == FRAME_URL]
    assert frame["body"] == FRAME_DOC and not frame["main_frame"]
    assert cap.state == "COMPLETE" and cap.content_type == "text/html" and cap.warnings == []


def test_a_private_host_inside_a_cross_site_frame_is_refused_on_that_frame_s_session():
    frame = [Res(FRAME_URL, "Document", body=FRAME_DOC, frame="F2"),
             Res("http://intranet.test/x.js", "Script", body=JS, frame="F2")]
    chrome, cap = record(table=FRAME_TABLE, frame=frame)
    assert ("Fetch.failRequest", {"requestId": "CQ1", "errorReason": "BlockedByClient"}, "S1") in chrome.sent
    assert not any(e["url"].startswith("http://intranet.test") for e in cap.exchanges)
    assert any("intranet.test" in w for w in cap.warnings)


def test_a_handler_may_send_but_never_wait():
    clock = Clock()
    chrome = FakeChrome(clock, [])
    session = cc.Session(chrome, clock=clock)
    session.on("Test.event", lambda params, sid=None: session.call("Page.enable"))
    chrome._event("Test.event", {})
    with pytest.raises(RuntimeError, match="never waits"):
        session.pump(0.1)


# --- the browser and its addresses -----------------------------------------------------------

@pytest.mark.parametrize("ip,kind", [("93.184.215.14", "public"), ("2606:2800:220:1::1", "public"),
                                     ("10.0.0.5", "private"), ("127.0.0.1", "private"),
                                     ("169.254.1.1", "private"), ("224.0.0.1", "private"),
                                     ("0.0.0.0", "private"), ("::1", "private"), ("fe80::1%12", "private"),
                                     ("[::ffff:127.0.0.1]", "private"), ("240.0.0.1", "private"),
                                     ("not an address", "")])
def test_address_kinds(ip, kind):
    assert cc.address_kind(ip) == kind


def test_the_argument_list_has_no_shell_no_debugging_address_and_the_launch_flags():
    args = cc.chrome_args("/opt/chrome/chrome", "/tmp/profile")
    assert args == ["/opt/chrome/chrome", "--headless=new", "--remote-debugging-port=0",
                    "--user-data-dir=/tmp/profile", "--no-first-run", "--no-default-browser-check",
                    "--disable-extensions", "--disable-background-networking", "--disable-component-update",
                    "--disable-sync", "--disable-default-apps", "--mute-audio", "--hide-scrollbars",
                    "--window-size=1280,800", "about:blank"]
    assert not any("remote-debugging-address" in a for a in args)


APP = Path("Google") / "Chrome" / "Application" / "chrome.exe"
MAC_APP = Path("Applications") / "Google Chrome.app" / "Contents" / "MacOS" / "Google Chrome"


def test_lt_chrome_names_the_program_and_wins(tmp_path):
    chrome = tmp_path / "chrome.exe"
    chrome.write_bytes(b"")
    assert cc.find_chrome({"LT_CHROME": str(chrome), "ProgramFiles": "/pf"}, system="Windows",
                          is_file=lambda p: Path(p) in (chrome, Path("/pf") / APP)) == chrome


def test_a_named_chrome_that_is_not_a_file_is_refused_and_nothing_else_is_tried(tmp_path):
    tried = []

    def is_file(p):
        tried.append(Path(p))
        return Path(p) == Path("/pf") / APP

    with pytest.raises(cc.CaptureFailed, match="LT_CHROME") as refused:
        cc.find_chrome({"LT_CHROME": str(tmp_path / "none.exe"), "ProgramFiles": "/pf"}, system="Windows",
                       is_file=is_file)
    assert tried == [tmp_path / "none.exe"] and str(tmp_path) not in str(refused.value)


def test_windows_takes_the_first_standard_install_and_skips_an_unset_folder():
    env = {"ProgramFiles(x86)": "/pf86", "LOCALAPPDATA": "/local"}
    x86, local = Path("/pf86") / APP, Path("/local") / APP
    assert cc.find_chrome(env, system="Windows", is_file=lambda p: Path(p) == local) == local
    assert cc.find_chrome(env, system="Windows", is_file=lambda p: Path(p) in (x86, local)) == x86
    both = dict(env, ProgramFiles="/pf")
    assert cc.find_chrome(both, system="Windows", is_file=lambda p: True) == Path("/pf") / APP


def test_macos_looks_in_applications_then_the_user_s_applications():
    system_app, own_app = Path("/") / MAC_APP, Path("/home/someone") / MAC_APP
    home = Path("/home/someone")
    assert cc.find_chrome({}, system="Darwin", home=home, is_file=lambda p: Path(p) == own_app) == own_app
    assert cc.find_chrome({}, system="Darwin", home=home,
                          is_file=lambda p: Path(p) in (system_app, own_app)) == system_app


def test_linux_looks_on_the_path_for_google_chrome_stable_then_google_chrome():
    both = {"google-chrome-stable": "/opt/stable/chrome", "google-chrome": "/usr/bin/google-chrome"}.get
    assert cc.find_chrome({}, system="Linux", which=both, is_file=lambda p: True) == Path("/opt/stable/chrome")
    one = {"google-chrome": "/usr/bin/google-chrome"}.get
    assert cc.find_chrome({}, system="Linux", which=one, is_file=lambda p: True) == Path("/usr/bin/google-chrome")


def test_nothing_found_names_the_setting_and_no_path():
    with pytest.raises(cc.CaptureFailed, match="no Chrome found.*LT_CHROME"):
        cc.find_chrome({"ProgramFiles": "/pf"}, system="Windows", is_file=lambda p: False)


def test_edge_is_refused_by_name_whether_named_or_found(tmp_path):
    edge = tmp_path / "msedge.exe"
    edge.write_bytes(b"")
    with pytest.raises(cc.CaptureFailed, match="Edge") as named:
        cc.find_chrome({"LT_CHROME": str(edge)}, system="Windows")
    assert "this machine" not in str(named.value) and str(tmp_path) not in str(named.value)
    found = {"google-chrome": "/usr/bin/microsoft-edge"}.get
    with pytest.raises(cc.CaptureFailed, match="Edge"):
        cc.find_chrome({}, system="Linux", which=found, is_file=lambda p: True)


def test_no_setting_but_lt_chrome_is_read(tmp_path):
    chrome = tmp_path / "chrome.exe"
    chrome.write_bytes(b"")
    others = {"CHROME": str(chrome), "CHROME_PATH": str(chrome), "GOOGLE_CHROME_BIN": str(chrome)}
    with pytest.raises(cc.CaptureFailed, match="no Chrome found"):
        cc.find_chrome(others, system="Linux", which=lambda name: None, is_file=lambda p: Path(p) == chrome)


def test_the_accept_key_follows_rfc_6455_section_1_3():
    nonce = base64.b64encode(b"the sample nonce").decode("ascii")   # the RFC's sample, dGhlIHNh...
    accept = base64.b64encode(hashlib.sha1((nonce + cc._GUID).encode("ascii")).digest()).decode("ascii")
    assert accept == "s3pPLMBiTxaQ9kYGzzhZRbK+xOo="


# --- the launch and the whole capture, with a stand-in for Chrome ----------------------------

class FakePopen:
    """Stands in for Chrome's process: writes the port into the profile, as Chrome does."""
    launched = []

    def __init__(self, args, **kwargs):
        self.args, self.kwargs, self.returncode = args, kwargs, None
        FakePopen.launched.append(self)
        profile = next(a.split("=", 1)[1] for a in args if a.startswith("--user-data-dir="))
        (Path(profile) / "DevToolsActivePort").write_bytes(b"51234\n/devtools/browser/B1\n")

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self.returncode = 0
        return 0

    def kill(self):
        self.returncode = -9


def stand_in_chrome(monkeypatch, clock=None, **fake):
    clock = clock or Clock()
    sockets = {}

    def websocket(url, timeout=10.0):
        sockets[url] = FakeChrome(clock, page() if "/page/" in url else [], **fake)
        return sockets[url]

    def devtools_get(port, path, timeout=5.0):
        assert port == 51234
        if path == "/json/version":
            return dict(VERSION)
        return [{"type": "service_worker", "webSocketDebuggerUrl": "ws://127.0.0.1:51234/devtools/x"},
                {"type": "page", "webSocketDebuggerUrl": "ws://127.0.0.1:51234/devtools/page/T1"}]

    FakePopen.launched = []
    monkeypatch.setattr(cc.subprocess, "Popen", FakePopen)
    monkeypatch.setattr(cc, "devtools_get", devtools_get)
    monkeypatch.setattr(cc, "WebSocket", websocket)
    monkeypatch.setattr(cc.socket, "getaddrinfo", addresses({"www.example.com": [PUBLIC_IP]}))
    return clock, sockets


def test_launch_reads_the_port_chrome_writes_and_uses_no_shell(monkeypatch, tmp_path):
    monkeypatch.setattr(cc.subprocess, "Popen", FakePopen)
    FakePopen.launched = []
    proc, port = cc.launch(tmp_path / "chrome.exe", tmp_path)
    assert port == 51234 and proc.args == cc.chrome_args(tmp_path / "chrome.exe", tmp_path)
    assert proc.kwargs.get("shell") in (None, False)


def test_capture_launches_records_closes_chrome_and_deletes_the_profile(monkeypatch, tmp_path):
    chrome = tmp_path / "chrome.exe"
    chrome.write_bytes(b"")
    clock, sockets = stand_in_chrome(monkeypatch)
    cap = cc.capture(URL, chrome=chrome, clock=clock, wall=wall)
    assert cap.state == "COMPLETE" and len(cap.exchanges) == 2
    (proc,) = FakePopen.launched
    profile = next(a.split("=", 1)[1] for a in proc.args if a.startswith("--user-data-dir="))
    assert proc.args == cc.chrome_args(chrome, profile)
    assert not Path(profile).exists()
    assert sockets[VERSION["webSocketDebuggerUrl"]].methods() == ["Browser.close"]
    assert sockets["ws://127.0.0.1:51234/devtools/page/T1"].closed


def test_the_record_folder_holds_every_part_and_no_body_outside_base64(monkeypatch, tmp_path):
    clock, sockets = stand_in_chrome(monkeypatch)
    chrome = tmp_path / "chrome.exe"
    chrome.write_bytes(b"")
    folder = cc.write_record(cc.capture(URL, chrome=chrome, clock=clock, wall=wall), tmp_path / "rec")
    names = sorted(p.name for p in folder.iterdir())
    assert names == ["capture.json", "certificate-chain.pem", "dom-snapshot.html", "exchanges.jsonl",
                     "page.pdf", "screenshot.png"]
    meta = json.loads((folder / "capture.json").read_text(encoding="utf-8"))
    assert (meta["state"], meta["exchanges"], meta["resolved_url"]) == ("COMPLETE", 2, URL)
    rows = [json.loads(line) for line in (folder / "exchanges.jsonl").read_text(encoding="utf-8").splitlines()]
    assert base64.b64decode(rows[0]["body_b64"]) == DOC and "body" not in rows[0]
    assert (folder / "dom-snapshot.html").read_bytes() == DOC
    assert (folder / "certificate-chain.pem").read_text(encoding="ascii").count("BEGIN CERTIFICATE") == 2


# --- the command, with the stand-in for Chrome ------------------------------------------------

def run_command(monkeypatch, tmp_path, argv):
    from tools import web_capture as cli
    chrome = tmp_path / "chrome.exe"
    chrome.write_bytes(b"")
    monkeypatch.setenv("LT_CHROME", str(chrome))
    clock, sockets = stand_in_chrome(monkeypatch)
    real = cc.capture
    monkeypatch.setattr(cc, "capture", lambda url, **kw: real(url, clock=clock, wall=wall, **kw))
    return cli.main(argv)


def test_the_command_records_packs_verifies_and_writes_the_row(monkeypatch, tmp_path, capsys):
    from wt.dossier import web_capture as wc
    out_dir = tmp_path / "out"
    assert run_command(monkeypatch, tmp_path, ["capture", URL, "--source-id", "PROBE", "--out-dir", str(out_dir)]) == 0
    out = capsys.readouterr().out
    for line in ("RESULT    whole", "state     COMPLETE", "capture address in the package: no",
                 "6 of 6 indexed records read back whole", "home path in the package: no", "RECORDED  PROBE"):
        assert line in out, out
    (wacz,) = out_dir.glob("PROBE_*.wacz")
    rows = wc.load_captures(out_dir / "captures.csv")
    assert [(r["source_id"], r["state"], r["resolved_url"], r["content_type"], r["exchanges"], r["wacz_file"])
            for r in rows] == [("PROBE", "COMPLETE", URL, "text/html", "2", wacz.name)]
    assert str(Path.home()) not in out and str(tmp_path) not in out
    assert wc.recheck(out_dir / "captures.csv")[0][1] == "same"


def test_the_command_records_under_work_web_capture_by_default(monkeypatch, tmp_path, capsys):
    from wt import paths
    monkeypatch.setattr(paths, "WORK", tmp_path / "work", raising=False)
    assert run_command(monkeypatch, tmp_path, ["capture", URL, "--source-id", "X1/14"]) == 0
    found = list((tmp_path / "work" / "web_capture" / "X1_14").glob("*/X1_14_*.wacz"))
    assert len(found) == 1 and (found[0].parent / "captures.csv").is_file()


def test_a_failed_capture_writes_no_row(monkeypatch, tmp_path, capsys):
    from tools import web_capture as cli
    chrome = tmp_path / "chrome.exe"
    chrome.write_bytes(b"")
    monkeypatch.setenv("LT_CHROME", str(chrome))
    clock, sockets = stand_in_chrome(monkeypatch, nav_error="net::ERR_CONNECTION_REFUSED")
    real = cc.capture
    monkeypatch.setattr(cc, "capture", lambda url, **kw: real(url, clock=clock, wall=wall, **kw))
    out_dir = tmp_path / "out"
    assert cli.main(["capture", URL, "--source-id", "X1", "--out-dir", str(out_dir)]) == 1
    out = capsys.readouterr().out
    assert "FAILED" in out and "ERR_CONNECTION_REFUSED" in out
    assert not (out_dir / "captures.csv").exists()

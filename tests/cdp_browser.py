"""Minimal pure-stdlib Chrome DevTools Protocol (CDP) driver for real browser UI tests."""

import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Optional
import urllib.request


CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def _ws_handshake(sock: socket.socket, host: str, port: int, path: str) -> bytes:
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    req = (
        f"GET {path} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Sec-WebSocket-Version: 13\r\n\r\n"
    ).encode("ascii")
    sock.sendall(req)

    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = sock.recv(4096)
        if not chunk:
            raise RuntimeError("WebSocket handshake closed prematurely")
        buf += chunk
    raw_headers, rest = buf.split(b"\r\n\r\n", 1)
    header_part = raw_headers.decode("latin-1")
    status_line = header_part.splitlines()[0] if header_part else ""
    if " 101 " not in status_line:
        raise RuntimeError(f"WebSocket handshake failed: {header_part}")

    expected_accept = base64.b64encode(
        hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
    ).decode("ascii")
    if expected_accept not in header_part:
        raise RuntimeError("Invalid Sec-WebSocket-Accept header")
    return rest


class _SimpleWS:
    def __init__(self, url: str) -> None:
        # ws://127.0.0.1:PORT/devtools/page/ID
        without_scheme = url[len("ws://") :]
        host_port, path = without_scheme.split("/", 1)
        host, port_s = host_port.split(":")
        port = int(port_s)
        self.sock = socket.create_connection((host, port), timeout=15)
        self._rx_buf = _ws_handshake(self.sock, host, port, "/" + path)

    def _recv_exact(self, n: int) -> bytes:
        while len(self._rx_buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("WebSocket closed")
            self._rx_buf += chunk
        out = self._rx_buf[:n]
        self._rx_buf = self._rx_buf[n:]
        return out

    def send_text(self, text: str) -> None:
        data = text.encode("utf-8")
        mask_key = os.urandom(4)
        header = bytearray([0x81])
        length = len(data)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask_key)
        masked = bytes(b ^ mask_key[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def recv_text(self) -> str:
        while True:
            b1, b2 = self._recv_exact(2)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask_key = self._recv_exact(4) if masked else b""
            payload = self._recv_exact(length)
            if masked:
                payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:  # close
                raise EOFError("WebSocket close frame")
            if opcode == 0x9:  # ping
                continue
            if opcode in (0x1, 0x2):
                return payload.decode("utf-8")

    def close(self) -> None:
        try:
            self.sock.close()
        except Exception:
            pass


class CDPBrowser:
    """Headless Google Chrome controller for automated E2E UI verification."""

    def __init__(self) -> None:
        self.user_data_dir = Path(tempfile.mkdtemp(prefix="cdp_chrome_"))
        self.proc: Optional[subprocess.Popen] = None
        self.ws: Optional[_SimpleWS] = None
        self._cmd_id = 0
        self.console_errors: List[str] = []
        self.page_errors: List[str] = []

    def __enter__(self) -> "CDPBrowser":
        self.start()
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def start(self) -> None:
        if not Path(CHROME_PATH).exists():
            raise RuntimeError(f"Google Chrome not found at {CHROME_PATH}")

        # Pick free debugging port
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            debug_port = s.getsockname()[1]

        self.proc = subprocess.Popen(
            [
                CHROME_PATH,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                f"--remote-debugging-port={debug_port}",
                f"--user-data-dir={self.user_data_dir}",
                "--window-size=1280,860",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        ws_url = None
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json/list", timeout=1) as resp:
                    targets = json.loads(resp.read().decode("utf-8"))
                    page = next((t for t in targets if t.get("type") == "page"), None)
                    if page and page.get("webSocketDebuggerUrl"):
                        ws_url = page["webSocketDebuggerUrl"]
                        break
            except Exception:
                time.sleep(0.15)

        if not ws_url:
            raise RuntimeError("Failed to connect to headless Chrome DevTools endpoint")

        self.ws = _SimpleWS(ws_url)
        self.send("Page.enable")
        self.send("Runtime.enable")
        self.send("DOM.enable")

    def close(self) -> None:
        if self.ws:
            self.ws.close()
            self.ws = None
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None
        shutil.rmtree(self.user_data_dir, ignore_errors=True)

    def send(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        assert self.ws is not None
        self._cmd_id += 1
        cid = self._cmd_id
        self.ws.send_text(json.dumps({"id": cid, "method": method, "params": params or {}}))

        while True:
            msg = json.loads(self.ws.recv_text())
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error for {method}: {msg['error']}")
                return msg.get("result", {})
            event = msg.get("method")
            if event == "Runtime.exceptionThrown":
                details = msg["params"].get("exceptionDetails", {})
                self.page_errors.append(details.get("text", str(details)))
            elif event == "Runtime.consoleAPICalled":
                if msg["params"].get("type") == "error":
                    args = [a.get("value") or a.get("description") or "" for a in msg["params"].get("args", [])]
                    self.console_errors.append(" ".join(str(x) for x in args))

    def navigate(self, url: str) -> None:
        self.send("Page.navigate", {"url": url})
        self.wait_for("document.readyState === 'complete'")

    def eval(self, expression: str) -> Any:
        res = self.send(
            "Runtime.evaluate",
            {
                "expression": f"(async () => {{ return ({expression}); }})()",
                "awaitPromise": True,
                "returnByValue": True,
            },
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS eval error: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def wait_for(self, js_condition: str, timeout: float = 8.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.eval(f"Boolean({js_condition})"):
                return
            time.sleep(0.08)
        raise TimeoutError(f"Timed out waiting for condition: {js_condition}")

    def click(self, selector: str) -> None:
        self.wait_for(f"document.querySelector({json.dumps(selector)})")
        self.eval(f"document.querySelector({json.dumps(selector)}).click()")

    def set_value(self, selector: str, value: str) -> None:
        self.wait_for(f"document.querySelector({json.dumps(selector)})")
        self.eval(
            f"""(() => {{
                const el = document.querySelector({json.dumps(selector)});
                el.value = {json.dumps(value)};
                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            }})()"""
        )

    def set_files(self, selector: str, file_paths: List[Path]) -> None:
        doc = self.send("DOM.getDocument", {"depth": -1})
        node = self.send(
            "DOM.querySelector",
            {"nodeId": doc["root"]["nodeId"], "selector": selector},
        )
        self.send(
            "DOM.setFileInputFiles",
            {"nodeId": node["nodeId"], "files": [str(p) for p in file_paths]},
        )

    def screenshot(self, out_path: Path) -> None:
        res = self.send("Page.captureScreenshot", {"format": "png"})
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(base64.b64decode(res["data"]))

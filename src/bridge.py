"""Own an Electron process and probe its renderer through loopback CDP.

This transport makes no assumptions about TypeR editor signatures.
"""

import base64
import errno
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
from urllib.request import build_opener, ProxyHandler
from urllib.parse import urlsplit
from xml.sax.saxutils import escape

from websockets.sync.client import connect


class BridgeError(RuntimeError):
    pass


LEADS = [
    "smartPasteCommit",
    "bubbleBodyAt",
    "autoAlignLayers",
    "TypeRBreaks",
    "TypeRTextMask",
    "Harmonize",
]
PROBE = """(() => {
  const names = %s
  const leads = Object.fromEntries(names.map(name => {
    const d = Object.getOwnPropertyDescriptor(window,name)
    return [name,!d ? "not exposed on window" : d.get ? "accessor" : typeof d.value]
  }))
  return {state:document.readyState, scheme:location.protocol, leads,
          canvasCount:document.querySelectorAll("canvas").length,
          editorReady: Boolean(window.TypeRApp?.booted && window.TypeRPhotoshop?.host?.smartPasteCommit),
          native: Object.fromEntries(Object.entries({
            capture:window.TypeRPhotoshop?.host?.smartPasteCapture,
            commit:window.TypeRPhotoshop?.host?.smartPasteCommit,
            body:window.TypeRPhotoshop?.bubbleBodyAt,
            clean:window.TypeRPhotoshop?.ops?.fillPlain,
            align:window.TypeRPhotoshop?.centredOn,
            harmony:window.TypeRHarmonize?.run, mask:window.TypeRTextMask?.detect,
            export:window.TypeRApp?.exportImage, psd:window.TypeRPSD?.write
          }).map(([k,v])=>[k,typeof v==="function"]))}
})()""" % json.dumps(LEADS)


class Electron:
    def __init__(self, binary, timeout=30, fonts=None, args=()):
        self.binary = str(Path(binary).resolve(strict=True))
        self.timeout = timeout
        self.fonts = fonts
        self.args = args
        self.proc = self.ws = self.work = None
        self.seq = 0

    def __enter__(self):
        if not shutil.which("xvfb-run"):
            raise BridgeError("xvfb-run missing from PATH")
        self.work = tempfile.TemporaryDirectory(prefix="typer-session-")
        root = Path(self.work.name)
        try:
            env = os.environ.copy()
            if self.fonts:
                config = root / "fonts.conf"
                config.write_text(
                    "<fontconfig><include>/etc/fonts/fonts.conf</include>"
                    f"<dir>{escape(str(Path(self.fonts).resolve()))}</dir>"
                    f"<cachedir>{escape(str(root))}</cachedir></fontconfig>"
                )
                env["FONTCONFIG_FILE"] = str(config)
            self.log = root / "launch.log"
            with self.log.open("wb") as log:
                self.proc = subprocess.Popen(
                    [
                        "xvfb-run",
                        "-a",
                        "-s",
                        "-screen 0 1440x1000x24 -nolisten tcp",
                        self.binary,
                        *self.args,
                        f"--user-data-dir={root}",
                        "--remote-debugging-address=127.0.0.1",
                        "--remote-debugging-port=0",
                        "--disable-gpu",
                    ],
                    start_new_session=True,
                    stdout=log,
                    stderr=log,
                    env=env,
                )
            self._attach(root)
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def _attach(self, root):
        deadline = time.monotonic() + self.timeout
        http = build_opener(ProxyHandler({}))
        last = "no DevToolsActivePort file in isolated profile"
        while time.monotonic() < deadline:
            code = self.proc.poll()
            if code is not None:
                raise BridgeError(f"Electron exited during startup (code {code})")
            time.sleep(0.15)
            try:
                info = root / "DevToolsActivePort"
                if not info.is_file():
                    continue
                port = int(info.read_text().splitlines()[0])
                with http.open(
                    f"http://127.0.0.1:{port}/json/list", timeout=2
                ) as response:
                    targets = json.load(response)
                pages = [
                    t
                    for t in targets
                    if t.get("type") == "page"
                    and urlsplit(t.get("url", "")).scheme in ("file", "app", "typer")
                ]
                last = f"expected one local renderer, found {len(pages)}"
                if len(pages) != 1:
                    continue
                endpoint = pages[0]["webSocketDebuggerUrl"]
                url = urlsplit(endpoint)
                if (
                    url.scheme != "ws"
                    or url.hostname != "127.0.0.1"
                    or url.port != port
                ):
                    raise BridgeError("rejected non-local renderer endpoint")
                self.ws = connect(
                    endpoint,
                    proxy=None,
                    open_timeout=3,
                    close_timeout=1,
                    compression=None,
                    max_size=8 * 1024**2,
                )
                while time.monotonic() < deadline:
                    report = self.probe()
                    if report["state"] == "complete" and (
                        (self.args and report["scheme"] == "file:")
                        or report["editorReady"]
                    ):
                        return
                    if report["scheme"] == "typer:" and report["native"]["commit"]:
                        self.evaluate("""(() => {
                          if (document.body.innerText.includes("Welcome to TypeR Studio"))
                            Array.from(document.querySelectorAll("button")).find(b=>b.innerText==="Skip")?.click()
                        })()""")
                    time.sleep(0.15)
                self.ws.close()
                self.ws = None
                last = "document still loading"
            except (OSError, ValueError, KeyError, IndexError) as error:
                last = type(error).__name__
        raise BridgeError(f"renderer startup timed out: {last}")

    def probe(self):
        result = self.evaluate(PROBE)
        if not isinstance(result, dict) or "leads" not in result:
            raise BridgeError("renderer probe failed")
        return result

    def command(self, method, params):
        self.seq += 1
        self.ws.send(
            json.dumps(
                {
                    "id": self.seq,
                    "method": method,
                    "params": params,
                }
            )
        )
        deadline = time.monotonic() + self.timeout
        while True:
            msg = json.loads(self.ws.recv(timeout=max(0, deadline - time.monotonic())))
            if msg.get("id") != self.seq:
                continue
            payload = msg.get("result", {})
            if "error" in msg or "exceptionDetails" in payload:
                message = payload.get("result", {}).get(
                    "description",
                    payload.get("exceptionDetails", {}).get(
                        "text",
                        msg.get("error", {}).get("message", "CDP evaluation failed"),
                    ),
                )
                raise BridgeError(message.splitlines()[0][:320])
            return payload

    def evaluate(self, expression):
        payload = self.command(
            "Runtime.evaluate",
            {
                "expression": expression,
                "awaitPromise": True,
                "userGesture": True,
                "returnByValue": True,
                "throwOnSideEffect": False,
            },
        )
        return payload.get("result", {}).get("value")

    def invoke(self, method, *args):
        return self.evaluate(
            "window.typerJob["
            + json.dumps(method)
            + "](..."
            + json.dumps(args, allow_nan=False)
            + ")"
        )

    def upload(self, path, method, name):
        # Chromium opens the actual staged file (including the saved PSD).
        # Never let the page supply a path. Only this process selects inputs.
        path = path.resolve(strict=True)
        if not path.is_file():
            raise BridgeError("expected local file")
        element = self.command(
            "Runtime.evaluate", {"expression": "window.typerJob.fileInput()"}
        )["result"]["objectId"]
        try:
            self.command(
                "DOM.setFileInputFiles", {"objectId": element, "files": [str(path)]}
            )
            return self.invoke(method, name, path.stat().st_size)
        finally:
            self.command("Runtime.releaseObject", {"objectId": element})

    def download(self, path, kind):
        length = self.invoke("prepare", kind)
        if not isinstance(length, int) or length <= 0:
            raise BridgeError(f"empty {kind} export")
        with path.open("xb") as stream:
            for start in range(0, length, 3 * 1024**2):
                stream.write(
                    base64.b64decode(
                        self.invoke("chunk", start, 3 * 1024**2), validate=True
                    )
                )
        if path.stat().st_size != length:
            raise BridgeError(f"incomplete {kind} export")

    def __exit__(self, *exc):
        try:
            if self.ws:
                self.ws.close()
        finally:
            if self.proc:
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    try:
                        os.killpg(self.proc.pid, sig)
                        self.proc.wait(timeout=3)
                    except ProcessLookupError:
                        break
                    except subprocess.TimeoutExpired:
                        continue
                    break
            if self.work:
                # Chromium writes cache entries while its child processes exit.
                for attempt in range(5):
                    try:
                        self.work.cleanup()
                        break
                    except OSError as error:
                        if error.errno != errno.ENOTEMPTY or attempt == 4:
                            raise
                        time.sleep(0.2 * (attempt + 1))

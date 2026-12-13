"""Loopback-only editor with an optional MP3 encoder. No input files are served."""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
import webbrowser
from base64 import b64encode
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INDEX = (ROOT / "index.html").read_bytes().replace(b"\r\n", b"\n")


def find_encoder():
    executable = shutil.which("ffmpeg")
    if not executable:
        return None
    try:
        encoders = subprocess.run(
            [executable, "-nostdin", "-hide_banner", "-encoders"],
            check=False,
            capture_output=True,
            timeout=8,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (
        executable
        if encoders.returncode == 0 and b"libmp3lame" in encoders.stdout
        else None
    )


FF = find_encoder()
LIMIT = 192 * 1024 * 1024
LOCK = threading.BoundedSemaphore(1)
TOKEN = "/" + secrets.token_urlsafe(22) + "/"
SCRIPT = INDEX.split(b"<script>", 1)[1].split(b"</script>", 1)[0]
DIGEST = b64encode(sha256(SCRIPT).digest()).decode()
POLICY = (
    "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; "
    "connect-src 'self'; style-src 'unsafe-inline'; script-src 'sha256-"
    + DIGEST
    + "'; "
    "media-src blob:; img-src data:"
)
# No names or audio in drafts. All boundaries are integer positions in 48 kHz PCM.
DRAFTS = ROOT / ".local"
DRAFT_LOCK = threading.Lock()


def draft_path(route):
    if not route or not re.fullmatch(r"draft/[0-9a-f]{64}", route):
        return None
    return DRAFTS / (route[6:] + ".json")


def load_draft(path):
    if DRAFTS.is_symlink() or path.is_symlink():
        raise OSError("Invalid draft location")
    if not path.is_file():
        return {"revision": 0}
    data = json.loads(path.read_bytes())
    if not validate_draft(data):
        raise OSError("Invalid draft")
    return data


def validate_draft(body):
    if type(body) is not dict or set(body) != {
        "revision",
        "frames",
        "cuts",
        "selection",
        "position",
    }:
        return False
    frames = body["frames"]
    if type(frames) is not int or not 0 < frames < 2**32:
        return False

    def index(n):
        return type(n) is int and 0 <= n <= frames

    def pair(p):
        return isinstance(p, list) and len(p) == 2

    if (
        type(body["revision"]) is not int
        or body["revision"] < 0
        or not index(body["position"])
    ):
        return False
    if not pair(body["selection"]) or not all(
        x is None or index(x) for x in body["selection"]
    ):
        return False
    if not isinstance(body["cuts"], list) or len(body["cuts"]) > 5000:
        return False
    prior, remaining = -1, frames
    for span in body["cuts"]:
        if not pair(span) or not all(map(index, span)) or not prior < span[0] < span[1]:
            return False
        remaining -= span[1] - span[0]
        prior = span[1]
    return remaining > 0


def store_draft(path, body):
    with DRAFT_LOCK:
        if load_draft(path)["revision"] != body["revision"]:
            return False
        body["revision"] += 1
        DRAFTS.mkdir(mode=0o700, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=DRAFTS, delete=False) as tmp:
            tmp.write(json.dumps(body, separators=(",", ":")).encode())
        try:
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    return True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(25)

    def route(self):
        if (
            self.headers.get("Host") != self.server.address
            or not self.path.startswith(TOKEN)
            or self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")
        ):
            return None
        self.server.last = time.monotonic()
        return self.path[len(TOKEN) :]

    def send(self, payload=b"", content_type="text/plain", status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", POLICY)
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        key = self.route()
        if key == "":
            return self.send(INDEX, "text/html; charset=utf-8")
        path = draft_path(key)
        if path:
            try:
                return self.send(
                    json.dumps(load_draft(path)).encode(), "application/json"
                )
            except (OSError, ValueError):
                return self.send(status=500)
        if key == "capabilities":
            return self.send(json.dumps({"mp3": bool(FF)}).encode(), "application/json")
        self.send(status=404)

    def do_POST(self):
        key = self.route()
        if not key or self.headers.get("Origin") != "http://" + self.server.address:
            return self.send(status=403)
        path = draft_path(key)
        if path and self.headers.get("Content-Type") == "application/json":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 131072:
                    return self.send(status=413)
                payload = json.loads(self.rfile.read(length))
                if not validate_draft(payload):
                    return self.send(status=400)
                if not store_draft(path, payload):
                    return self.send(status=409)
                return self.send(
                    json.dumps({"revision": payload["revision"]}).encode(),
                    "application/json",
                )
            except (ValueError, RecursionError):
                return self.send(status=400)
            except OSError:
                return self.send(status=500)
        if (
            key != "encode"
            or not FF
            or self.headers.get("Content-Type") != "application/octet-stream"
        ):
            return self.send(status=403)
        try:
            size = int(self.headers["Content-Length"])
            channels = int(self.headers["X-Channels"])
        except (TypeError, ValueError):
            return self.send(status=400)
        if channels not in (1, 2) or not 0 < size <= LIMIT or size % (2 * channels):
            return self.send(status=413)
        if not LOCK.acquire(blocking=False):
            return self.send(status=429)
        try:
            pcm = self.rfile.read(size)
            if len(pcm) != size:
                return self.send(status=400)
            # Only raw samples reach FFmpeg. No path, command, filter or container comes from the page.
            cmd = [
                FF,
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "pipe",
                "-f",
                "s16le",
                "-ar",
                "48000",
                "-ac",
                str(channels),
                "-i",
                "pipe:0",
                "-map_metadata",
                "-1",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "128k" if channels == 1 else "192k",
                "-f",
                "mp3",
            ]
            # A seekable output lets the muxer write the MP3 playback delay and padding.
            # The process controls the file name and the temp directory is removed on exit.
            with tempfile.TemporaryDirectory(prefix="wavesnip-export-") as directory:
                output = Path(directory) / "audio.mp3"
                result = subprocess.run(
                    cmd + ["-n", str(output)],
                    check=False,
                    input=pcm,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    timeout=150,
                )
                if (
                    result.returncode
                    or not output.is_file()
                    or not output.stat().st_size
                ):
                    return self.send(status=500)
                self.send(output.read_bytes(), "audio/mpeg")
        except (OSError, subprocess.TimeoutExpired):
            self.send(status=500)
        finally:
            LOCK.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--open", action="store_true", help="Open the editor in the default browser"
    )
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 3
        server.last = time.monotonic()
        server.address = "127.0.0.1:" + str(server.server_port)
        page = "http://" + server.address + TOKEN
        print(page, flush=True)
        print("WaveSnip 已在本机启动。关闭终端或按 Ctrl+C 可停止。", flush=True)
        if args.open:
            threading.Thread(target=webbrowser.open, args=(page,), daemon=True).start()
        try:
            while time.monotonic() - server.last < 7200:
                server.handle_request()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

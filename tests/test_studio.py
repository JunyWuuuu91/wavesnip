"""Exercise the editor using only temporary drafts and generated samples."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import studio


class DependencyTest(unittest.TestCase):
    @mock.patch.object(sys, "argv", ["studio.py", "--check"])
    @mock.patch("studio.find_encoder", return_value=("ffmpeg", None))
    @mock.patch("studio.ThreadingHTTPServer")
    def test_check_does_not_start_server(self, server, find_encoder):
        with mock.patch.object(sys, "stdout", new_callable=io.StringIO) as output:
            studio.main()
        server.assert_not_called()
        self.assertIn("libmp3lame", output.getvalue())

    def test_check_without_ffmpeg(self):
        result = subprocess.run(
            [sys.executable, "-B", str(Path(studio.__file__)), "--check"],
            env=dict(os.environ, PATH="", PYTHONIOENCODING="cp1252"),
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("WAV 导出", result.stdout)
        self.assertIn("找不到 ffmpeg", result.stderr)
        self.assertNotIn("127.0.0.1", result.stdout)

    @mock.patch("studio.shutil.which", return_value="ffmpeg")
    @mock.patch("studio.subprocess.run")
    def test_encoder_list(self, run, which):
        run.return_value = subprocess.CompletedProcess(
            [], 0, stdout=b" A....D libmp3lame MP3 (codec mp3)\n"
        )
        self.assertEqual(studio.find_encoder(), ("ffmpeg", None))
        run.return_value.stdout = b" A....D other description mentions libmp3lame\n"
        encoder, error = studio.find_encoder()
        self.assertIsNone(encoder)
        self.assertIn("libmp3lame", error)
        run.return_value.returncode = 1
        self.assertIsNone(studio.find_encoder()[0])
        run.side_effect = subprocess.TimeoutExpired("ffmpeg", 8)
        self.assertIsNone(studio.find_encoder()[0])
        run.side_effect = OSError()
        self.assertIsNone(studio.find_encoder()[0])


class EditorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), studio.Handler)
        cls.server.encoder, _ = studio.find_encoder()
        cls.server.address = f"127.0.0.1:{cls.server.server_port}"
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.object(studio, "DRAFTS", Path(tmp.name) / "drafts")
        patch.start()
        self.addCleanup(patch.stop)
        self.route = "draft/" + hashlib.sha256(b"test").hexdigest()
        self.draft = {
            "revision": 0,
            "frames": 48000,
            "position": 150,
            "selection": [300, 500],
            "cuts": [[30, 40]],
        }

    def request(self, route, body=None, **headers):
        conn = HTTPConnection(self.server.address, timeout=5)
        self.addCleanup(conn.close)
        if isinstance(body, dict):
            body = json.dumps(body)
            headers["Content-Type"] = "application/json"
        if body is not None:
            headers.setdefault("Origin", "http://" + self.server.address)
        conn.request(
            "GET" if body is None else "POST", studio.TOKEN + route, body, headers
        )
        response = conn.getresponse()
        return response.status, response.read()

    def test_page_and_capabilities(self):
        self.assertEqual(self.request(""), (200, studio.INDEX))
        self.assertEqual(
            json.loads(self.request("capabilities")[1]), {"mp3": bool(self.server.encoder)}
        )
        self.assertEqual(self.request("unknown")[0], 404)

    def test_disabled_encoder(self):
        with mock.patch.object(self.server, "encoder", None):
            self.assertEqual(
                json.loads(self.request("capabilities")[1]), {"mp3": False}
            )
            self.assertEqual(self.request("encode", b"")[0], 403)

    def test_draft_retains_first_write_on_conflict(self):
        self.assertEqual(self.request(self.route, self.draft)[0], 200)
        self.assertEqual(self.request(self.route, dict(self.draft, cuts=[]))[0], 409)
        self.assertEqual(
            json.loads(self.request(self.route)[1]), dict(self.draft, revision=1)
        )

    def test_validates_edits(self):
        for invalid in (
            [[3, 2]],
            [[0, 48000]],
            [[100, 200], [150, 300]],
            [[-1, 200]],
            [[1, 48001]],
        ):
            with self.subTest(cuts=invalid):
                self.assertEqual(
                    self.request(self.route, dict(self.draft, cuts=invalid))[0], 400
                )
        self.assertFalse(studio.DRAFTS.exists())

    def test_rejects_unrelated_origins_and_paths(self):
        self.assertEqual(self.request(self.route, self.draft, Origin="null")[0], 403)
        self.assertEqual(self.request("draft/invalid")[0], 404)
        self.assertEqual(self.request("", Host="invalid")[0], 404)

    def test_mp3(self):
        if not self.server.encoder:
            self.skipTest("MP3 encoder unavailable")
        headers = {"Content-Type": "application/octet-stream", "X-Channels": "1"}
        code, data = self.request("encode", bytes(48000 * 2), **headers)
        self.assertEqual(code, 200)
        self.assertGreater(len(data), 1000)
        self.assertIn(b"Info", data[:256])
        self.assertEqual(self.request("encode", b"x", **headers)[0], 413)


if __name__ == "__main__":
    unittest.main()

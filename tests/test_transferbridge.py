from __future__ import annotations

import json
import threading
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from transferbridge.capsule import CapsuleError, create_capsule, read_capsule, safe_relative_path
from transferbridge.receiver import TransferServer
from transferbridge.sender import send_capsule


class TransferBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        (self.source / "one.txt").write_text("one", encoding="utf-8")
        (self.source / "two.txt").write_text("two", encoding="utf-8")
        (self.source / "three.txt").write_text("three", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def capsule(self):
        path = self.root / "capsule.zip"
        create_capsule([self.source], "test note", path)
        return path

    def server(self):
        server = TransferServer(("127.0.0.1", 0), "right-secret", self.root / "dest", 1024 * 1024)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        return server

    def test_pack_receive_and_receipt(self):
        capsule = self.capsule()
        server = self.server()
        result = send_capsule(capsule, f"http://127.0.0.1:{server.server_port}", "right-secret")
        self.assertEqual(result["status"], "delivered_verified")
        destination = Path(result["receipt"]["destination"])
        self.assertEqual((destination / "one.txt").read_text(), "one")
        self.assertEqual(json.loads((destination / "receipt.json").read_text())["final_status"], "delivered_verified")

    def test_tamper_rejected_and_nothing_saved(self):
        capsule = self.capsule()
        tampered = self.root / "tampered.zip"
        with zipfile.ZipFile(capsule) as source, zipfile.ZipFile(tampered, "w") as target:
            for info in source.infolist():
                data = source.read(info.filename)
                if info.filename == "files/one.txt":
                    data = b"xne"
                target.writestr(info, data)
        capsule.write_bytes(tampered.read_bytes())
        server = self.server()
        with self.assertRaises(CapsuleError):
            send_capsule(capsule, f"http://127.0.0.1:{server.server_port}", "right-secret")
        self.assertEqual(list((self.root / "dest").iterdir()), [])

    def test_path_escape_rejected(self):
        path = self.root / "escape.zip"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("manifest.json", json.dumps({"capsule_id": "x", "files": [{"path": "../escape.txt", "size": 1, "sha256": "x"}]}))
            z.writestr("task.md", "x")
            z.writestr("files/../escape.txt", "x")
        with self.assertRaises(CapsuleError):
            read_capsule(path, 1024 * 1024)
        with self.assertRaises(CapsuleError):
            safe_relative_path("/absolute.txt")

    def test_wrong_secret_rejected(self):
        server = self.server()
        with self.assertRaises(CapsuleError) as ctx:
            send_capsule(self.capsule(), f"http://127.0.0.1:{server.server_port}", "wrong")
        self.assertIn("secret", str(ctx.exception).lower())
        self.assertEqual(list((self.root / "dest").iterdir()), [])

    def test_existing_capsule_is_not_overwritten(self):
        capsule = self.capsule()
        server = self.server()
        url = f"http://127.0.0.1:{server.server_port}"
        send_capsule(capsule, url, "right-secret")
        with self.assertRaises(CapsuleError) as ctx:
            send_capsule(capsule, url, "right-secret")
        self.assertIn("already exists", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

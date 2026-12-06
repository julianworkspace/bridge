from __future__ import annotations

import json
import shutil
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .capsule import CapsuleError, read_capsule, utc_now, verify_files


class TransferHandler(BaseHTTPRequestHandler):
    server_version = "TransferBridge/0.1"

    def do_POST(self) -> None:
        server: TransferServer = self.server  # type: ignore[assignment]
        if self.path != "/upload":
            self._reply(404, {"status": "failed", "reason": "Only POST /upload is supported."})
            return
        if self.headers.get("X-TransferBridge-Secret") != server.secret:
            self._reply(401, {"status": "failed", "reason": "Wrong or missing shared secret."})
            return
        try:
            length = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            length = -1
        if length < 0:
            self._reply(400, {"status": "failed", "reason": "Content-Length is required."})
            return
        if length > server.max_size:
            self._reply(413, {"status": "failed", "reason": f"Capsule is too large; maximum is {server.max_size} bytes."})
            return
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile(prefix="transferbridge-", suffix=".zip", delete=False) as temp:
                temp_name = temp.name
                remaining = length
                while remaining:
                    chunk = self.rfile.read(min(1024 * 1024, remaining))
                    if not chunk:
                        raise CapsuleError("Upload ended before the declared size.")
                    temp.write(chunk)
                    remaining -= len(chunk)
            result = server.receive_capsule(Path(temp_name))
            self._reply(200, result)
        except CapsuleError as exc:
            self._reply(400, {"status": "failed", "reason": str(exc)})
        except OSError as exc:
            self._reply(500, {"status": "failed", "reason": f"Could not write files: {exc}"})
        finally:
            if temp_name:
                Path(temp_name).unlink(missing_ok=True)

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _reply(self, code: int, payload: dict) -> None:
        data = json.dumps(payload, indent=2).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class TransferServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], secret: str, dest: Path, max_size: int):
        super().__init__(address, TransferHandler)
        self.secret = secret
        self.dest = dest.expanduser().resolve()
        self.max_size = max_size
        self.dest.mkdir(parents=True, exist_ok=True)

    def receive_capsule(self, archive_path: Path) -> dict:
        manifest, note, files = read_capsule(archive_path, self.max_size)
        statuses = verify_files(manifest, files)
        failed = [s for s in statuses if s["status"] != "verified"]
        if failed:
            raise CapsuleError("Integrity check failed: " + "; ".join(f"{s['path']}: {s['reason']}" for s in failed))
        capsule_id = manifest["capsule_id"]
        final_dir = self.dest / capsule_id
        if final_dir.exists():
            raise CapsuleError(f"Destination already exists for capsule {capsule_id}; nothing was overwritten.")
        staging = Path(tempfile.mkdtemp(prefix=f".{capsule_id}.", dir=self.dest))
        try:
            for rel, data in files.items():
                target = staging / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            for rel, item in ((s["path"], next(x for x in manifest["files"] if x["path"] == s["path"])) for s in statuses):
                target = staging / rel
                if not target.exists() or target.stat().st_size != item["size"]:
                    raise CapsuleError(f"Final verification failed for {rel}: file is missing or has the wrong size.")
                from .capsule import sha256_file
                if sha256_file(target) != item["sha256"]:
                    raise CapsuleError(f"Final verification failed for {rel}: SHA-256 mismatch.")
            staging.replace(final_dir)
            receipt = {
                "capsule_id": capsule_id,
                "received_at": utc_now(),
                "sender": manifest.get("sender", "unknown"),
                "destination": str(final_dir),
                "files": statuses,
                "total_files": len(files),
                "total_bytes": sum(len(data) for data in files.values()),
                "final_status": "delivered_verified",
            }
            (final_dir / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
            return {"status": "delivered_verified", "receipt": receipt}
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise


def serve(secret: str, dest: Path, port: int, max_size: int) -> None:
    server = TransferServer(("0.0.0.0", port), secret, dest, max_size)
    print(f"TransferBridge receiver listening on http://0.0.0.0:{port}/upload")
    print(f"Destination: {server.dest}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nReceiver stopped.")
    finally:
        server.server_close()

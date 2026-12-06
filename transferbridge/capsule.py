from __future__ import annotations

import hashlib
import json
import os
import socket
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Iterable


class CapsuleError(Exception):
    """Expected validation or capsule-format failure."""


SECRET_PARTS = ("secret", "password", "passwd", "token", "credential", "credentials", "apikey", "api_key")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_secret_name(path: Path) -> bool:
    name = path.name.lower()
    return name == ".env" or name.startswith(".env.") or name.endswith((".pem", ".key", ".p12", ".pfx")) or any(part in name for part in SECRET_PARTS)


def safe_relative_path(value: str) -> str:
    if not value or "\\" in value:
        raise CapsuleError(f"Unsafe path in capsule: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise CapsuleError(f"Unsafe path in capsule: {value!r}")
    return path.as_posix()


def _selected_files(inputs: list[Path]) -> tuple[Path, list[tuple[Path, str]], list[str]]:
    if not inputs:
        raise CapsuleError("Provide at least one file or folder.")
    resolved = [p.expanduser().resolve() for p in inputs]
    if len(resolved) == 1 and resolved[0].is_dir():
        root = resolved[0]
        candidates = sorted(p for p in root.rglob("*") if p.is_file())
    else:
        files = [p for p in resolved if p.is_file()]
        missing = [str(p) for p in resolved if not p.exists()]
        if missing:
            raise CapsuleError("Input not found: " + ", ".join(missing))
        if len(files) != len(resolved):
            raise CapsuleError("Inputs must be files or one folder.")
        root = Path(os.path.commonpath([str(p.parent) for p in files]))
        candidates = files
    selected: list[tuple[Path, str]] = []
    skipped: list[str] = []
    for path in candidates:
        rel = path.relative_to(root)
        if ".git" in rel.parts:
            skipped.append(f"{rel} (inside .git)")
        elif is_secret_name(path):
            skipped.append(f"{rel} (possible secret)")
        else:
            selected.append((path, rel.as_posix()))
    if not selected:
        raise CapsuleError("No files remain after safety filters.")
    return root, selected, skipped


def create_capsule(inputs: list[Path], note: str, output: Path) -> dict:
    root, selected, skipped = _selected_files(inputs)
    capsule_id = str(uuid.uuid4())
    files = []
    for path, rel in selected:
        files.append({"path": rel, "size": path.stat().st_size, "sha256": sha256_file(path)})
    manifest = {
        "capsule_id": capsule_id,
        "created_at": utc_now(),
        "sender": socket.gethostname(),
        "files": files,
    }
    output = output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, rel in selected:
            archive.write(path, f"files/{rel}")
        archive.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")
        archive.writestr("task.md", note.strip() + "\n")
    return {"manifest": manifest, "skipped": skipped, "root": str(root), "output": str(output)}


def read_capsule(archive_path: Path, max_size: int) -> tuple[dict, str, dict[str, bytes]]:
    if archive_path.stat().st_size > max_size:
        raise CapsuleError(f"Capsule is too large ({archive_path.stat().st_size} bytes; maximum is {max_size}).")
    try:
        with zipfile.ZipFile(archive_path) as archive:
            names = archive.namelist()
            if "manifest.json" not in names or "task.md" not in names:
                raise CapsuleError("Capsule is missing manifest.json or task.md.")
            manifest = json.loads(archive.read("manifest.json"))
            if not isinstance(manifest, dict) or not manifest.get("capsule_id") or not isinstance(manifest.get("files"), list):
                raise CapsuleError("manifest.json is invalid.")
            files: dict[str, bytes] = {}
            for entry in manifest["files"]:
                if not isinstance(entry, dict) or not all(k in entry for k in ("path", "size", "sha256")):
                    raise CapsuleError("manifest.json contains an invalid file entry.")
                rel = safe_relative_path(entry["path"])
                zip_name = f"files/{rel}"
                if zip_name not in names:
                    raise CapsuleError(f"Manifest file is missing from capsule: {rel}")
                files[rel] = archive.read(zip_name)
            for name in names:
                if name.startswith("files/") and name != "files/":
                    safe_relative_path(name[6:])
            return manifest, archive.read("task.md").decode("utf-8"), files
    except zipfile.BadZipFile as exc:
        raise CapsuleError("Capsule is not a valid ZIP file (it may have been tampered with).") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CapsuleError("Capsule metadata is not valid UTF-8 JSON.") from exc


def verify_files(manifest: dict, files: dict[str, bytes]) -> list[dict]:
    statuses = []
    expected = {safe_relative_path(item["path"]): item for item in manifest["files"]}
    for rel, item in expected.items():
        data = files.get(rel)
        if data is None:
            statuses.append({"path": rel, "status": "failed", "reason": "missing"})
            continue
        actual_hash = hashlib.sha256(data).hexdigest()
        actual_size = len(data)
        if actual_size != item["size"] or actual_hash != item["sha256"]:
            statuses.append({"path": rel, "status": "failed", "reason": "SHA-256 or size mismatch"})
        else:
            statuses.append({"path": rel, "status": "verified"})
    return statuses

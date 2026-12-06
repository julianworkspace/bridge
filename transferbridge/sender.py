from __future__ import annotations

import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .capsule import CapsuleError


def send_capsule(capsule: Path, destination: str, secret: str, timeout: int = 60) -> dict:
    if not capsule.is_file():
        raise CapsuleError(f"Capsule not found: {capsule}")
    data = capsule.read_bytes()
    url = destination.rstrip("/") + "/upload"
    request = Request(url, data=data, method="POST", headers={
        "Content-Type": "application/zip",
        "Content-Length": str(len(data)),
        "X-TransferBridge-Secret": secret,
    })
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode("utf-8"))
        except Exception:
            payload = {"status": "failed", "reason": str(exc)}
        raise CapsuleError(payload.get("reason", "Receiver rejected the capsule."))
    except URLError as exc:
        raise CapsuleError(f"Could not reach receiver: {exc.reason}") from exc
    except (TimeoutError, OSError) as exc:
        raise CapsuleError(f"Could not reach receiver: {exc}") from exc
    if payload.get("status") != "delivered_verified":
        raise CapsuleError(payload.get("reason", "Receiver did not confirm verified delivery."))
    return payload

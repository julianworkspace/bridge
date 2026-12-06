from __future__ import annotations

import base64
import hashlib
import io
import zipfile

NAME = "transferbridge"
VERSION = "0.1.0"


def _wheel_name() -> str:
    return f"{NAME}-{VERSION}-py3-none-any.whl"


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    wheel = _wheel_name()
    dist = f"{NAME}-{VERSION}.dist-info"
    files = {
        "transferbridge/__init__.py": open("transferbridge/__init__.py", "rb").read(),
        "transferbridge/capsule.py": open("transferbridge/capsule.py", "rb").read(),
        "transferbridge/receiver.py": open("transferbridge/receiver.py", "rb").read(),
        "transferbridge/sender.py": open("transferbridge/sender.py", "rb").read(),
        "transferbridge/cli.py": open("transferbridge/cli.py", "rb").read(),
    }
    files[f"{dist}/METADATA"] = f"Metadata-Version: 2.1\nName: {NAME}\nVersion: {VERSION}\nSummary: A tiny verified file courier\nRequires-Python: >=3.10\n\n".encode()
    files[f"{dist}/WHEEL"] = b"Wheel-Version: 1.0\nGenerator: transferbridge\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
    files[f"{dist}/entry_points.txt"] = b"[console_scripts]\ntransferbridge = transferbridge.cli:main\n"
    records = []
    path = f"{wheel_directory}/{wheel}"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            records.append(f"{name},sha256={digest},{len(data)}")
        records.append(f"{dist}/RECORD,,")
        archive.writestr(f"{dist}/RECORD", "\n".join(records) + "\n")
    return wheel


def prepare_metadata_for_build_wheel(metadata_directory, config_settings=None):
    dist = f"{NAME}-{VERSION}.dist-info"
    import os
    target = os.path.join(metadata_directory, dist)
    os.makedirs(target, exist_ok=True)
    open(os.path.join(target, "METADATA"), "wb").write(f"Metadata-Version: 2.1\nName: {NAME}\nVersion: {VERSION}\nSummary: A tiny verified file courier\nRequires-Python: >=3.10\n\n".encode())
    open(os.path.join(target, "WHEEL"), "wb").write(b"Wheel-Version: 1.0\nGenerator: transferbridge\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
    return dist

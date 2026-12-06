from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .capsule import CapsuleError, create_capsule
from .receiver import serve
from .sender import send_capsule

DEFAULT_MAX_SIZE = 1024 * 1024 * 1024


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="transferbridge", description="TransferBridge: verified file capsules for developers and AI agents.")
    sub = parser.add_subparsers(dest="command", required=True)
    pack = sub.add_parser("pack", help="Pack files and a task note into an Agent Work Capsule.")
    pack.add_argument("inputs", nargs="+", type=Path, help="One folder or one or more files.")
    pack.add_argument("--note", required=True, help="Short task note included as task.md.")
    pack.add_argument("-o", "--output", type=Path, required=True, help="Output .zip capsule path.")
    receive = sub.add_parser("receive", help="Receive and verify capsules over HTTP.")
    receive.add_argument("--secret", required=True)
    receive.add_argument("--dest", type=Path, required=True)
    receive.add_argument("--port", type=int, default=8765)
    receive.add_argument("--max-size", type=int, default=DEFAULT_MAX_SIZE)
    send = sub.add_parser("send", help="Send a capsule to a receiver.")
    send.add_argument("--to", required=True, help="Receiver base URL, for example http://192.168.1.5:8765")
    send.add_argument("--secret", required=True)
    send.add_argument("capsule", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "pack":
            result = create_capsule(args.inputs, args.note, args.output)
            print(f"Created capsule: {result['output']}")
            print(f"Capsule ID: {result['manifest']['capsule_id']}")
            print(f"Files ({len(result['manifest']['files'])}):")
            for item in result["manifest"]["files"]:
                print(f"  - {item['path']} ({item['size']} bytes, sha256 {item['sha256']})")
            for skipped in result["skipped"]:
                print(f"Skipped: {skipped}")
            return 0
        if args.command == "receive":
            serve(args.secret, args.dest, args.port, args.max_size)
            return 0
        result = send_capsule(args.capsule, args.to, args.secret)
        print("Transfer verified and written by receiver.")
        print(json.dumps(result["receipt"], indent=2))
        return 0
    except (CapsuleError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

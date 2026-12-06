# TransferBridge

**Early Alpha — v0.1.0**

TransferBridge is a tiny, open-source courier for developers and AI agents: it packs selected files and a task note into an **Agent Work Capsule (AWC)**, sends it over plain HTTP on a trusted network, and only reports success after the receiver verifies every SHA-256 hash and re-reads the files from their final location.

## 60-second quick start

```bash
python -m pip install .
transferbridge receive --secret change-me --dest ./received
# In another terminal:
transferbridge pack ./my-work --note "Please review these files" -o work.zip
transferbridge send --to http://127.0.0.1:8765 --secret change-me work.zip
```

The receiver writes each verified capsule under `received/<capsule-id>/`, together with `receipt.json`. On another machine, replace `127.0.0.1` with the receiver's LAN address. Windows 10, Windows 11, and Linux are supported; Python 3.10+ is required.

## What works now

- Packs a folder or selected files into a ZIP capsule with `manifest.json` and `task.md`.
- Records capsule ID, UTC creation time, sender machine, file sizes, and SHA-256 hashes.
- Skips `.git`, `.env`, and common secret-like filenames by default and reports each skip.
- Transfers over plain HTTP using a shared secret.
- Rejects wrong secrets, oversized capsules, corrupt/tampered capsules, and unsafe paths.
- Stages files before delivery, never overwrites an existing capsule directory, and writes a verified receipt only after final disk re-checks.
- Standard library only; no third-party runtime dependencies.

## Not yet

No encryption or TLS, relay server, accounts, payments, database, A2A protocol support, NAT/firewall traversal, malware scanning, or GUI is included in v0.1.

## Development and tests

```bash
python -m unittest discover -s tests -v
bash demo/demo.sh
```

## Security limits

Use TransferBridge only on a trusted network. The shared secret authenticates the upload but does not encrypt it. See [SECURITY.md](SECURITY.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).

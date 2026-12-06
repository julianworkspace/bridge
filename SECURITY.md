# Security

TransferBridge v0.1 is an early alpha. It uses a shared secret to reject unauthorized uploads, but it does **not** provide encryption or TLS. Use it only on a trusted local network and do not send sensitive files over an untrusted network.

The receiver validates ZIP paths, capsule size, manifest structure, file sizes, and SHA-256 hashes. It stages files before moving them into a new capsule directory, refuses existing capsule directories, and verifies the files again after writing. It does not scan files for malware and does not provide authentication, authorization accounts, replay protection, or firewall/NAT traversal.

Please report security issues privately to the repository owner rather than opening a public issue with exploit details.

# Demo script

1. Run `bash demo/demo.sh`.
2. Show the three-file capsule summary, including hashes and the capsule ID.
3. Show the receiver's `delivered_verified` receipt and the files under the destination capsule directory.
4. Show the tamper test returning an expected integrity or ZIP validation failure.

For a two-machine recording, run `transferbridge receive` on the Windows 10/11 receiver and use the receiver LAN IP in `transferbridge send` from the other machine. Only show success after the receiver's receipt is present.

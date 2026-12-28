# Ethernet offload readback

Run `bash lab/vyos/run.sh offload` from the project root with the prerequisites in the [VyOS lab guide](../README.md). Use the public disposable live environment's [installation instructions](https://docs.vyos.io/en/rolling/installation/install.html) for its console login. The runner accepts the hidden console input locally. Run one guest at a time and verify cleanup before starting another.

The runner checks the exact [seven commands](candidate.set) against the pinned hash and local model, verifies the ISO and starts a disposable guest on an isolated QEMU hub. The surrounding container has one CPU, 3 GiB of RAM and no external networking. The guest reads configuration, driver features and kernel flowtables before and after the commit. It shuts down without saving a configuration to a persistent disk.

1. Confirm the candidate paths do not overlap the initial configuration. Reject extra, duplicate or missing settings and unexpected identity changes.
2. Compare the normalized configuration with the candidate and check the four `ethtool -k eth0` feature names in both frames. Preserve effective, fixed and requested states separately.
3. Read `nft -j list flowtables` in each frame. Require an unambiguous result and validate each table's family, name, parent, device, hook and priority. Reject duplicate families and extra devices.
4. Inspect the sanitized outputs under the ignored `.lab-cache/vyos-offload-run/` directory. Missing evidence aborts export. Review the private scratch directory locally on failure. Keep raw transcripts outside Git. Successful sanitization deletes the transcript. Never export passwords, identifiers or raw console output.

## Recorded trials

- [Trial 1](../../../fixtures/captures/vyos/offload/trial-1.json) used the [initial reader](https://github.com/Open-NV/rosetta/blob/0951df5f6247b68f9a7d64e0ebc655264a2e1e6f/lab/vyos/sanitize-config-capture.py) and returned all seven settings with incomplete observations.
- [Trial 2](../../../fixtures/captures/vyos/offload/repeat/trial-2.json) used the [stricter reader](https://github.com/Open-NV/rosetta/blob/612e7efd1a26b92b5bc53567ffe933d703d04605/lab/vyos/sanitize-config-capture.py) and the same guest commands. Its initial export rejected two observed representations. The driver included `[requested on]` and the single-device JSON value was a string. The corrected [reader](../sanitize-config-capture.py) processed that same private transcript after teardown. Its digest and the original input hashes are stored separately. The second capture timestamp comes from the transcript's modification time. This was one boot with two export attempts.

See the [driver and flowtable observations](../../../docs/vyos-offload.md) and [regression tests](../../../tests/opennv/test_vyos_offload_lab.py). Neither trial attempted traffic, flow enrollment or hardware acceleration.

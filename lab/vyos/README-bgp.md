# VyOS BGP controls

All 15 expected commands matched [the running configuration](../../fixtures/captures/vyos/bgpcontrols/running-readback.set) after commit on VyOS 2026.12.24-0014 rolling. The [provenance record](../../fixtures/captures/vyos/bgpcontrols/provenance.json) identifies the guest and signed ISO.

The [candidate and source](../../fixtures/captures/vyos/bgpcontrols/) use AS 64512 and router ID `192.0.2.99`. The cases cover IPv4 and IPv6 networks, two eBGP maximum-prefix limits, one timer pair and description, and two iBGP reflector clients. All peer addresses use documentation prefixes. The configuration does not bring up interfaces or connect to peers. Adjacency, origination, limit enforcement, route reflection and persistence across reboot remain open.

## Repeat the trial

From the repository root, run `./lab/vyos/run.sh bgpcontrols` only when no other lab guest is running. The [VyOS runner](README.md) validates the candidate against the pinned command paths and typed parser. It boots the read-only live ISO in a one-vCPU QEMU guest with an internal network. Docker networking is disabled. The container is limited to one CPU and 3 GiB of memory.

The sanitizer requires the expected image version, both readback markers and every allowlisted statement exactly once in `show configuration commands`. It writes only matching statements in candidate order to `.lab-cache/vyos-bgpcontrols/<run-id>/`. It removes the private transcript after successful sanitization. Failed transcripts remain private.

Run `python -m pytest tests/opennv/test_vyos_bgp_controls_campaign.py` to replay the frozen candidate, typed expectation and readback, or exercise synthetic consoles and sanitizer failures offline.

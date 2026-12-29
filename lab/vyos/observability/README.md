# VyOS observability configuration readback

This isolated lab mode performs one commit and a scoped `show configuration
commands` readback on the signed rolling ISO. The six candidate lines cover a
synthetic pre-login banner, UTC system timezone, NetFlow v9 on `eth0` with a
TEST-NET collector, and the FRR BMP enable flag. It does not configure a BMP
target or BGP peer, generate traffic, capture packets, or change credentials.

The candidate deliberately leaves the collector on the isolated test prefix
`192.0.2.240`. Configuration readback does not establish that a collector is
reachable or that flow records are emitted. No test packets are generated.
Adding a BMP target needs a separate ordered experiment because VyOS requires
the FRR BMP flag to be committed and FRR restarted before a target can be
configured. The standalone candidate includes only the enable flag.

The [VyOS banner guide](https://docs.vyos.io/en/rolling/configuration/system/login.html)
documents pre-login and post-login banners and literal `\n` for multiline
text. The typed profile currently covers only single-line pre-login text. The
[timezone guide](https://docs.vyos.io/en/rolling/configuration/system/time-zone.html)
documents IANA region/location names such as `Etc/UTC`.

The [flow accounting guide](https://docs.vyos.io/en/rolling/configuration/system/flow-accounting.html)
documents NetFlow versions 5, 9, and 10/IPFIX; IPv4 and IPv6 collectors;
source address/interface; active and inactive timeout; sampling; egress
accounting; engine ID; max flows; and VRF. Current typed coverage in this
candidate is NetFlow v9, one interface, and one IPv4 collector. The [FRR
guide](https://docs.vyos.io/en/rolling/configuration/system/frr.html) and
[BGP guide](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)
document the BMP enable flag and target monitoring. Target configuration is
not part of this no-peer candidate.

Pinned schema references use VyOS revision
[`879ddc3b32f6bc39e50c897b29afe77f919a80dd`](https://github.com/vyos/vyos-1x/tree/879ddc3b32f6bc39e50c897b29afe77f919a80dd).
The probe checks boot identity, isolated four-NIC guest topology, commit
markers, and exact line membership in the four tested scopes. It exports only
quote-position masks through the console and writes the decoded running config
in the host report stage.

Run the offline candidate path and typed round-trip check from the repository
root.

```sh
PYTHONPATH=. .venv/bin/python lab/vyos/validate-extra.py lab/vyos/observability/candidate.set
```

No live guest or network operation is performed by that command.

# Isolated EOS carrier and QinQ captures

These are frozen CLI and frame captures from the repository's ARM64 cEOS-lab
4.35.8M guest. It ran as `opennv-rosetta-lab` with Docker `network_mode=none`.
This evidence describes that image and guest only. It does not establish
behavior on EOS hardware or other software releases. The captures retain only
manifest-allowlisted commands and running-config readback. Raw CLI output is
not retained.

## Carrier campaign

Each capture is checked against its matching frozen manifest. Tests compare the
case order and exact expected-readback allowlists, verify recorded command
attempts and statuses, ensure actual readback stays within those allowlists,
and parse/render round-trip each matched readback.

| Trial | Result | Observed outcome |
| --- | --- | --- |
| [Carrier trial 1](../../../fixtures/captures/eos/carrier/trial-1.json) / [manifest v1](../campaign/carrier-v1.json) | Mismatches | VLAN 301, the dot1q-tunnel customer port, and provider trunk matched. The priority-tag transmit and `0x9100` ethertype commands were rejected as unavailable after three attempts each. The pseudowire commands were accepted but readback contained only `mpls ldp`. Patch connector and VPLS address-family attempts ended at unexpected prompts. |
| [Carrier trial 2](../../../fixtures/captures/eos/carrier/trial-2.json) / [manifest v2](../campaign/carrier-v2.json) | Mismatches | `ip routing` succeeded on its second attempt and the routed Ethernet3 attachment matched. Pseudowire commands were accepted but did not appear in readback. Patch and VPLS prompts remained unexpected. This capture stores only the standard command, mode, status, index, and attempt fields. It has no debug fields. |
| [Carrier trial 3](../../../fixtures/captures/eos/carrier/trial-3.json) / [manifest v3](../campaign/carrier-v3.json) | Mismatches | Changing the LDP collection command from `pseudowire` to `pseudowires` produced a complete pseudowire readback. Patch and VPLS commands still stopped at unexpected prompts. |
| [Carrier trial 4](../../../fixtures/captures/eos/carrier/trial-4.json) / [manifest v4](../campaign/carrier-v4.json) | Passed | Numbered patch connectors (`connector 1 interface ...` and `connector 2 pseudowire ...`) and the VPLS prompt mode matched. All five cases were accepted and read back. |

An unexpected prompt leaves the command outcome unresolved. These trials establish stored configuration only. They do not show a
live LDP neighbor, pseudowire forwarding, BGP peer, or VPLS traffic.

## QinQ frame check

The [QinQ trial](../../../fixtures/captures/eos/qinq/trial-1.json) matched all
three allowlisted configuration cases. The frame worker sent three
synthetic test frames per case across the isolated customer/provider veth pair:

| Case | Sent | Matched | Unexpected |
| --- | ---: | ---: | ---: |
| access-untagged | 3 | 3 | 0 |
| push-110 | 3 | 3 | 0 |
| push-210 | 3 | 3 | 0 |
| pop-110 | 3 | 3 | 0 |
| wrong-outer | 3 | 0 | 0 |
| pop-210 | 3 | 3 | 0 |
| return-untagged | 3 | 3 | 0 |

The worker uses Linux `PACKET_AUXDATA` to restore a VLAN header stripped by the
packet socket before comparing frames. It uses the reported TPID when valid and
falls back to `0x8100` otherwise. The capture stores worker SHA-256
`b3346067e00cc3f96873524d7835119fb53ed9fdeaf3e23b40911dd36a0d3530`. Tests
verify the digest against the checked-in worker and exercise mutation controls
for digest and completion counts.

Run the focused evidence checks from the repository root.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_eos_carrier_lab.py
```

# VyOS unicast VXLAN packet test

Follow the [VyOS lab setup](../README.md), then run
`./lab/vyos/run.sh vxlan` with the single lab slot free. The six
[commands](candidate.set) follow the [VyOS VXLAN guide](https://docs.vyos.io/en/rolling/configuration/interfaces/vxlan.html).
The guest starts from the signed live image. Two virtio ports share a
private QEMU hub. Neither port connects to a host network.

| Endpoint | Outer Ethernet | VNI 10120, UDP 4789 |
|---|---|---|
| VyOS | eth0, 192.0.2.1/24 | vxlan10, 198.51.100.1/30 |
| In-guest Linux network namespace | eth1, 192.0.2.2/24 | vtep-peer, 198.51.100.2/30 |

The guest first checks the two synthetic port identities and the absence of
a default route, existing test devices or a conflicting peer namespace.
It commits the candidate without saving it. Only the quote positions on
the six matching commands cross the serial connection. A failed traffic
check can retain this independently verified readback.

Both kernel links must report VXLAN, VNI 10120, the assigned outer source
and UDP destination port 4789. The probe binds each set of three pings to
the sending VXLAN interface. It requires all six replies, at least six
packets in each direction at both endpoints and successful peer cleanup.
The counter deltas include other traffic such as neighbor discovery during
the measurement. Both endpoints use the same guest kernel. Hardware offload,
interoperability, MTU edges, EVPN learning and recovery need separate tests.

Replay offline with `python -m pytest -q tests/opennv/test_vyos_vxlan_probe.py`.

## Captured trial 1

On 2026-12-28 UTC, VyOS rolling 2026.12.24-0014 committed all
[six commands](../../../fixtures/captures/vyos/vxlan/candidate.set).
The [readback](../../../fixtures/captures/vyos/vxlan/running-readback.set)
matched the typed model with no missing references.
[The packet report](../../../fixtures/captures/vyos/vxlan/trial-1.json)
shows three replies to three requests in each direction. VyOS transmitted
seven packets and received twelve. The peer received seven and transmitted
twelve. The additional packets were not classified. The guest was removed.
Rosetta retains the forwarding review requirement on this model.

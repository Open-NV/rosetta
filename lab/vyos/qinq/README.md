# Dual-stack routed QinQ handoff

[Trial 1](../../../fixtures/captures/vyos/qinq/trial-1.json) ran on one
minisign-verified VyOS rolling 2026.12.24-0014 live ISO. The two QEMU hubs
have no uplink. Docker provides a single CPU to the guest. A peer namespace
on eth2 reaches eth0 over the stacked LAN. A separate namespace on eth3
reaches eth1 across the other hub. No external switch or other router is used.

The [candidate](candidate.set) gives eth0 an outer service VLAN 301 and an
inner customer VLAN 110. The IPv4 and IPv6 gateways live on the inner
interface. The untagged side uses eth1. All six statements passed commit
and matched the filtered [readback](../../../fixtures/captures/vyos/qinq/running-readback.set).
The model and tag assumptions are in [VyOS QinQ](../../../docs/vyos-qinq.md).

| Service / customer VLAN | IPv4 delivered / sent | IPv6 delivered / sent |
| --- | ---: | ---: |
| 301 / 110 | 3 / 3 | 3 / 3 |
| 301 / 111 | 0 / 3 | 0 / 3 |
| 302 / 110 | 0 / 3 | 0 / 3 |
| 301 / 110 restored | 3 / 3 | 3 / 3 |

Each permitted datagram needed a matching reply. Each negative case needed
both a silent listener and no reply. Static ARP and IPv6 neighbor entries
on the client prevent neighbor discovery from short-circuiting the test.
A transmit counter must advance by at least three for every flow. The
receiver checks the UDP payload, source, ports and traffic class. The
results establish forwarding and isolation for these packets in software.
Further tests must cover real ports, MTU boundaries, customer tag ranges,
QoS, line rate, provider interoperability and other releases.

Run `lab/vyos/run.sh qinq` from the checkout with the documented lab
prerequisites and all other NOS guests stopped. The launcher checks the
candidate, prepares a deterministic probe archive and verifies its digest
inside the guest. Use the live ISO login at the hidden prompt. Only
allowlisted milestones, counts and candidate quote positions leave the
guest. Review the new files under `.lab-cache/vyos-qinq/` before promoting
another capture. Run `pytest tests/opennv/test_vyos_qinq_lab.py` to replay
the frozen case offline. Replay does not launch an image.

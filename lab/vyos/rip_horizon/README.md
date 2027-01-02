# Two RIPv2 partners on isolated Ethernet links

Run `bash lab/vyos/run.sh rip-horizon` after [preparing the signed rolling ISO](../README.md). The test creates one disposable VyOS guest. Two private QEMU hubs connect eth0 to eth1 and eth2 to eth3. The two peer interfaces live in a separate network namespace inside the guest.

| VyOS port | Offered from peer | Setting | Reply observed on that link |
|---|---|---|---|
| eth0 | `203.0.113.0/24` via eth1 | Poison reverse | Metric 16, unreachable |
| eth2 | `198.51.100.0/24` via eth3 | Split horizon disabled | Finite metric, usable |

The [candidate](candidate.set) uses a separate inbound and outbound prefix list for each link. Each output list allows that partner’s learned route so the filter cannot hide the difference between the two settings. The first peer also offers `198.18.0.0/24`, which should be refused.

VyOS 2026.12.24-0014 rolling [returned all 37 commands](../../../fixtures/captures/vyos/rip-horizon/running-readback.set). The [trial record](../../../fixtures/captures/vyos/rip-horizon/trial.json) confirms that the peer saw both responses, route lookups selected the expected ports and next hops, the denied route was absent and namespace cleanup succeeded. The record distinguishes a finite metric from 16. It does not store the exact finite value.

This experiment covers IPv4 routing updates. Packet forwarding, an independent second router, RIPng and persistence across restart still require separate checks. Replay the saved result with `python -m pytest -q tests/opennv/test_vyos_rip_horizon_lab.py`.

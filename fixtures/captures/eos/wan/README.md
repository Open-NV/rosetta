# EOS Ethernet WAN capture

[Trial 1](trial-1.json) records four passed cases from the fixed `eos-wan-v1` campaign in a container configured with `network_mode: none`. The report contains sanitized command statuses and allowlisted running-configuration readbacks. Raw CLI output stays outside the report.

The cases cover a routed Ethernet IPv4 /31, creation of the `PARTNER` VRF with IPv4 routing enabled, a tagged Ethernet subinterface with IPv4 and IPv6 /31 and /127 addresses in that VRF, and an IPv4 RIP process scoped to the same VRF. The tested VLAN and address values are synthetic. The plan sources are Arista's [Ethernet ports guide](https://www.arista.com/en/um-eos/eos-ethernet-ports) and [RIP guide](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip).

This is configuration acceptance and readback evidence. It does not establish a carrier circuit, a remote endpoint, a RIP adjacency, route exchange, or traffic forwarding. The test [test_eos_wan_campaign.py](../../../../tests/opennv/test_eos_wan_campaign.py) checks the fixed report, typed roundtrip, shared VRF scope, collision guards, and rejection of address or VRF drift.

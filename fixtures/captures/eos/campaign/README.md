# cEOSarm-lab 4.35.8M configuration trials

Each report records a fresh isolated guest using the same verified [archive](../routing/provenance.json). The first four runs used nine cases. Later runs split the ACL tests and added BGP policy cases. They depend on earlier configuration, including VLANs. The [runner](../../../../lab/eos/campaign/) removed the container between runs. No configuration was saved across boots.

| Trial | Cases matched | Observations |
|---|---:|---|
| [1](trial-1.json) | 5 of 9 | Rejected inline IPv6 prefix rule. ACL prompt mismatch. Two addresses and a VRRP address were missing in the presence of overlapping SVI networks. |
| [2](trial-2.json) | 7 of 9 | With nonoverlapping subnets, both addresses and the virtual address matched. Prompt recognition stopped the IPv6 prefix and ACL checks. |
| [3](trial-3.json) | 8 of 9 | List-mode IPv6 sequence and both route-map clauses matched. The guest rejected the IPv4 SVI binding. The selected TCP rule lines did not match the expected strings. |
| [4](trial-4.json) | 8 of 9 | Both simple prefix-based permit rules matched. The alternative IPv4 binding spelling was also rejected. The IPv6 attachment was skipped. |
| [5](trial-5.json) | 9 of 13 | Both inbound ACL bindings failed independently. The named standard community syntax was rejected. The AS-path list definition missed its exact expected line although the route-map reference matched. |
| [6](trial-6.json) | 11 of 13 | Both BGP filters and their route maps matched. Independent IPv4 and IPv6 inbound bindings on Vlan110 were rejected again. |
| [7](trial-7.json) | 13 of 16 | Both ACLs bound to routed Ethernet2. The same inbound commands were unavailable on Vlan110. Ethernet2 setup accepted `no shutdown` but the line was absent from readback. |

The command arrays distinguish attempted, accepted, rejected and skipped steps. Expected and observed statements are tracked separately. A prompt mismatch is a runner issue and cannot establish that the guest rejected syntax. The reader matches a line only under the expected parent. The saved representation omits indentation and retains the order of matching lines. [Replay tests](../../../../tests/opennv/test_eos_live_replay.py) restore this limited hierarchy for candidate comparison and require a round trip for every matching case.

These trials confirm selected running configuration, including passive OSPF configuration, VRF-scoped routing, a cross-VRF DHCP relay and VRRP. They leave forwarding, filter enforcement, DHCP exchange, OSPF adjacency and VRRP election unverified. They cannot establish a general SVI limitation on other platforms or releases.

# VyOS bridge firewall MAC, interface, and transport matching

`opennv_rosetta.vyos_bridge_filter` models built-in `filter` rule sets at
`forward`, `input`, `output`, or `prerouting`, each with an explicit default
action and increasing numbered rules. It supports exact source and destination
MAC addresses with paired masks, exact named inbound and outbound interfaces
where valid for the hook (br, eth, bond and tagged Ethernet or bond members), TCP/UDP/TCP_UDP protocol selectors, and numeric
source or destination ports from 1 through 65535. The model preserves criterion
order.

The syntax follows the [VyOS rolling bridge firewall guide](https://docs.vyos.io/en/rolling/configuration/firewall/bridge.html)
and the [bridge and firewall example](https://docs.vyos.io/en/rolling/configexamples/fwall-and-bridge.html).
The example uses UDP ports 68 to 67 for DHCP discovers and 67 to 68 for offers,
then matches the trusted offer source to an ingress interface. MAC address
masks must accompany the matching side's address. Transport ports require an
explicit transport protocol.

## Example

```text
set firewall bridge forward filter default-action drop
set firewall bridge forward filter rule 10 action accept
set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34
set firewall bridge forward filter rule 10 inbound-interface name eth0
set firewall bridge forward filter rule 20 action accept
set firewall bridge forward filter rule 20 protocol udp
set firewall bridge forward filter rule 20 source port 67
set firewall bridge forward filter rule 20 destination port 68
set firewall bridge forward filter rule 20 inbound-interface name eth6
```

The codec does not cover named custom rule sets, group references, VLAN or
EtherType matches, logging, rule disablement, negated match values, named
service ports, port ranges, or other firewall criteria. Numeric port selectors
are transport-layer matches and do not imply an IPv4 or IPv6 address condition.
The model checks candidate structure and syntax. It does not prove that a
bridge exists, that a rule is attached to the intended traffic path, or that
the active firewall backend applies the rules. Static DHCP filtering does not
create a lease binding database and does not implement dynamic ARP inspection.
Confirm bridge topology and effective firewall behavior on the target VyOS
release before deployment.

## Measured bridge forwarding

The [fixed policy](../lab/vyos/bridgepolicy/candidate.set) connected eth0
and eth1 through br70 on VyOS rolling 2026.12.24-0014. Each side had
a separate Ethernet segment and a namespace endpoint with a fixed MAC.
The guest reported the [27 checked lines](../fixtures/captures/vyos/bridgepolicy/running-readback.set)
after commit. Both ARP paths worked.

| Direction | Rule and UDP ports allowed | Rule and UDP ports denied | Counters for rules 10 / 20 / 30 / 40 |
| --- | --- | --- | --- |
| eth0 to eth1 | 10, 41000 to 42000 | 20, 41001 to 42001 | 1 / 1 / 0 / 0 |
| eth1 to eth0 | 30, 43000 to 44000 | 40, 43001 to 44001 | 1 / 1 / 1 / 1 |

In each direction the receiver saw a control, the allowed datagram and
a final control. Neither denied datagram arrived. The [observations](../fixtures/captures/vyos/bridgepolicy/trial.json)
include cumulative packet counters after each direction. These results
cover the specific combined MAC, port and interface rules in software.
The positive controls used the default accept action. Test each condition
in isolation, wrong-port and wrong-MAC traffic, VLAN tagging and physical
forwarding separately. Static rules alone cannot validate identity or
dynamic address bindings.

[Run this test](../lab/vyos/README.md#bidirectional-bridge-policy) or
[replay the saved evidence](../tests/opennv/test_vyos_bridgepolicy_observations.py)
with no guest. The [run manifest](../fixtures/captures/vyos/bridgepolicy/provenance.json)
pins the exact input, software and observation files.
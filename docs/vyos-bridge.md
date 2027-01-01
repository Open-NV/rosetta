# VyOS Ethernet bridges and anycast

The [rolling bridge guide](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html)
and [pinned VyOS interface definitions](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bridge.xml.in)
describe VLAN filtering, membership, port protection and spanning tree.
[EVPN anycast gateways](https://docs.vyos.io/en/rolling/configuration/interfaces/pseudo-ethernet.html)
use a pseudo-Ethernet interface with an explicit MAC and a bridge or bridge VIF parent.

[Local proxy ARP and isolated ports](port-isolation.md#vyos-bridge-ip-settings) can interact when a bridge serves as the IPv4 gateway. Check both the direct and routed paths.

Rosetta stores the bridge on the interface configuration. A member command
can name a port by itself or carry a setting. Both forms survive a round trip.
A native VLAN controls untagged traffic. Allowed VLANs preserve explicit
individual values and inclusive ranges. The parser rejects overlapping
allowed ranges and checks membership across modeled bridges and bonds.
It requires VLAN filtering for VIF addresses and per-port VLAN options.
A standalone IGMP snooping example continues to use the original multicast
model. A bridge with additional controls owns its own IGMP settings.

The offline subset checks spanning tree enablement before port cost,
priority, BPDU guard, root guard or timer settings. STP timers and priority
must meet pinned syntax constraints. Check their combined behavior and
platform defaults on the intended release. The parser treats a bridge with
conflicting guard options, an addressed member, or both routed and
bridged ownership as requiring correction. A reference audit calls out
ports provided by an external boot configuration.

The anycast subset also requires a gateway IP address, a unicast MAC,
one local gateway per source and a declared bridge. Real deployment depends
on the peer's matching address and MAC, the VLAN and VNI mapping, EVPN
reachability, local FDB entries and packet delivery. Check those separately.

See the [isolated candidate](../lab/vyos/access/candidate.set),
[regression tests](../tests/opennv/test_vyos_bridge.py) and
[bridge MAC filter coverage](vyos-bridge-filter.md).

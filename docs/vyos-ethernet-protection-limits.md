# VyOS Ethernet protection boundaries

The pinned command catalog is built from `vyos/vyos-1x` revision
[`879ddc3b32f6bc39e50c897b29afe77f919a80dd`](https://github.com/vyos/vyos-1x/tree/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions).
That tree contains bridge-member `isolated` and `disable-learning` controls,
bridge FDB aging, and a VPP-wide `resource-allocation mac-limit`. It does not
contain native Ethernet storm-control or port-security command leaves, nor
DHCP-snooping or dynamic-ARP-inspection binding controls. Current rolling
bridge documentation describes the two member controls and their behavior.

## Controls represented here

`set interfaces bridge br10 member interface eth0 isolated` applies bridge
port isolation. Isolated member ports cannot communicate directly at layer 2;
that leaves uplink reachability available. This control does not authenticate
an endpoint, learn or pin secure MAC addresses, cap MAC count, or rate-limit
broadcast and multicast traffic.

`set interfaces bridge br10 member interface eth1 disable-learning` disables
source MAC learning on that bridge member. The VyOS guide says frames for
unknown destination MACs are flooded. This control does not reject a source
MAC and does not provide a learned-address maximum or port-security violation
mode.

`set firewall bridge forward filter ...` supports static packet filters.
The projection types source and destination MAC addresses and masks, exact
named ingress and egress interfaces where valid for the hook, TCP/UDP/TCP_UDP
selectors, and numeric source and destination ports. Transport ports require
an explicit transport protocol. It preserves criterion order and validates
the interface direction against the selected hook. Named service ports, port
ranges, interface/port groups, and other firewall criteria remain outside the
projection. A rule matching UDP 67/68 on an exact bridge ingress port is a
static DHCP packet filter. It does not inspect or maintain DHCP lease bindings
and does not implement DAI.

`set vpp settings resource-allocation mac-limit 65536` is a VPP-wide L2 FIB
capacity, not a per-interface MAC security policy. The pinned VPP definition
sets the range to `1..4294967295` and its default to `4194304`. This resource
limit neither applies a violation action to one port nor controls Linux bridge
MAC learning. VyOS documents the command as the maximum number of MAC
addresses learned in the VPP L2 domain.

## Native-feature gaps

No native Ethernet storm-control thresholds or port-security maximum, sticky
learning, and violation actions were found in the pinned Ethernet definition
or path catalog. No DHCP snooping binding database or DAI binding validation
was found in the pinned bridge, Ethernet, or firewall command definitions.
The official bridge-firewall example shows static UDP port 68-to-67 DHCP
discover filtering and UDP 67-to-68 DHCP offer filtering constrained to the
trusted ingress interface. Those rules can block selected DHCP packets, but
they do not create the dynamic MAC/IP/VLAN/port lease binding table required
for DHCP snooping or binding-backed ARP inspection.

The rolling QoS limiter can police ingress bandwidth, which can put an
aggregate ceiling on traffic. It does not provide the usual separate
broadcast, multicast, and unknown-unicast storm thresholds. VPP MAC ACLs can
filter input by configured MAC and IP-prefix rules; they are static ACLs and
do not add per-port learned-MAC caps or DHCP-derived ARP inspection.

## Regression supplement

[`fixtures/supplements/vyos-ethernet-protection.json`](../fixtures/supplements/vyos-ethernet-protection.json)
records a small accepted configuration with three separate model scopes:
bridge member policy under `interfaces`, MAC/interface/UDP filtering under
`vyos-bridge-filter`, and VPP capacity under `vyos-vpp`. The matching test
exercises public parse, translate, readback drift, and rejection of invented
or still-untyped paths. This is offline syntax and model evidence, not a
claim of runtime filtering or hardware enforcement.

Sources:

- [Pinned VyOS bridge definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bridge.xml.in)
- [Pinned VyOS Ethernet definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_ethernet.xml.in)
- [Pinned VyOS VPP definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/vpp.xml.in#L2705-L2728)
- [VyOS rolling bridge guide](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html)
- [VyOS rolling bridge firewall guide](https://docs.vyos.io/en/rolling/configuration/firewall/bridge.html)
- [VyOS bridge and firewall example](https://docs.vyos.io/en/rolling/configexamples/fwall-and-bridge.html)
- [VyOS rolling VPP L2LEARN guide](https://docs.vyos.io/en/rolling/vpp/configuration/dataplane/l2learn.html)
- [VyOS rolling VPP ACL guide](https://docs.vyos.io/en/rolling/vpp/configuration/acl.html)
- [VyOS rolling QoS documentation](https://docs.vyos.io/en/rolling/configuration/trafficpolicy/index.html)

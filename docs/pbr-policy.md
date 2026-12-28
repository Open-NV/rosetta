# Policy-based routing

Policy definitions, access lists, ordered next hops and interface attachments are separate objects. A parsed fragment can depend on objects in another file. Use `check-device` on their combined configuration before reviewing forwarding.

## Cisco route maps

[IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_pi/configuration/15-s/iri-15-s-book/iri-pbr.pdf#page=3) and [autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iri-pbr-rec-next-hop-support.html) accept an IPv4 ACL match with a direct next hop and ingress attachment. The XE subset also retains [ordered, tracked next hops](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iri-pbr-mult-track-0.html). A permit clause needs a next hop. A deny clause omits it. Mixed match families, partial tracking fields and ambiguous ordering are rejected. Changing an existing binding or forwarding policy requires a separately reviewed replacement.

[Managed XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) preserves the qualified interface reference. Check the Manager preview, actual delivery and device state independently. [Nexus 9000 NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_policy-based_routing_101x.html) includes separate IPv4 and IPv6 cases, feature activation and SVI dependency checks. A missing feature, ACL, track or route map is reported without configuration values.

## Class maps and table selection

EOS supports PBR class maps, policy maps with a next-hop action, and inbound interface attachment. Arista documents Ethernet, port-channel, and VLAN attachment. Hardware and forwarding support remain platform-specific. [EOS traffic management](https://www.arista.com/en/um-eos/eos-traffic-management)

IOS XR supports ACL-backed traffic classes, PBR policy maps with IPv4 or IPv6 redirect next hops, and `transmit` on the default class. This subset follows Cisco 8000 documentation. [Cisco IOS XR PBR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000.pdf#page=140)

VyOS route and route6 policy rules can match source or destination addresses and select a table. A rule set is bound to an ingress interface. The model accepts canonical address prefixes and table IDs 1 through 200 or `main`. Other documented match and action forms remain outside this subset. [VyOS route policy](https://docs.vyos.io/en/rolling/configuration/policy/route.html)

For EOS and XR, ACL declarations stay with the existing ACL projection. PBR stores only the named ACL reference. `validate(data, access_lists)` checks each reference and its address family against the same profile's typed ACL data. QoS must not consume the EOS or IOS XR `service-policy type pbr input NAME` attachment before this projection.

The projection does not imply that a next hop resolves, that the platform has required TCAM or ASIC resources, or that the rule forwards traffic as intended. The data model preserves names and explicit match/action fields and rejects unmodeled forms.

## EOS sequence numbers

For the selected single ACL match and ordered policy classes, EOS accepts
a leading sequence from 1 through 4294967295. Each map has an independent
sequence space. An omitted number advances by ten from the preceding rule
or zero on a new map. See the class and match command sections of the
[Arista traffic management guide](https://www.arista.com/en/um-eos/eos-traffic-management).

Rosetta keeps the optional `sequence` on each typed class match and policy
class. It rejects duplicate, decreasing or overflowing policy sequences
rather than guessing the device's insertion order. A fresh device may
write an implicit number back explicitly. Review that difference when
comparing intent with a running configuration. [Two cEOS readbacks](../lab/eos/campaign/README.md#ceosarm-4358m-trials)
exercise both forms. Neither proves packet forwarding. The
[VyOS dual-stack case](../lab/vyos/pbr/) separately checks route and route6
table selection.

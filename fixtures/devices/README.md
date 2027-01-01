# Combined device configurations

[Compare dual-stack access lists](../../docs/openconfig-acl.md) across [all eight operating profiles](acl/). Each example is an isolated test input. The final deny can interrupt control traffic.

The [dual-stack Catalyst case](iosxe-routing/candidate.cfg) ties a synthetic
BGP and OSPF configuration to a [fixed lab plan](../../docs/iosxe-routing.md)
and [expected typed model](iosxe-routing/model.json).

These are synthetic offline inputs. Each profile combines a named device, resolver, time source, SNMP metadata, a dual-stack routed uplink, a static route, a BGP instance and neighbor timers. They exercise interaction between stanzas. Device defaults, credentials, dependencies and active policies are intentionally incomplete. Do not deploy these files or treat them as readbacks.

| File | Additional context and limits |
|---|---|
| [IOS](ios.cfg) | Classic VRF syntax, OSPF and BGP export policy |
| [Autonomous IOS XE](iosxe.cfg) | Multiprotocol VRF, OSPF and BGP export policy |
| [Managed IOS XE](iosxe_sdwan.cfg) | The transport interface, overlay and BFD use one color. DHCP helper and BGP neighbor are in service VRF 10. Verify with Manager preview and the actual onboarding and policy workflow. |
| [NX-OS](nxos.cfg) | Feature enables, trunk, two VLANs, SVI and OSPF. Verify port role, MTU and address-family activation on the target. |
| [IOS XR](iosxr.cfg) | Hierarchical OSPF cost, static route and neighbor. [Inbound and outbound route policies](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) reference distinct local prefix sets and drop other destinations. This is committed-state syntax. No claim of successful commit or eBGP route exchange. |
| [Arista EOS](eos.cfg) | VLANs, trunk, SVI, OSPF and BGP export policy. The isolated peer experiment has [separate evidence](../captures/eos/peer/). |
| [SONiC](sonic.json) | Partial CONFIG_DB with an untagged service port, VTEP, tenant VRF and L3 VNI association. A real switch requires further device and port data. |
| [VyOS](vyos.set) | Set-form commands for service VRF, syslog, OSPF and prefix filter. Test commit and rollback in a disposable guest. |

[The regression tests](../../tests/opennv/test_device_profiles.py) check independent expected values, stable repeated rendering, a single-interface edit and rejection of an unknown field without exposing the rejected value. The [inventory](../../inventory/coverage.md) links to individual syntax examples and their assumptions. See [lab evidence](../../lab/README.md) for the smaller subsets exercised on actual images.

Run the [fleet comparison](../../docs/fleet.md) on all eight [synthetic variants](variants/) with `rosetta check-fleet fixtures/devices/fleet.json --require-all-profiles`. The [RIP agreement](extranet/) separately exercises reciprocal prefix filters and connected exports on two different routers.

## Access switch interactions

The [IOS](access/ios.cfg), [autonomous XE](access/iosxe.cfg),
[NX-OS](access/nxos.cfg) and [EOS](access/eos.cfg) fragments combine
[DHCP snooping, DAI and guarded client ports](../../docs/l2-protection.md)
with a [static unicast MAC](../../docs/static-fdb.md) toward the trunk
and a [DHCPv6 relay](../../docs/dhcpv6.md) on VLAN 120. The synthetic
MAC belongs upstream. It does not create an IP binding for the client.

The IPv4 DHCP path and the route to the remote IPv6 server are external
assumptions. Check the EOS relay requirement, VLAN state, device
capabilities and server reachability separately. Loss of a trust command
or a changed relay destination must fail the intended-state comparison,
even when both inputs are individually representable. Removing a VLAN
or changing the guarded client's VLAN breaks a local dependency.

## Ethernet WAN tracking

[Two partner VRFs](wan-tracking/README.md) reuse addresses on separate Ethernet
links. The IOS and autonomous IOS XE examples have separate SLA operations
and floating routes. The managed example contrasts a numeric track object
with a named endpoint tracker. These are synthetic offline regression inputs.

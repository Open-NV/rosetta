# Combined device configurations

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

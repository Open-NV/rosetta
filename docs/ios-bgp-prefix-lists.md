# Check Cisco neighbor filters

Start with a few routes you expect to accept and a few you expect to block. Rosetta reads a saved configuration and checks those expectations without connecting to a device. Run these examples from the repository root with Rosetta installed.

## One Ethernet handoff with NAT and BGP

The [partner example](../examples/ios-partner-wan.cfg) has a server on VLAN 110, a WAN on VLAN 210 and separate link alert settings. Only the LAN disables SNMP link traps. Only the WAN disables link event logging.

```sh
rosetta check-bgp-filters ios examples/ios-partner-wan.cfg --routes examples/ios-partner-wan-routes.json
rosetta check-nat ios examples/ios-partner-wan.cfg --flows examples/ios-partner-wan-flows.json
```

Both commands also work with `iosxe`. The [six route checks](../examples/ios-partner-wan-routes.json) include a blocked default route and an export check that catches an accidental advertisement of the LAN. The [six NAT checks](../examples/ios-partner-wan-flows.json) cross three boundaries.

| Packet | Expected result |
|---|---|
| Partner ending in .63 connects to TCP 8443 | The WAN filter permits the packet. NAT changes the destination to 192.0.2.10 port 443 and the LAN filter permits it. |
| Partner ending in .64 or .127 | The WAN filter permits the packet and the LAN filter denies it after translation. |
| Partner ending in .128 | The WAN filter blocks the packet before translation. |
| Outbound client 192.0.2.127 | No NAT rule selects it. The WAN filter denies the private source address. |
| Outbound client 192.0.2.128 | Overload selects the WAN interface address and the WAN filter permits it. |

A passing result means the decisions match the file, including expected denials. Each check uses the supplied route or packet independently. Neither command establishes a session, chooses the outgoing path or sends traffic. This synthetic example leaves other WAN traffic permitted to isolate the checked rules. Review your own firewall policy before deployment.

## Check route filters alone

```sh
rosetta check-bgp-filters ios examples/ios-bgp-direct.cfg --routes examples/ios-bgp-direct-routes.json
rosetta check-bgp-filters iosxe lab/c8000v/bgp-direct-filters.cfg --routes examples/iosxe-bgp-direct-routes.json
rosetta check-bgp-filters iosxe_sdwan examples/managed-bgp-service-filters.cfg --routes examples/managed-bgp-service-routes.json
```

| Configuration | What to look for |
|---|---|
| [IOS](../examples/ios-bgp-direct.cfg) | Eight routes exercise an early deny that overlaps a later permit, including both prefix length boundaries. |
| [Standalone IOS XE](../lab/c8000v/bgp-direct-filters.cfg) | Ten routes check IPv4 in the default table and IPv6 in BLUE. The [second virtual router trial](../fixtures/captures/iosxe/c8000v-bgp-direct-filters/README.md) returned all 20 selected settings twice. |
| [Managed IOS XE](../examples/managed-bgp-service-filters.cfg) | Five routes check a pair of route maps in service VPN 10. The separate maximum-prefix limit is counted but never simulated. Manager deployment remains unverified. |

For [IOS](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html) and [standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-external-sp-0.html), use `neighbor ADDRESS prefix-list NAME in` for imports and `out` for exports. Include the peer's remote AS and a list of the matching address family. Use a global IPv4 neighbor, a unicast address family or a named VRF. Specify `vrf` in each test for a named routing table. Omitting it selects the default table.

The first matching direct rule wins. The report gives the sequence for an explicit rule, `position-1` for the first [unnumbered rule](routing-policy.md#implicit-ios-prefix-list-order), or `null` for a denial when no rule matches. An undefined list or missing direction fails the check. The checker rejects mixed direct lists and route maps, inherited policies and ambiguous attachments. Rosetta preserves direct attachments in its native model. For portable OpenConfig policy, see [route maps and prefix sets](openconfig-bgp-filters.md).

Use the [Catalyst SD-WAN qualified commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) for the managed profile. The example uses neighbor route maps with prefix-list matches. Direct neighbor prefix-list commands remain outside this profile.

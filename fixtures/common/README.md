# Everyday configuration checks

Run `python -m pytest -q tests/opennv/test_common_*.py` from the repository root. These are synthetic inputs for offline tests. They contain no production data or credentials.

| Configuration | What must survive |
|---|---|
| [IOS](ios.cfg), [IOS XE](iosxe.cfg), [managed XE](iosxe_sdwan.cfg) | Branch name, DNS, NTP, Ethernet address, independent link alerts, default route |
| [NX-OS](nxos.cfg), [EOS](eos.cfg) | Routed uplink, access VLAN 120, link alerts, default route and BGP peer |
| [IOS XR](iosxr.cfg) | Ethernet uplink, default route and BGP peer in the router hierarchy |
| [SONiC](sonic.json) | Port states, IP attachment, untagged VLAN membership and default route in CONFIG_DB |
| [VyOS](vyos.cfg) | Hostname, Ethernet description and address, implicit enabled state and default route |

The inputs combine the [platform examples](../devices/) and the [routing and system examples](../research/) with documentation addresses. The [notification notes](../../docs/interface-logging.md) explain each platform's syntax. The XE managed file represents a device-side configuration. Its acceptance by a controller remains untested.

The [interface overload checks](../../tests/opennv/test_common_nat_overload.py) catch a rule that unexpectedly uses the inside address. The [NAT checks](../../tests/opennv/test_common_nat.py) combine LAN and WAN interfaces, static mappings and address translation rules. The [VXLAN and BGP EVPN checks](../../tests/opennv/test_common_vxlan.py) use the original sourced snippets. The [SONiC tests](../../tests/opennv/test_common_sonic_vxlan.py) detect swapped VLAN assignments and compare incomplete maps to saved image results. [Run the Nexus BGP example](../../docs/nxos-bgp-vrf.md) to check different import and export decisions for one peer address in two VRFs.

See the [IOS XE traffic trial](../captures/iosxe/c8000v-edge/README.md#nat-traffic-on-two-isolated-links) for live NAT overload and TCP and UDP forwarding checks.

The common offline tests compare specific values independently of the parser's ability to reproduce its own output. They do not establish a working BGP session, tunnel or translation path.

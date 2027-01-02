# DHCP relay typed profile

`opennv_rosetta.dhcp_relay` parses relay-only native fragments into an explicit profile-bound model and renders them back to the same platform. Its scope is deliberately narrow: unmodeled commands, incomplete service scopes, and cross-profile rendering fail with `ConfigError`.

Use the public device parser to check [DHCP address selection](dhcp-address-selection.md) against interface addresses and helpers. [Managed IOS XE](managed-smart-relay.md) also requires a service VPN and a separate Manager review.

## Check the client interface

Two configurations can list the same DHCP servers and still send clients to the wrong one. The [paired tests](../tests/opennv/test_common_relay_context.py) exchange the bindings while keeping both servers present.

- On [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-dhcp-overview/enable-dhcp-relay-agent-on-an-interface.html), attach a relay profile to a port inside `dhcp ipv4`. See `iosxr-dhcp-two-profile-bindings` in the [XR examples](../fixtures/research/iosxr.json).
- On managed IOS XE, Rosetta requires an explicit service VPN for a helper. In [the managed examples](../fixtures/research/iosxe_sdwan.json), `iosxe-sdwan-dhcp-overlapping-vpns` uses the same client address in VPNs 10 and 20. Each interface must keep its own server.

These tests compare configuration offline. Check the managed configuration preview, server reachability and actual lease assignment in each VPN before deployment.

## Relay kinds

| Native profile | Model kind | Scope retained |
| --- | --- | --- |
| IOS, autonomous IOS XE, managed IOS XE cEdge | `udp-broadcast-helper` | Client-facing interface, helper server addresses, interface VRF, server VRF where documented, and IOS XE global source interface |
| EOS | `dhcpv4-relay` | Interface, repeated servers, server VRF, source address or source interface |
| NX-OS | `dhcpv4-relay` | Interface, repeated servers, server VRF, global or interface-level source interface, and required `feature dhcp` |
| VyOS | `dhcp-relay-service` | IPv4 listener interfaces, upstream interfaces, servers, hop count, and existing relay-agent packet policy |
| SONiC | `dhcpv4-relay` | CONFIG_DB VLAN key, repeated servers, source and server VRF selectors, and supported YANG leaves |

IOS `ip helper-address` forwards UDP broadcasts selected by the router's helper policy, including BOOTP and DHCP by default. Its model kind stays distinct from DHCP-only relay services. cEdge controller mode retains the IOS XE helper syntax and excludes explicit server-VRF selection from this profile; Cisco documents that helper addresses are unavailable in VPN 0 and VPN 512.

## Supported native forms

- IOS: `interface <name>` with one or more `ip helper-address <IPv4>` lines. Explicit `ip forward-protocol` policy is rejected because it changes the UDP protocol set.
- Autonomous IOS XE: IOS helper lines, optional `ip helper-address vrf <name> <IPv4>`, `vrf forwarding <name>` interface scope, and global `ip dhcp-relay source-interface <type> <number>` source scope. The type and number are preserved as written, including the documented `loopback 0` form.
- Managed IOS XE cEdge: helper lines under an interface with a service VPN in `vrf forwarding`. The [Cisco service VPN ranges](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=157) are 1–511 and 513–65530. Missing IDs, ambiguous zero padding, reserved VPNs and explicit helper server-VRF variants are rejected.
- NX-OS: `feature dhcp`, interface-level `ip dhcp relay address <IPv4> [use-vrf <name>]`, and `ip dhcp relay source-interface <interface>` globally or under an interface.
- EOS: interface-level `ip helper-address <IPv4> [vrf <name>] [source-address <IPv4> | source-interface <interface>]`.
- VyOS 1.5: `service dhcp-relay` listener/upstream/server statements, with hop-count and relay-agent packet handling options.
- SONiC: `DHCPV4_RELAY` CONFIG_DB rows using the pinned YANG table and leaf spellings. Server-VRF fields require the YANG-declared VRF selection, link selection, and server-ID override settings; link selection requires a source interface.

The parser does not infer reachability, interface existence, address ownership, VRF existence, VLAN existence, or target hardware feature support. Those remain platform and topology checks.

## API

```python
from opennv_rosetta import parse, translate

candidate = parse("nxos", "feature dhcp\ninterface Vlan120\n ip dhcp relay address 192.0.2.53 use-vrf SERVERS\n")
native_again = translate("nxos", candidate)
```

The integrated parser accepts full typed-profile configurations. The relay-only parser remains available as `opennv_rosetta.dhcp_relay.parse` for focused fragments. The candidate stores relay rows under `device.dhcp-relay.relay`, with YANG family `ipv4`, a source profile, kind, interface and ordered server list. Profile-specific VRF and source scopes remain explicit. IOS helpers retain the `udp-broadcast-helper` kind; cross-profile translation is rejected because IOS UDP forwarding is not interchangeable with DHCP-only relay services.

The common parser preserves interface state alongside relay state. cEdge DHCP helpers require an interface in a service VPN, which the CLI model identifies through `vrf forwarding`; VPN 0 and VPN 512 do not represent service-side relay interfaces here. The module models DHCPv4 only. It does not infer interface or VLAN existence, address ownership, VRF existence, server reachability, or platform hardware support.

## Documentation

- [Cisco IOS IP helper-address command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/iap-cr-book/iap-i1.html)
- [Cisco IOS XE DHCP relay agent guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/xe-3s/dhcp-xe-3s-book/dhcp-relay-agent-xe.html)
- [Cisco IOS XE Catalyst SD-WAN qualified IP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)
- [Cisco Nexus 9000 NX-OS 10.7 DHCP configuration guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html)
- [Arista EOS 4.37 IPv4 configuration guide](https://www.arista.com/en/um-eos/eos-ipv4)
- [VyOS 1.5 DHCP relay guide](https://docs.vyos.io/en/1.5/configuration/service/dhcp-relay.html)
- [SONiC DHCPv4 relay YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcpv4-relay.yang)

## NX-OS on-box guest destination

The [Nexus 9000 DHCP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html)
describes DHCPv4 relay to a server hosted in Guest Shell or host-mode Docker
starting in NX-OS 10.6(2) on selected Cloudscale ToR families. The server runs
in a single VRF. Client interfaces in several VRFs may select that same server.
The guide excludes vPC and identifies a migration from the literal address
`127.0.0.1`. Rosetta rejects that legacy destination on NX-OS so the operator
can review the upgrade before choosing the `localhost` form.

The [synthetic fragments](../fixtures/research/nxos.json) use a routed port
or SVI. The YANG choice records either IP addresses or `local-guest: true`.
Within a complete candidate a local target without `use-vrf` is assumed to
use the client VRF, falling back to the default instance when it is absent.
The renderer preserves the presence or absence of `use-vrf`. The profile
declines mixed local and remote destinations on one interface, explicit
switchport mode, and conflicting local server VRFs.

These are relay settings only. No server pool has been configured. Validate
a matching SKU, release, interface mode, VRFs, guest networking and server
policy on hardware. Check the lease and return path on each segment.

The hand-derived managed relay vectors use feature label `dhcp-relay-vrf` for the service-VPN interface scope, with one or multiple helper destinations. Cisco's [qualified SD-WAN IP command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) lists `ip helper-address <address>` in interface configuration and permits multiple addresses per interface; the [cEdge segmentation guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.html) shows the helper under a service-side interface. The managed profile requires `vrf forwarding` to identify a valid service VPN (1–511 or 513–65530). A snippet containing only the helper command has no known service VPN and is intentionally rejected by the typed profile.

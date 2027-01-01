# DHCPv6 relay and server pools

For NX-OS global and interface smart relay settings, see [DHCP address selection](dhcp-address-selection.md).

The model preserves selected relay configuration on all eight profiles, plus
documented server pool forms on classic IOS, autonomous IOS XE, managed IOS XE Catalyst SD-WAN, and EOS. The [cEOSarm trial](../lab/eos/campaign-dhcpv6.md) checks DNS option readback.
Client behavior, RA signaling, lease delivery and address allocation require separate tests.

## Server pools

Classic IOS stateless information pools retain DNS server and domain options
and their `ipv6 dhcp server` interface bindings. Classic IOS and autonomous IOS XE can retain
several stateful address prefixes in one pool, preserving the difference
between default lifetimes, explicit infinite lifetimes and separate valid
and preferred values. The latter may not exceed the valid interval.

EOS stores an
IPv6 subnet and up to two per-subnet DNS servers. Its interface-to-subnet
matching remains dependent on the configured interface addresses. Pair IOS
stateless pools with appropriate RA flags, and verify stateful RA behavior on
the target release.

An EOS server uses `dns server ipv6` at the global level and `dns server`
under an IPv6 subnet. The first trial preserved a failed attempt to put the
family keyword under a subnet. The second matched both levels. The parser
rejects the failed spelling. A combined offline example merges IPv4 and IPv6
subnets into one server section and preserves a separate relay interface.

## Which customer receives the prefix?

On classic IOS and autonomous IOS XE, the server can reserve a network for a
client, draw networks from a named local pool, or do both. Rosetta keeps the
client identifier (DUID) as hexadecimal text, including leading zeros. The
identity association (IAID) identifies a particular request by that client.
Omitting it can change the allocation. Rosetta never fills in a missing ID
with zero.

Cisco's [IOS XE DHCP YANG module](https://github.com/YangModels/yang/blob/main/vendor/cisco/xe/17181/Cisco-IOS-XE-dhcp.yang#L2215-L2242)
represents the association ID in hexadecimal. For example, the CLI value
`00000010` means **16** in structured data. Rosetta writes eight hexadecimal
digits on export. It rejects the ten-digit decimal spelling `4294967295`.
For classic IOS, verify the spelling on your release before use.

```text
ipv6 local pool BRANCHES 2001:db8:5100::/48 56
ipv6 dhcp pool ACCESS
 prefix-delegation 2001:db8:200::/56 00030001020000000002 iaid 00000007 lifetime 7200 1800
 prefix-delegation 2001:db8:200:100::/56 00030001020000000002 iaid 00000007
 prefix-delegation pool BRANCHES
interface GigabitEthernet1
 ipv6 dhcp server ACCESS
```

The first two networks belong to the same association. The first stays
valid for two hours and preferred for 30 minutes. The second inherits the
router defaults. The named pool supplies /56 networks from a separate /48.
An operator can check all three choices in `dhcpv6.server-pool`, using
`static-delegation` for reservations and `prefix-delegation.local-pool`
for the dynamic pool.

- The model accepts paired valid and preferred lifetimes in seconds
  (60 through 4294967295) or `infinite`. The preferred period cannot
  exceed the valid period. Absolute expiration dates remain outside this model.
- Rosetta rejects overlapping reservations, local aggregates, and conflicts
  with address assignments or FlexVPN pools. It keeps managed IOS XE
  separate because its service VPN and interface binding require Manager context.
- The [Cisco command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html)
  describes manual and named delegation. [RFC 9915](https://www.rfc-editor.org/rfc/rfc9915.html#section-11.1)
  defines the client identifier size. Treat real identifiers as sensitive.
  Replace them consistently before sharing a sample.

Run `python -m tools.replay_snippets --feature DHCPv6 --jobs 4` to check
saved examples across all platforms. The [Catalyst probe](../lab/c8000v/README.md#dhcpv6-prefix-delegation)
checks what the virtual router saves. To verify service, request both
associations from a client, renew the leases, check which prefix an unknown
client gets, and verify return routes on the upstream router.

## Client and server context

IOS XR binds a named profile beneath `dhcp ipv6`. Each profile in this
subset has one default-VRF unicast helper. Several interfaces may share it.
A missing or conflicting definition fails validation. Confirm Neighbor
Discovery and addressing on each referenced interface.

The managed XE add-on uses an explicit client service VPN, an IPv6
address and a separate destination clause with the server VPN and
egress interface. Verify the Manager preview and attachment before use.
A conflicting egress VRF is rejected. The closed-world reference check
flags missing interfaces and VRFs across the relay profiles.

IOS and IOS XE use interface-scoped `ipv6 dhcp relay destination` statements. IOS XE documentation permits an optional outgoing interface. This implementation stores it in compact form and restores the native separated type and number. EOS supports a relay `source-address` option on the destination command. The interface's IPv6 address and VRF remain in their existing interface model, so a relay row does not replace or infer those settings.

NX-OS uses `ipv6 dhcp relay address`, with optional `use-vrf` and destination interface. An active relay requires explicit `feature dhcp` activation.

### Which address does a Nexus relay use?

A global `ipv6 dhcp relay source-interface loopback 2` selects the default
source. The same command under an interface overrides it for that interface.
Rosetta preserves both settings separately from the server address,
server VRF and outgoing interface. An isolated global command stays isolated.
Reference checks flag a missing DHCP feature or missing source interface.
Rosetta never adds the feature or creates a loopback implicitly.

The [Nexus configuration guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html)
documents the override. The [NX-OS command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html)
lists both command modes. The examples in [the Nexus test set](../fixtures/research/nxos.json)
are documentation-based. Verify the selected IPv6 address, routing table and
return path in a packet capture. The [Nexus lab attempts](../lab/nxos/README.md#trial-outcomes)
did not reach the CLI.

### VyOS and SONiC

VyOS uses its independent `service dhcpv6-relay` tree with listener interfaces, optional listener addresses, per-upstream server addresses, maximum hop count, and interface-ID option. Validation requires each listener to have an assigned global IPv6 address. An explicit listener address must match that assignment. SONiC uses `DHCP_RELAY` keyed by an existing VLAN interface with `dhcpv6_servers`, `interface_id`, and `rfc6939_support`. These field names and leaf-list shape match the pinned upstream YANG.

Validation rejects IPv4 addresses, duplicate destinations, unknown fields, unsupported profile-specific fields, mismatched platform translation, commands in the wrong configuration mode, incomplete VyOS relay setup, and malformed SONiC row types. Examples use documentation addresses and synthetic link-local servers. Relay changes require complete replacement of the modeled group.

## References

- [IOS DHCPv6 relay agent](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/12-2sy/dhcp-15-0sy-book.pdf#page=130)
- [Catalyst SD-WAN Manager DHCPv6 add-on](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/network/network-configuration-guide.pdf#page=98)
- [IOS XR DHCPv6 stateless relay](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-dhcp-overview/configure-dhcpv6-stateless-relay-agent.html)
- [EOS DHCP command forms](https://www.arista.com/en/um-eos/eos-configuring-dhcp)

- [Cisco IOS XE 17 DHCPv6 relay agent](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_ip6-dhcp-rel-agent-xe-2.html)
- [Cisco NX-OS 10.7 DHCPv6 relay](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html)
- [Arista EOS DHCP overview](https://www.arista.com/en/um-eos/eos-dhcp-overview)
- [Cisco IOS XE 17 stateless DHCPv6](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_ip6-dhcp-stateless-xe.html)
- [Cisco IOS XE 17 DHCPv6 broadband prefix pool example](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_dhcpv6-bb.html)
- [VyOS rolling DHCP relay](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html)
- [Pinned SONiC DHCPv6 relay YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcpv6-relay.yang)

- [Cisco IOS IPv6 Command Reference, address prefix](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book.pdf#page=39) documents multiple per-pool prefixes and each lifetime form.

## Managed IOS XE Catalyst SD-WAN DHCPv6 server

Starting with IOS XE Catalyst SD-WAN 17.7.1a (Manager 20.7.1), DHCPv6 server pools can be configured through CLI. The typed managed form records the pool, its `ipv6 dhcp server <pool>` interface bindings, and the interface service VPN. It requires each bound interface to have an IPv6 address and a valid service VPN; every interface bound to one pool must use the same VPN. Pool names are unique in the model, meeting Cisco's restriction that a unique DHCPv6 pool name be provided for each VRF.

The stateless information-option form supports DNS and domain-name settings with SLAAC/RA behavior kept in the interface's existing model. The stateful form supports `address prefix <prefix>` with finite valid and preferred lifetimes, plus DNS/domain options. Cisco documents the mode distinction with `ipv6 nd other-config-flag` for SLAAC plus DHCPv6 options and `ipv6 nd managed-config-flag` for DHCPv6 address assignment. Those RA commands remain separate from the DHCPv6 pool.

There is no qualified DHCPv6 pool-mode `vrf` command in the SD-WAN command reference. The `vrf` subcommand under `ip dhcp pool` is IPv4-only. For DHCPv6, VPN association is the binding interface's VRF; no `vrf` line is rendered under `ipv6 dhcp pool`. The model also does not treat `information refresh` show output as a configurable pool subcommand.

- [Cisco Catalyst SD-WAN DHCP for IPv6 guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/network/network-configuration-guide.pdf#page=115) (feature history, restrictions, stateless and stateful CLI examples)
- [Cisco IOS XE Catalyst SD-WAN qualified IP command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) (`ipv6 dhcp pool`, `address prefix`, and `ipv6 dhcp server`, introduced in 17.7.1a)

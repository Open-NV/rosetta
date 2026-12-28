# Access lists and packet filters

The [model](../opennv_rosetta/yang/opennv-rosetta.yang) records the source platform on each security policy and attachment. Cross-platform rendering is disabled. An apparently equivalent command can change implicit actions, logging, packet direction or IPv6 control traffic. The parser never supplies a missing catch-all action. Keep the complete effective policy and platform defaults available during review.

## CLI profiles

The CLI tree uses family and name as keys, a rule position for order and an optional explicit device sequence. The strict subset requires either all explicit sequences in increasing order or all implicit entries. It keeps remarks and wildcard masks intact, including masks with disjoint bits. It accepts selected TCP and UDP port operators, ICMP types, DSCP, established and log forms. A routed attachment records the family and direction. Bindings can refer to ACLs outside the fragment. Full policy replacement requires explicit review. An offline merge rejects changes to an existing ordered rule list.

| Profile | Native conventions in the examples |
|---|---|
| [IOS](../fixtures/research/ios.json) and [autonomous XE](../fixtures/research/iosxe.json) | Named and numbered IPv4 rules, host and wildcard selectors, IPv6 traffic filters. See [IP ACL configuration](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_acl/configuration/15-s/sec-data-acl-15-s-book.pdf) and [IPv6 entry syntax](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-xe-3se-3850-cr-book.pdf#page=156). |
| [Managed XE](../fixtures/research/iosxe_sdwan.json) | Qualified edge commands include leading sequence syntax on IPv6 entries. These examples do not model controller policy deployment. See the [qualified command guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html). |
| [NX-OS](../fixtures/research/nxos.json) | The Standard IPv4 ACLs row tests a source-only match. In the [Nexus 9000 IPv4 grammar](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ip-acls.html), `10 permit ip 198.51.100.0/24 any` explicitly includes the protocol and an unrestricted destination. Rosetta stores it as an extended entry and rejects the abbreviated `10 permit 198.51.100.0/24` in this profile. Validate [IPv6 neighbor discovery, routed versus port ACLs and logging](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m-configuring-ip-acls.html) individually. |
| [IOS XR](../fixtures/research/iosxr.json) | Source-only IPv4 ACLs and explicit protocol matches share the same header. The [XR command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/b-ip-addresses-cr-ncs5500/access-list-commands.pdf#page=51) distinguishes these forms. Review commit boundaries separately. |
| [EOS](../fixtures/research/eos.json) | IPv4 standard and extended lists use distinct headers. The [EOS guide](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) uses IPv6 access-group under an interface. Direction, logging and egress support depend on the target. |

## SONiC and VyOS

The packet-filters tree retains native table or chain semantics. A standard label in a SONiC or VyOS case describes a source-only example. It does not imply a Cisco-style list type.

[SONiC](../fixtures/research/sonic.json) uses L3 and L3V6 tables with explicit stage and ports. Each rule retains its name, priority and match fields. The ordinal in the model preserves input presentation. Hardware precedence depends on priority. The [pinned SWSS header](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/aclorch.h#L90-L91) and [ACL orchestrator](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/aclorch.cpp#L1186-L1190) identify FORWARD, DROP and numeric IP protocol values. The offline table path index lacks these legacy ACL tables. The [local captures](../fixtures/captures/sonic/) verify CONFIG_DB readback for specific cases only. They cannot prove rule installation, TCAM allocation or packet disposition.

[VyOS](../fixtures/research/vyos.json) uses selected named [IPv4](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) and [IPv6](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) rules. The renderer emits a default action only when supplied. Check chain attachment, hooks and firewall state on the target.

## Outstanding checks

Validate positive and negative traffic against the complete applied ruleset. Include both port bounds, reserved service aliases, overlapping prefixes, fragments, return traffic, TCP flag combinations, IPv6 neighbor discovery, control-plane exceptions and logging. Confirm rule hit counters, resource use, restart behavior and rollback. Object groups, time windows, service ACLs, hardware programming and default-policy equivalence remain outside these tests.

## EOS lab caveat

On [cEOSarm-lab 4.35.8M](../fixtures/captures/eos/campaign/), both prefix-based permit rules appeared under the intended ACLs. The guest rejected the inbound IPv4 binding on Vlan110 with both tested spellings. IPv6 attachment and traffic behavior remain unverified. A typed EOS attachment represents configuration intent. Verify it on the target platform and release before relying on it.

### SONiC custom port bindings

The [fixed CONFIG_DB examples](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/doc/Configuration.md) include a custom ACL type and PortChannel binding. The modeled subset requires one IPv4 or IPv6 prefix family, the packet action capability, and explicit port or port-channel bind points. Type resolution is independent of JSON member order. An unsupported match, unresolved type, mixed family or incompatible port fails closed. The local YANG extract does not list these upstream tables. Independently check the ASIC, LAG, stage, available actions and actual packet disposition.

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

## IPv6 control messages and fragments

On supported Cisco 8000 systems, see [IOS XR filters on bridged Ethernet ports](ipv6-first-hop-security.md#ios-xr-filters-on-bridged-ethernet-ports). Rosetta preserves the documented `icmpv6` messages `router-advertisement` and `destination-unreachable` separately from the numeric `icmp` examples. The checker does not assume the router rewrites one spelling to another.

A router can allow ping and still block the messages a host needs to learn
that its packets are too large. Preserve the exact selector. A number, a
number followed by a code and a name can express different conditions.
Rosetta keeps named selectors in `icmp-type`, numeric values in
`icmp-type-number` and the optional code in `icmp-code`. A missing code
stays absent even when the device may supply a default. Explicit zero
survives a round trip. Both numbers are unsigned bytes.

| Source and examples | Additional forms covered by the offline checks |
| --- | --- |
| [IOS](../fixtures/research/ios.json) and [standalone IOS XE](../fixtures/research/iosxe.json) | Named ICMPv6 messages, numeric types with or without codes, separate fragment rules and input logging. See Cisco's [permit](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html) and [deny](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-d2.html) references. |
| [IOS XR](../fixtures/research/iosxr.json) | Numeric ICMPv6 types and codes, fragment rules and input logging from the [ASR 9000 command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/ip-addresses/command/reference/b-ip-addresses-cr-asr9000/b-ipaddr-cr-asr9k_chapter_01.html). Test the separate commit on the intended platform. |
| [NX-OS](../fixtures/research/nxos.json) | The [Nexus 9000 grammar](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/7-x/command_references/configuration_commands/b_N9K_Config_Commands_703i4x/b_N9K_Config_Commands_703i4x_chapter_01110.html) supports numeric ICMPv6 selectors. Generic IPv6 fragment entries are separate. Selected neighbor and multicast keywords come from [NX-API examples](https://developer.cisco.com/docs/nx-api-cli-reference-for-the-cisco-nexus-9000-series-platform/access-list-commands/). Verify support on the specific card and release. |
| [EOS](../fixtures/research/eos.json) | The [Arista example](https://www.arista.com/en/support/advisories-notices/security-advisory/1356-security-advisory-22?format=pdf&tmpl=component#page=3) uses `icmpv6` followed by addresses and a numeric message type. |

For example, the first rule below selects type 2 with a specific code.
The second selects type 3 without restricting the code.

```text
ipv6 access-list LAB-SIGNALS
 permit icmp any 2001:db8:10::/64 2 0 sequence 10
 permit icmp any 2001:db8:10::/64 3 sequence 20
```

A noninitial fragment may lack the transport header. Reject a port selector
and `fragments` on the same rule. Keep `log-input` distinct from `log`.
Rosetta rejects conflicting logging requests. It never adds a neighbor
discovery exception or a final permit or deny on its own. These snippets
are synthetic tests and can leave other traffic blocked if used as a policy.

The [managed XE qualified CLI reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html)
shows a narrower IPv6 sequence example. The new standalone options remain
unverified for Manager templates. The [selector tests](../tests/opennv/test_acl.py)
keep platform boundaries explicit.

The [two-port IOS XE trial](iosxe-handoff.md#ipv6-filtering-on-two-ethernet-ports)
confirmed both ends of a UDP port range and a change of direction. The same
guest rejected a separate UDP denial combining `fragments` and `log-input`.
Rosetta preserves the documented syntax and flags this combination for review
on autonomous IOS XE. On that profile, device comparisons recognize
`port-unreachable` for ICMPv6 type 1 code 4. They preserve type 1 without a code.

## Arista message names in running configuration

The [first cEOS guest](../fixtures/captures/eos/icmp6/trial-1/observations.json)
accepted all six standalone lists. Three lists were missing numeric
spellings on readback. The [second guest](../fixtures/captures/eos/icmp6/trial-2/observations.json)
confirmed five lists but did not return the two short neighbor names.
On the [third guest](../fixtures/captures/eos/icmp6/trial-3/observations.json),
all six selected lists matched in order. Each run used the same commands
and a fresh cEOSarm-lab 4.35.8M container. The test changed only the
expected output between runs.

| Entered after the ICMPv6 addresses | Read back |
| --- | --- |
| 1 4 | port-unreachable |
| 2 | packet-too-big |
| 2 0 | 2 0 |
| 128, 129 | echo-request, echo-reply |
| 133, 134 | router-solicitation, router-advertisement |
| 135, 136 | neighbor-solicitation, neighbor-advertisement |

Rosetta keeps the original form for editing. The offline device comparison
recognizes those eight numeric-to-name changes on EOS. It still flags an
explicit code of zero changing to an omitted code. It checks the actions,
addresses, sequence and order too. The [replay tests](../tests/opennv/test_eos_icmp6.py)
compare each original command list to the selected output in both directions.

The [test plan](../lab/eos/campaign/icmp6-v1.json) leaves all six lists
unattached. Matching an unbound list gives no evidence of hardware capacity or
filtering. To repeat the final comparison on its own, use
`bash lab/eos/run.sh campaign-icmp6-neighbors` with the
[isolated EOS lab](../lab/eos/README.md). The two earlier modes
`campaign-icmp6` and `campaign-icmp6-names` retain the stricter spelling
checks and are expected to report discrepancies on this release.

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

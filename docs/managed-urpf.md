# uRPF boundaries for managed Catalyst SD-WAN

## Current profile boundary

OpenNV models IPv4 and IPv6 uRPF on autonomous IOS XE Ethernet interfaces. The managed Catalyst SD-WAN (`iosxe_sdwan`) profile does not currently type this feature. The ordinary IOS XE command and its autonomous profile support do not prove that a Cisco SD-WAN Manager template preserves the setting on a managed cEdge.

For autonomous IOS XE, Cisco documents the interface command `ip verify unicast source reachable-via {rx | any} [allow-default]`. `rx` is strict mode: the best return path must use the receiving interface. `any` is loose mode: the source must resolve through any interface. uRPF depends on CEF and can drop legitimate traffic when routes are asymmetric, so interface placement and routing behavior need review. See Cisco’s [IOS IP Switching command reference](https://www.cisco.com/c/en/us/td/docs/ios/ipswitch/command/reference/isw_book/isw_i1.html) and [IOS XE 17.x IPv6 addressing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_ip6-urpf-xe.html).

An autonomous IOS XE example documented in the research fixture is:

```text
interface GigabitEthernet0/0/0
 ip verify unicast source reachable-via rx
```

This is an autonomous-router example only. The managed profile must not inherit it as qualified support.

## Manager and controller evidence

Cisco’s [Catalyst SD-WAN command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/sdwan-cr-book/config-cmd.html) does not document `ip verify unicast source reachable-via` for a managed IOS XE Catalyst SD-WAN device. The current [Qualified Command Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html) lists qualified commands for the 17.x train through 17.18.1a and 26.1.1; it does not list `ip verify unicast`, `reachable-via`, or `reverse-path`.

Cisco says [CLI add-on templates](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-add-on-feature-templates.html) are available on IOS XE Catalyst SD-WAN 17.2.1r and later, allow only one add-on per device template, and require supported, qualified commands. Unsupported commands can fail a template push. Cisco’s [CLI template guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) describes device configuration templates in terms of commands present in `show sdwan running-config`, and warns that template version compatibility matters. These mechanisms do not make an autonomous IOS XE command implicitly qualified for cEdge.

The separate vEdge command `vpn … interface … block-non-source-ip` is documented as vEdge-only. It blocks outgoing traffic whose source address is outside the interface prefix. That is not the ingress reverse-path check described above, so it is not an equivalent managed cEdge feature. Cisco documents it in the [SD-WAN configuration command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/sdwan-cr-book/config-cmd.html).

Cisco’s generic IOS XE native data model ecosystem also describes uRPF fields on interfaces. For example, Cisco Netascode’s [IOS XE loopback model](https://netascode.cisco.com/docs/data_models/iosxe/interface/loopback) shows `verify_unicast_source_reachable_via` and `verify_unicast_source_allow_default`. This is evidence for generic IOS XE modeling; it does not establish Manager template qualification, a managed cEdge service-VPN mapping, or managed SVI support.

## Native-only negative fixture

`fixtures/research/iosxe_sdwan.json` includes `iosxe-sdwan-urpf-cli-addon-defect-reproducer`. Its exact synthetic native input is:

```text
interface GigabitEthernet0/0/1
 ip verify unicast source reachable-via any allow-default
```

The fixture is inspectable, but `parse("iosxe_sdwan", ...)` rejects it. The generic `iosxe` profile accepts and round-trips the command. The synthetic readback regression test also demonstrates that a “push successful” status paired with a readback lacking the command does not confirm uRPF.

The fixture’s source is a secondary mirror of Cisco defect CSCwj48608, [BugZero’s report](https://www.findbugzero.com/operational-defect-database/vendors/cisco/defects/CSCwj48608). The mirror describes a cEdge 17.12.x and vManage 20.15.x case where a CLI add-on or CLI template push appeared successful while the command was missing from both `show sdwan run` and `show run`; it reports 17.15.2 and 17.16.1 as fixed versions. The original Cisco bug record was not accessible during this research. Treat this as a test lead, not primary qualification evidence. Its interface, VPN, and exact template context were not published.

## Compare saved device views

Use [the two-view comparison](../fixtures/manager/README.md#compare-a-preview-with-both-device-views) with an authorized Manager preview and saved device output. The [synthetic omission](../fixtures/manager/readbacks/urpf-omitted.cfg) keeps the interface but drops its reverse path check. Rosetta looks for the same interface header and command from the proposal in each view. It reports `sdwan-running-urpf-line-not-found` or `running-urpf-line-not-found` when that pair is absent. Moving the line to another interface or changing the mode also triggers the warning. An unreadable view cannot establish an omission.

Matching text leaves the managed setting unsupported. A text comparison cannot verify the service VPN, the router's behavior or the controller's command qualification.

No managed CLI example is promoted here. To qualify managed support, first verify a controlled command on the exact cEdge and Manager release pair, then compare Manager preview with both `show sdwan running-config` and `show running-config`. An accepted push without both readbacks is a failure. A future synthetic candidate should use documentation-only prefixes and an isolated service-VPN interface, with no test traffic or forwarding claim.

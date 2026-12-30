# Static client protection on Ethernet

Rosetta can record a client's VLAN, IPv4 address, MAC address and physical port, then compare those values after a change. A matching configuration cannot establish whether the switch admits that host or blocks any other host. Keep forwarding checks open until the target hardware has passed them.

## Choose a profile

| Profile and examples | Binding and source guard | ARP inspection and deployment limits |
| --- | --- | --- |
| [Cisco IOS](../fixtures/research/ios.json) | [Catalyst 3750-X IOS 15.2(3)E](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_ip___source_guard.html) uses MAC, VLAN, IPv4 and interface in that order. Source IP and MAC mode needs port security, DHCP snooping and Option 82. | Check server support for Option 82. [Catalyst inspection](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_dynamic_arp_inspection.html) can use an explicit ARP ACL on a static segment. |
| [Autonomous IOS XE](../fixtures/research/iosxe.json) | [Catalyst 9500 17.17](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/command_reference/b_1717_9500_cr/security_commands.html) uses the Catalyst binding order. Verify model support for `ip verify source mac-check`. Exclude 9500X from that example. | [Catalyst 9500 inspection](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/configuring_dynamic_arp_inspection.html) uses static permits or DHCP fallback. Do not apply these examples as SD-WAN Manager payloads. |
| [NX-OS](../fixtures/research/nxos.json) | [Nexus 9000 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ipsg.html) uses IPv4, MAC, VLAN and interface. Set `feature dhcp` and enable snooping for guard. A static entry can cover its own port and VLAN. | Check the effective `ipsg` and [DAI](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dai.html) `arp-ether` TCAM regions, platform exceptions, vPC and relay behavior. A trunk exemption cannot remove the access port's binding requirement. |
| [EOS](../fixtures/research/eos.json) | The [4.37.1F manual](https://www.arista.com/en/um-eos/eos-ipv4) shows a global binding with IPv4 before MAC. The command-mode label and examples differ. cEOSarm 4.35.8M accepted the global form. | A manual entry can supply the modeled binding. Confirm ASIC behavior, trust, Option 82 and the exact mode of any trunk exemptions. Port-channel bindings remain outside this physical-port model. |

For IOS XR, managed IOS XE, SONiC and VyOS consult the [platform inventory](../inventory/qualification.md). Hardware and management models differ. Rosetta keeps the [C-NIM](managed-cnim-snooping.md), [XR](xr-snoop.md) and [AsterNOS](sonic-asternos-source-guard.md) paths separate.

## Review a change

The source-binding list in the [OpenNV YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) keys each client by MAC and VLAN and requires unique IPv4 addresses within that VLAN. Repeating a MAC or IP on a different port of the same VLAN is ambiguous. An identical address in an isolated second VLAN remains distinct. A binding outside the port's access or explicit trunk VLANs fails. The parser requires an explicit untrusted Layer 2 port and refuses routed, aggregated and trusted endpoints.

The [IOS XE 17.10 example](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-10/configuration_guide/sec/b_1710_sec_9300_cg1/m9_1710_sec_ip_src_guard_cg.html) includes `0100.0230.0002`. Its first octet marks a group address. The [negative test](../tests/opennv/test_source_binding_syntax.py) preserves that example and the positive case uses a synthetic unicast replacement.

For static Catalyst hosts, the permit list is independent of source guard. For example, the following fragment binds one host and permits its ARP requests.

```text
vlan 231
!
arp access-list CLIENTS
 permit ip host 192.0.2.31 mac host 0200.0000.0031
!
ip arp inspection filter CLIENTS vlan 231 static
ip arp inspection vlan 231
ip source binding 0200.0000.0031 vlan 231 192.0.2.31 interface GigabitEthernet1/0/1
interface GigabitEthernet1/0/1
 switchport
 switchport mode access
 switchport access vlan 231
!
```

With `static`, unmatched hosts encounter an implicit deny. A binding excluded by the static filter fails validation. Without `static`, the filter can fall back to DHCP snooping, so the modeled VLAN needs snooping. The subset accepts exact host permits and rejects wildcard entries, overlapping filters and conflicting partial merges. Confirm the complete host list before attaching the filter. The render output is a persistent configuration snapshot. Plan a staged activation for live changes.

## Isolated cEOS observations

The [lab instructions](../lab/eos/README.md#static-client-protection) use one CPU, 3 GiB and no external network. Each trial used a fresh guest. The trial directories contain only selected synthetic lines, bounded results, runner revisions, timing and digests.

1. [First attempt](../fixtures/captures/eos/source-guard/trial-1/observations.json) found that bridging replaces plain snooping. Two snapshots agreed.
2. [Second attempt](../fixtures/captures/eos/source-guard/trial-2/observations.json) confirmed that change. An unexpected binding spelling stopped the selector. The CLI result for this step was inconclusive.
3. [Access test](../fixtures/captures/eos/source-guard/trial-3/observations.json) confirmed the DHCP, Option 82, VLAN, bridging and static binding changes and all five reversals. The switch returned `02:00:00:00:00:31` for `0200.0000.0031`. It omitted default switchport and access mode lines. The [offline comparison](../tests/opennv/test_static_source_protection.py) supplies those two commands from the recorded setup. The DAI VLAN, DAI trust and IP source guard commands each returned unavailable. This result is specific to the lab image.
4. [First trunk setup](../fixtures/captures/eos/source-guard/trial-4/observations.json) returned the trunk mode and allowed list. The selector could not verify separate VLAN declarations and stopped.
5. [Grouped trunk setup](../fixtures/captures/eos/source-guard/trial-5/observations.json) confirmed `vlan 231-232,239`. The guest accepted direct bridging, Option 82 and that DHCP snooping range. Trunk source guard and the exemption in both global and interface contexts returned unavailable. The static binding using `vlan 231-232,239` returned invalid input. Rosetta can ingest this documented range for analysis. It flags the scope for review and emits one command per VLAN.
6. [Expanded trunk test](../fixtures/captures/eos/source-guard/trial-6/observations.json) repeated the rejection and then used three individual commands. All succeeded. Both final snapshots listed the same entries in VLAN order 231, 239, 232. Rosetta sorts the binding table by VLAN and MAC. The regression compares the actual recorded order and spelling against the parsed range and the individual command fixtures.

## Hardware checks still open

On an isolated target switch, confirm the supported interfaces, release, forwarding resources and trust boundary. Capture the effective binding table and programmed filters. Use a permitted static host and a DHCP client on separate Ethernet ports, then check the result for a mismatched IP, MAC, port and VLAN one at a time. Record permitted and dropped traffic, DHCP renewals, failover and recovery after a restart. Repeat on each intended trunk and verify the exemption on other ports. Preserve sanitized observations with exact release and hardware inventory. The cEOS results here cover CLI behavior only.

# Ethernet breakout projection

This optional projection models a narrow set of global breakout statements. It does not claim that a selected lane mode is supported by every line card, optic, port group, or software release. Hardware qualification must check the exact platform and module documentation and verify the resulting child interfaces and forwarding state.

## Supported forms

### Classic IOS adapter direction

The [IOS hardware examples](../fixtures/hardware/ios.json) describe two different changes to a port group. Identify the adapter and line card before evaluating either form.

* On a WS-X6904-40G, a FourX adapter exposes four 10G Ethernet interfaces. The [Cisco campus guide](https://www.cisco.com/c/dam/en/us/td/docs/solutions/CVD/Apr2014/CVD-CampusWiredLANDesignGuide-APR14.pdf#page=90) shows the standalone command. The VSS version on page 53 identifies the owning switch. The model preserves the context and allows groups 1 and 2.
* A CVR-4SFP10G-QSFP adapter combines a set of four 10G connections into a 40G interface. The [Supervisor 6T guide, table 10-3](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_4_sy_swcg_6T/configuring_interfaces.pdf#page=15) lists the supported ports below. Power limits restrict each group to one 40G port. The projection covers the standalone IOS 15.4SY example.

| Line card | Group 1 | Group 2 | Group 3 | Group 4 |
|---|---|---|---|---|
| C6800-8P10G | 9 | 10 | — | — |
| C6800-16P10G | 17 | 19 | — | — |
| C6800-32P10G | 33 | 34 | 37 | 38 |

For example, these are two independent hardware scenarios.

```text
hw-module switch 1 slot 1 operation-mode port-group 2 TenGigabitEthernet
```

```text
hw-module slot 1 operation-mode port-group 1 fortyGigabitEthernet
```

The command omits the chassis, card SKU and existing port assignments. A syntactically valid slot or group may be unusable. Check the full physical map and affected neighbors, preserve the previous operation mode and interface configuration, then verify child names, optics, link state, traffic and rollback on matching hardware. A virtual guest cannot qualify the adapter.

### Catalyst IOS XE and EOS

For the Catalyst 9300, IOS XE 17.14 uses module 1 and stack members 1 through 8. The command selects a port or a contiguous ascending range. The model represents positions 1 through 4 because the C9300X-NM-4C allows four. The C9300-NM-2Q uses only 1 and 2. On C9300X-48HXN with C9300X-NM-2C, only port 1 supports breakout. The two C9300X modules exclude breakout with 100G QSFPs. The command alone does not identify the module. The [stack and module examples](../fixtures/hardware/iosxe.json) record their assumptions.

The [EOS examples](../fixtures/hardware/eos.json) target port group 1 on **DCS-7050Q-16**. Select `Et15/1-4` for the QSFP+ port or `Et17-20` for the SFP+ ports. Changing the selection can restart the forwarding agent and interrupt service. The EOS guide gives different port assignments for DCS-7050QX-32S in its layout table and command reference. That model remains unresolved. Group 2 also needs separate verification.

The adapter rejects unknown forms, duplicate EOS group declarations, and overlapping IOS XE port declarations for one switch and module. No `no` form or operational command is modeled. Round-trip validation checks representation only.

## References

- [Cisco Catalyst 9300 Series Switches, IOS XE 17.14 Interface and Hardware Components Configuration Guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-14/configuration_guide/int_hw/b_1714_int_and_hw_9300_cg.pdf#page=24)
- [Arista EOS 4.37 Ethernet Ports](https://www.arista.com/en/um-eos/eos-ethernet-ports)
- [Arista EOS User Manual, Ethernet port groups](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=1362)

## NX-OS, IOS XR, and managed IOS XE

The NX-OS projection supports per-port `interface breakout module 1 port N map 10g-4x|25g-4x` for a single port or ascending port range. Cisco NX-OS 10.7 documentation shows the per-port form and explains that applying it removes prior configuration from affected 40G interfaces. It differs from the module-level form, which can reload the module. This subset bounds the module to 1 and ports to 1–64 because the reviewed examples target Nexus 9300 hardware; it does not assert that all of those ports support either map. Some models restrict breakout to selected port groups or require a reload for other forms.

The IOS XR projection supports one even/odd adjacent port pair at location `0/RP0/CPU0` in `4x10` or `4x25` mode. The sourced example is NCS 5500 IOS XR 25.x. Port groups, line cards, supported optics, sibling-port state, and mixed-mode restrictions remain platform-specific. The command changes physical interface inventory and is not a lab-safe action by itself.

For managed IOS XE, the typed form is limited to `hw-module subslot 0/2 breakout 10g port native_port_0|native_port_4|native_port_8|all`. Cisco’s qualified command reference describes the 8500-12X4QC Bay 2 mapping and says the command is qualified for SD-WAN Manager CLI templates beginning in 17.14.1a. Controller mode also requires `no interface` commands to clear obsolete parent or child interface configuration so Manager-visible configuration matches the breakout. Those destructive cleanup commands are deliberately outside this projection, so the breakout command alone is not a complete controller-mode change plan.

The three added platform forms model persistent command syntax and reject overlapping selections. They do not test whether a real port supports a selected mode, apply any command, or claim a resulting physical link. Hardware qualification must use the exact chassis, module, port map, transceiver and software release in an isolated change window.

The [hardware inventory](../inventory/hardware.md) records each example, source, port assumption and remaining checks.

## Additional references

- [Cisco Nexus 9000 NX-OS Interfaces Configuration Guide, Release 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_overview_9x.html)
- [Cisco Nexus 9000 NX-OS Interfaces Configuration Guide, Release 10.6(x), breakout syntax and 25G map](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-106x.pdf#page=140)
- [Cisco NCS 5500 IOS XR 25.x, Preconfiguring Physical Interfaces](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/interfaces/25xx/configuration/guide/b-interfaces-hardware-component-cg-ncs5500-25xx/preconfiguring-physical-interfaces.pdf#page=8)
- [Cisco IOS XE Catalyst SD-WAN Qualified Command Reference, Interface Commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

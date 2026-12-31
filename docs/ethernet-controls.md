# Ethernet port configuration and lab boundaries

Rosetta records explicit port settings in `interfaces/interface/config/ethernet`. The profile selects command syntax and validation rules. A missing leaf means the setting was absent from the input. It does not tell us the operational value. Global polling intervals, fast-linkup parameters, tracking groups and UDLD message time live under `system/config/ethernet`. SONiC port and L3 fields retain their separate CONFIG_DB mappings.

| Profile | What the model records | Dependencies to check |
|---|---|---|
| [IOS](../fixtures/hardware/ios.json) | Numeric or automatic speed, duplex, receive pause, UDLD port state, transceiver polling | Copper and optical modes vary by port. The [CGS 2520 polling case](https://www.cisco.com/c/en/us/td/docs/switches/connectedgrid/cgs2520/software/release/15-2-3-ea/tempwrdom.html) uses 30–599 seconds. |
| [Autonomous XE](../fixtures/hardware/iosxe.json) | Separate controls or a combined `port-settings` command, receive pause, UDLD interval and port state, optics polling | The [Catalyst 9300 combined form](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_interface_characteristics.html) orders speed, duplex and negotiation. Its [17.13 polling example](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-13/command_reference/b_1713_9300_cr/interface_and_hardware_commands.pdf#page=68) uses 300–3600 seconds. |
| [Managed XE](../fixtures/hardware/iosxe_sdwan.json) | Explicit negotiation controls on 10G SFP+ ports and selected 26.2.1 RJ45 `port-settings` combinations | Confirm [qualified syntax](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html), controller ownership, preview, attachment and deployed configuration for the exact model. |
| [NX-OS](../fixtures/hardware/nxos.json) | 25G negotiation, RS-IEEE FEC, receive pause, UDLD feature and aggressive mode | [Copper 25G](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-105x/m_configuring_basic_interface_parameters_93x.html) requires a matching negotiated link. The disabled variant is a negative test. |
| [IOS XR](../fixtures/hardware/iosxr.json) | Speed, ingress flow control, standard FEC and explicit carrier timers | The [Cisco 8000 carrier-delay reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/ethernet-interface-commands.html) gives an effective floor of 10 ms. Smaller configured values trigger review. Separate timer commands can overwrite each other, so the parser requires a single statement. |
| [EOS](../fixtures/hardware/eos.json) | Numeric speed and duplex with optional forced or auto mode, independent pause directions, open error correction and upstream/downstream tracking roles | Consult the [Ethernet ports guide](https://www.arista.com/en/um-eos/eos-ethernet-ports) for media and breakout constraints. Confirm sibling lanes are unused before any isolated breakout test. |
| [SONiC](../fixtures/hardware/sonic.json) | PORT speed, FEC, autonegotiation, training and fast-linkup switch, plus global fast-linkup timers | Check [port schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port.yang), HWSKU, ASIC and driver. The [VS readback](../fixtures/captures/sonic/campaigns/sonic-research-21/sonic-fast-linkup-port.json) covers stored strings. |
| [VyOS](../fixtures/hardware/vyos.json) | Numeric or automatic speed, duplex, disabled flow control and disabled link detection | Check [Ethernet configuration](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) and NIC driver support. [The guest trial](../fixtures/captures/vyos/links/) verified commit and readback of disabled link detection. |

`check-device` reports configuration equality separately from hardware review. The [cEOS trials](../fixtures/captures/eos/link/) show why this matters. A 100 Mbps command persisted where a 1 Gbps command was rejected. The virtual guest retained both pause directions. These results cannot measure advertised capabilities, link stability, pause response or errors on a wire.

## Physical verification

Use a spare, isolated port pair with documented speed, media, lane mapping, firmware and FEC support. Save both endpoints' baseline settings and counters. Confirm the partner capabilities, train the link, measure at the requested rate, and compare error counters with a known-good control. Change one variable at a time. For flow control, verify both directions under controlled congestion. For carrier delay, record time-stamped physical and routing events during loss and recovery. For UDLD, verify both ends support the selected mode and confirm recovery procedures before introducing a one-way fault.

Keep sanitized before and after configurations, version information, observed counters and expected outcomes with the case. Record failures as new observations. A successful run on another platform or release must leave the earlier failure visible.

## Compare two handoff configurations

```sh
rosetta check-ethernet-pair eos fixtures/devices/ethernet/eos.cfg \
  ios fixtures/devices/ethernet/ios.cfg
```

The two synthetic fragments use a fixed 100 Mbps full-duplex link and matching left-to-right pause settings. They exercise syntax from the [EOS Ethernet ports guide](https://www.arista.com/en/um-eos/eos-ethernet-ports) and [Catalyst 3750-X interface guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swint.html). They are independent examples, with no physical link between those platforms in the lab.

Supply `--left-port` and `--right-port` with the exact modeled interface names if either input has multiple physical ports. Each input must parse and round-trip completely. Both ports must have an explicit, matching rate. Mismatched duplex, opposing explicit negotiation choices, disabled ports, incompatible explicit same-profile FEC settings, or sending pause to a receiver configured to ignore it fail this comparison. Output indicates which direction was compared.

Exit 0 means the explicit rate and other comparable settings agree. Exit 1 means a mismatch, missing rate, invalid configuration or ambiguous selection. Exit 2 denotes an input or invocation error. Review entries keep unknowns visible, including absent duplex and negotiation values, missing pause direction, and cross-platform FEC naming. A match makes no claim about operational state, optical compatibility, flow control counters, encapsulation, VLANs or IP reachability. Use [extranet checks](ethernet-wan.md) for the separate RIPv2 policy agreement.

### Compare the VLAN settings too

A matching rate can hide a wiring mistake. If one trunk puts untagged traffic on VLAN 222 and the other uses VLAN 223, the same frame can enter a different network. [The six-port cEOS test](../lab/eos/vlan_path/README.md) shows what moved when the native VLAN changed.

For physical switch ports, `check-ethernet-pair` compares access or trunk mode, access IDs, native VLANs and allowed VLAN sets. It compares the final set after additions and removals. `trunk-vlans-left-only` and `trunk-vlans-right-only` identify the side with extra permitted VLANs. The report omits actual VLAN IDs and port names. A deliberate access VLAN translation needs separate review.

SONiC may supply a physical port through VLAN membership rows alone. Use the exact port selectors for multiple ports. A single untagged membership is an access port. A tagged-only trunk has no untagged member. An omitted CLI native VLAN is unknown. Missing modes, incomplete lists, an excluded native VLAN, voice and priority tagging or policy inherited from a bundle can prevent a pass. Check the intended aggregate separately.

## Managed XE copper ports

Cisco introduced [combined port settings](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) in IOS XE Catalyst SD-WAN 26.2.1. The [seven hardware cases](../fixtures/hardware/iosxe_sdwan.json) exercise each nonempty subset of speed, duplex and auto-negotiation in that order. Omitted values retain their existing state. The model keeps them absent and requires review before replacing other Ethernet settings.

This subset assumes a physical GigabitEthernet RJ45 port with a three-part port number. Interface names alone cannot identify a transceiver. Exclude SFP and SFP+ ports and confirm actual speed and duplex options on the installed module. The model limits fixed rates here to 10, 100 and 1000 Mbps, rejects half duplex at 1000 Mbps and rejects automatic duplex with explicitly disabled negotiation. The examples leave advertisement lists and partial reset requests outside the supported subset.

Review the Manager preview and the deployed `show running-config yang` output. Ordinary running configuration can display separate commands for the same settings. A spelling difference alone cannot establish drift or verify the negotiated result. Compare the working port, the far end and error counters on the intended hardware.
# Ethernet interface names and ranges

IOS and IOS XE range expansion accepts these spaced and compact Ethernet
interface spellings, case-insensitively. It expands ranges to the canonical
long interface names used by the shared interface model.

| Canonical name | Accepted alias |
| --- | --- |
| `GigabitEthernet` | `Gi` |
| `TenGigabitEthernet` | `Te` |
| `TwentyFiveGigE` | `Twe` |
| `FortyGigabitEthernet` | `Fo` |
| `HundredGigE` | `Hu` |

For example, `interface range Gi 1/0/1 - 2` expands to
`interface GigabitEthernet1/0/1` and `interface GigabitEthernet1/0/2`.
The matching logic treats spaced and compact aliases as the same port when
checking for overlapping declarations. Cisco documents spaced and compact
forms, including `gi 1/0/1` and `gi1/0/1`, on Catalyst 3850 IOS XE 3SE. The
Catalyst 9600 IOS XE 26.x interface guide lists the aliases `gi`, `twe`, `fo`,
and `hu` for their corresponding Ethernet interface types. Availability of a
particular interface type still depends on the device and installed hardware.

## Vendor references

- [Catalyst 9600 IOS XE 26.x Configuring Interface Characteristics](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/26-x/configuration_guide/int_hw/b_26x_int_and_hw_9600_cg/configuring_interface_characteristics.html)
- [Catalyst 3850 IOS XE 3SE Configuring Interface Characteristics](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3850/software/release/3se/int_hw_components/configuration_guide/b_int_3se_3850_cg/b_int_3se_3850_cg_chapter_010.html)

## SD-WAN Manager and 10G optical ports

The [Cisco upgrade and template guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html) distinguishes a 10G interface fitted with a 1GE SFP from one fitted with a 10GE SFP+. A port name alone cannot establish the module type. The [three device-side examples](../fixtures/hardware/iosxe_sdwan.json) preserve explicit negotiation choices.

| Router, image and module | Device-side setting | Verification |
|---|---|---|
| C8500-12X, 17.6.3a, 10GE SFP+ | `no negotiation auto` | Check the OFF choice in the feature template before upgrading. |
| C8500-12X, 17.6.4, supported 1GE SFP | `negotiation auto` | Check the detected speed and partner on the 10G interface. |
| C8300, 17.15.1 or later, 10GE SFP+ | `negotiation auto` | Check Manager delivery, effective link type and traffic at both ends. |

The guide also identifies the C8500L-8S4X at the 17.15.1 boundary. On some combinations the reported link type stays forced regardless of the configured value. The [C8500 bay guide](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8500/software-configuration-guide/c8500-software-config-guide/overview-of-c8500/bay-configuration-c8500-12x4qc.html) explains why a 1G module can retain a TenGigabitEthernet interface name. Confirm the exact PID, slot and software release in the [transceiver matrix](https://tmgmatrix.cisco.com/). The parser constrains the standalone negative form in the managed profile to a three-component TenGigabitEthernet port. It cannot determine the installed optic. These are documentation-based examples awaiting a managed edge and physical peer.

# Move spanning-tree settings between switches

Rosetta can move the access VLAN, host port role and BPDU Guard together. If a target cannot represent a setting, translation stops. Always confirm what connects to the port. A setting that works for a single host can interrupt a switch uplink.

## Try the Cisco IOS XE to Arista EOS example

A host uses VLAN 53 on [GigabitEthernet1/0/9](../fixtures/devices/stp/iosxe.cfg). The new port is [Ethernet1](../fixtures/devices/stp/eos.cfg). The [intermediate OpenConfig JSON](../fixtures/devices/stp/openconfig.json) names the same port in both the interface list and the spanning-tree settings.

Run these commands from the repository root after installation.

```sh
sample=fixtures/devices/stp
rosetta parse iosxe "$sample/iosxe.cfg" --openconfig > host.json
rosetta validate host.json --openconfig --target eos --rename-interface GigabitEthernet1/0/9=Ethernet1
rosetta translate eos host.json --openconfig --rename-interface GigabitEthernet1/0/9=Ethernet1 > host.cfg
diff -u "$sample/eos.cfg" host.cfg
```

On our virtual Arista switch the [running configuration](../fixtures/devices/stp/eos-returned.cfg) omitted the default access mode. The switch reported both its administrative and operational modes as static access on VLAN 53. Rosetta can use that [saved status](../fixtures/devices/stp/eos-switchport.json) to check the missing information. Compare the two OpenConfig files with the **same destination port name**.

```sh
rosetta parse eos host.cfg --openconfig > requested.json
rosetta parse eos "$sample/eos-returned.cfg" --openconfig --eos-switchports "$sample/eos-switchport.json" > returned.json
diff -u requested.json returned.json
```

Both comparisons should show no differences. Without matching port status, Rosetta leaves the missing mode unresolved.

## Which settings travel together?

| Target | Global mode and priority | Physical switchport controls |
| --- | --- | --- |
| Cisco IOS, standalone IOS XE, NX-OS | Rapid PVST and per-VLAN priorities. MST region, revision, VLAN assignments and instance priorities. | Host edge, BPDU Guard, BPDU filtering, root guard, loop guard and explicit guard override `none` |
| Managed IOS XE | Rapid PVST | PortFast, explicit BPDU Guard enablement and root guard on a qualified LAN port. Check Manager preview and device readback. |
| Arista EOS | Rapid PVST, RSTP and MSTP, including nonzero MST instance numbers | Edge or automatic edge detection, BPDU Guard, BPDU filtering, root guard, loop guard and `none` |
| SONiC | MST mode and explicit hello, forward delay and max age timers | Keep per-port entries in native CONFIG_DB. The port enable field and BPDU shutdown option need separate representation. |

Use `--target` for OpenConfig validation. Supply an explicit VLAN for an access port. On classic IOS, `spanning-tree portfast disable` overrides the global default. Rosetta keeps that override separate from a port that inherits the default. Loop guard and an edge role cannot be combined.

For a directly connected server carrying several VLANs, Rosetta requires an explicit edge command on the trunk. The examples use `spanning-tree portfast trunk` on classic IOS and [IOS XE 26.x](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/26-x/configuration_guide/lyr2/b_26x_lyr2_9300_cg/configuring_optional_spanning_tree_features.html), `spanning-tree portfast edge trunk` on [IOS XE 17.16](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-16/command_reference/b_1716_9300_cr/layer_2_3_commands.pdf#page=161) and `spanning-tree port type edge trunk` on NX-OS. A trunk alone never implies an edge role. IOS XR attachment circuits and VyOS bridges are outside this conversion.

Rosetta uses the bundled [spanning-tree model](../ntc_rosetta/yang/openconfig/release/models/stp/openconfig-spanning-tree.yang) and [identities](../ntc_rosetta/yang/openconfig/release/models/stp/openconfig-spanning-tree-types.yang). Select one protocol at a time. The bundled model excludes MST instance zero and bridge priority zero. Keep those values in native form. SONiC PVST remains distinct from Rapid PVST.

## What the virtual switches returned

- **Arista cEOSarm-lab 4.35.8M** retained the expected settings through [seven protection changes](../fixtures/captures/eos/stp-guard/observations.json) and [five filtering and reset checks](../fixtures/captures/eos/stp-filter/observations.json). Each stage has two reads. The [Arista reference](https://www.arista.com/en/um-eos/eos-spanning-tree-protocol) describes `spanning-tree bpdufilter disable` as removing the line. This image kept it on both reads. Only the reset removed it. The switch also kept `spanning-tree guard none` until reset.
- **SONiC VS** returned the supplied fields and types in [five CONFIG_DB examples](../fixtures/captures/sonic/campaigns/sonic-stp-5/manifest.json). The [pinned SONiC schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-spanning-tree.yang) distinguishes MST edge settings from PVST PortFast. A database match says nothing about the active spanning-tree process.

**BPDU filtering can hide a loop.** Treat an explicit filter setting, a disabled guard and a port that inherits global defaults as different cases. Before rollout, check the device-wide defaults, the role of each peer, the response to control frames, recovery after the condition clears and persistence after restart. The experiments used isolated ports with no attached switch. They establish saved configuration only.

For release-specific syntax see the [Catalyst IOS reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_1_se/command/reference/cr_2960/cli3.html), [Catalyst 9300 IOS XE reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/command_reference/b_179_9300_cr/layer_2_3_commands.html), [Nexus spanning-tree extensions](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-stp-extensions.html) and [Catalyst SD-WAN qualified commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-lan-switching.html).

## Replay the checks

```sh
python -m tools.replay_snippets --feature STP --feature 'STP edge protection' --jobs 3
```

With the verified local images configured, the following runs the two independent guests together when resources permit. The last command checks filter changes on a fresh Arista instance.

```sh
python -m lab.batch --eos stp-guard --sonic campaign-stp-5.json
python -m lab.batch --eos stp-filter
```

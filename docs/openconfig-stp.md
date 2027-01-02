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

**BPDU filtering can hide a loop.** Treat an explicit filter setting, a disabled guard and a port that inherits global defaults as different cases. Before rollout, check the device-wide defaults, the role of each peer, the response to control frames, recovery after the condition clears and persistence after restart. Those readback trials used isolated ports with no attached switch. We tested forwarding separately below.

For release-specific syntax see the [Catalyst IOS reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_1_se/command/reference/cr_2960/cli3.html), [Catalyst 9300 IOS XE reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/command_reference/b_179_9300_cr/layer_2_3_commands.html), [Nexus spanning-tree extensions](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-stp-extensions.html) and [Catalyst SD-WAN qualified commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-lan-switching.html).

## What happened to traffic?

**Removing a single port exception stopped traffic the next time a switch connected.** We translated the IOS XE example above to Ethernet2 on cEOSarm-lab 4.35.8M. We then attached a Linux bridge on that port inside an isolated guest. It sent two spanning-tree control messages (BPDUs) during each five-second observation window.

Ethernet3 sent four test broadcasts per stage. Ethernet4 was on the same VLAN as the test port. Ethernet6 was on a different VLAN.

| Ethernet2 setting | Peer present | Port status | Frames received on Ethernet2 |
| --- | --- | --- | ---: |
| Guard enabled on the port | No | Connected | 4 of 4 |
| Same settings | Yes | Error disabled | 0 of 4 |
| Peer removed and port reset | No | Connected | 4 of 4 |
| Global guard enabled with a local exception | Yes | Connected | 4 of 4 |
| Local exception removed and port reset | Yes | Error disabled | 0 of 4 |
| Peer removed and port reset again | No | Connected | 4 of 4 |
| Global guard removed and global filtering enabled | No | Connected | 4 of 4 |
| Both defaults removed | No | Connected | 4 of 4 |

The other VLAN 53 port received all 32 frames. VLAN 54 received none. Each recovery used `shutdown` followed by `no shutdown` after disconnecting the peer. These observations cover manual recovery and outbound delivery on one virtual release. The [automatic recovery and filter tests](#can-a-guarded-port-recover-automatically) below used separate guests. Hardware behavior and startup persistence remain open.

[Saved results](../fixtures/captures/eos/stp-live/observations.json) · [Image and test details](../fixtures/captures/eos/stp-live/provenance.json) · [Lab steps](../lab/eos/stp_live/probe.py) · [Offline tests](../tests/opennv/test_stp_live.py)

### Check for a lost exception

Run this comparison on the two saved configuration excerpts. Both contain the same global default. Only the first has `spanning-tree bpduguard disable` under Ethernet2.

```sh
rosetta check-device eos fixtures/devices/stp/eos-override.cfg \
  --readback fixtures/devices/stp/eos-inherited.cfg
```

Expect exit code 1, `"comparison": "different"` and one changed field, `interfaces/interface/config/eos-bpdu-guard`. The excerpts contain the selected settings in Rosetta's output order. They omit unrelated switch configuration and the implicit access mode.

### How defaults are stored

The native model records guard and filtering separately under `system/config/stp-edge-defaults`. An absent setting leaves that default unspecified. An explicit global `no` command requests a reset and may disappear on readback. A local `disable` command overrides the corresponding switch default. Check whether the port actually operates as an edge before drawing conclusions about protection.

| Profile | Global guard example | Source |
| --- | --- | --- |
| Classic IOS | `spanning-tree portfast bpduguard default` | [IOS LAN Switching](https://www.cisco.com/c/en/us/td/docs/ios/lanswitch/command/reference/lsw_book/lsw_s2.html) |
| Standalone IOS XE | `spanning-tree portfast edge bpduguard default` | [Catalyst 9200 26.x](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/26-x/command_reference/b_26x_9200_cr/layer_2_3_commands.html) and [Catalyst 9300 17.9 notes on the shorter form](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/command_reference/b_179_9300_cr/layer_2_3_commands.html) |
| NX-OS | `spanning-tree port type edge bpduguard default` | [Nexus 7000 Layer 2](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/layer2/command/cisco_nexus7000_layer2_command_ref/cisco_nexus7000_layer2_command_ref_chapter_0111.html) |
| EOS | `spanning-tree edge-port bpduguard default` | [Arista spanning tree](https://www.arista.com/en/um-eos/eos-spanning-tree-protocol) |

The port role is a separate setting. For example, these two lines on a Nexus switch request an edge role for access ports and BPDU Guard for edge ports. Check every attached device before applying a switch-wide change.

```text
spanning-tree port type edge default
spanning-tree port type edge bpduguard default
```

Rosetta also preserves `spanning-tree port type network default` on NX-OS. With Bridge Assurance enabled, a host on a network port can end up blocked. On IOS and standalone IOS XE, `spanning-tree portfast edge default`, `network default` and `normal default` have distinct roles. Check the release. The [Catalyst 2960](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_1_se/command/reference/cr_2960/cli3.html) and [Catalyst 3850](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3850/software/release/16-9/configuration_guide/lyr2/b_169_lyr2_3850_cg.pdf#page=81) guides also show the shorter `spanning-tree portfast default`. The [IOS command history](https://www.cisco.com/c/en/us/td/docs/ios/lanswitch/command/reference/lsw_book/lsw_s2.html) dates the role keywords to 12.2(33)SXI. The native model's `port-role` records the spelling and whether the request sets or removes the role.

The corresponding filter command uses `bpdufilter` in place of `bpduguard`. Use `rosetta parse` without `--openconfig` for these switch-wide settings. The bundled OpenConfig model represents the port controls, so Rosetta rejects conversion of global defaults. Expanding them to today's port list would lose the policy for future ports. The managed IOS XE profile still needs separate evidence.

## Can a guarded port recover automatically?

**Setting a timer alone left the test port down.** We connected a Linux bridge to the translated Ethernet2 access port, observed the shutdown and disconnected the bridge. On cEOSarm-lab 4.35.8M we then watched for recovery without changing the port configuration.

| Recovery setting | Last blocked sample | First connected sample | Frames delivered after the wait |
| --- | ---: | ---: | ---: |
| Recovery off, BPDU timer 30 s, shared timer 90 s | 43.2 s | Manual reset needed | 0 of 4 |
| Recovery on, BPDU timer 30 s, shared timer 90 s | 31.2 s | 33.2 s | 4 of 4 |
| Recovery on, BPDU timer removed, shared timer 30 s | 31.0 s | 33.0 s | 4 of 4 |

Times start immediately before creating the peer. They include guest setup and polling. They do not measure the exact delay from receipt of the first BPDU. The second VLAN 53 port received all four broadcasts at each sample. The control port on VLAN 54 received none.

[Recovery samples](../fixtures/captures/eos/stp-recovery/observations.json) · [Initial run](../fixtures/captures/eos/stp-recovery/provenance.json) · [Tests](../tests/opennv/test_stp_recovery_lab.py)

### Can filtering prevent a guard shutdown?

Our first prediction was wrong. We expected a port with `spanning-tree bpdufilter enable` to keep forwarding while the guard was enabled. It entered the error-disabled state. The global filter with an explicit port guard also left the port down.

On a fresh switch, we kept the interface filter enabled and changed only the guard. Each time the peer sent two BPDUs. We removed the peer and reset the port between tests.

| BPDU Guard | Reason reported by EOS | Test frames received |
| --- | --- | ---: |
| Enabled | `bpduguard` | 0 of 4 |
| Disabled | No error | 4 of 4 |
| Enabled again | `bpduguard` | 0 of 4 |

[Fresh-switch observations](../fixtures/captures/eos/stp-precedence/observations.json) · [Test details](../fixtures/captures/eos/stp-precedence/provenance.json)

Rosetta flags this combination for review. The tests retain the original failed prediction and compare new runs against the repeated observation. This result covers one cEOS release and an isolated access link. It does not establish general BPDU forwarding behavior, recovery with a continuing fault, or what physical hardware will do.

### Which settings belong together?

Use the native model for recovery. In the following EOS example, the first line authorizes a retry for BPDU Guard, the second sets the shared interval, and the last sets a different interval for this cause.

```text
errdisable recovery cause bpduguard
errdisable recovery interval 90
errdisable recovery cause bpduguard interval 30
```

`no errdisable recovery cause bpduguard interval` restores the shared interval for this cause. Dropping the last word changes the command to disable retries. Rosetta keeps the two operations separate.

| Native profile | Shared timer | Scope and reference |
| --- | --- | --- |
| [Cisco IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/fundamentals/command/Cisco_IOS_Configuration_Fundamentals_Command_Reference/D_through_E.html) | 30–86,400 s | Separate cause and timer. Preserve the argument on a numeric timer reset. |
| [Standalone IOS XE, Catalyst 9300](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/16-10/command_reference/b_1610_9300_cr/interface_and_hardware_commands.html) | 30–86,400 s | `errdisable detect cause bpduguard shutdown vlan` requests per-VLAN shutdown. Verify containment on hardware. |
| [Nexus 9000 NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_basic_interface_parameters_93x.html) | 30–65,535 s | The [timer reset](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_e_cmds.html) can include the numeric argument. |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-data-transfer) | 30–86,400 s | On the virtual switch the separate BPDU timer accepted 30 and 86,400 and rejected 29 and 86,401. We checked recovery at 30 seconds only. |

Cisco examples here follow the cited command references. No managed IOS XE behavior is implied. Keep cause settings and timers in their source profile. The OpenConfig export rejects these controls to avoid losing the shutdown or retry policy.

## What SONiC stored

Rosetta reads and writes `STP_VLAN` and `STP_VLAN_PORT` alongside the global and interface configuration. The [source schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-spanning-tree.yang) makes the VLAN and port separate references. Rosetta checks the VLAN declaration, STP rows and matching VLAN membership, and warns about costs left under disabled settings. It preserves an absent optional `vlanid` and keeps the port cost scoped to a VLAN and interface pair.

```sh
rosetta parse sonic fixtures/devices/stp/sonic-pvst.json > tree.json
rosetta translate sonic tree.json > returned.json
```

[Ten database comparisons](../fixtures/captures/sonic/campaigns/sonic-stp-vlan-10/manifest.json) covered tagged and untagged links, a port channel, priorities, costs, timers and disabled settings. In a separate [service check](../fixtures/captures/sonic/stp-service/observation.json) all 18 fields in the [VLAN 53 example](../fixtures/devices/stp/sonic-pvst.json) came back. The number of spanning-tree keys in CONFIG_DB rose from zero to four. The application and state databases had none at either snapshot.

The [SONiC PVST design](https://github.com/sonic-net/SONiC/blob/master/doc/stp/SONiC_PVST_HLD.md) describes a management process and a protocol daemon. On this isolated VS build, `stpmgrd` was on disk, neither process was running, and `orchagent` and `start.sh` had exited. This leaves switch behavior open. Repeat with a build that starts the service and check actual BPDU, port state and forwarding results.

## Replay the checks

```sh
python -m tools.replay_snippets --feature STP --feature 'STP edge protection' --jobs 3
```

With the verified local images configured, the following runs the two independent guests together when resources permit. The next command checks filter changes on a fresh Arista instance. The remaining commands check guard behavior and SONiC storage. Run the service probe on its own disposable guest.

```sh
python -m lab.batch --eos stp-guard --sonic campaign-stp-5.json
python -m lab.batch --eos stp-filter
python -m lab.batch --eos stp-live
python -m lab.batch --eos stp-recovery --sonic campaign-stp-vlan-10.json
python -m lab.batch --eos stp-precedence
python lab/sonic/stp/probe.py
```

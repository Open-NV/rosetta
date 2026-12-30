# BPDU Guard on Catalyst Ethernet ports

An explicit interface override is separate from PortFast. Both the
[classic IOS guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960xr_cg/b_1522e_consolidated_2960xr_cg_chapter_010001.pdf#page=14) and
[IOS XE 17.15 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/lyr2/b_1715_lyr2_9300_cg/configuring_optional_spanning_tree_features.html)
describe guard operating without PortFast. Compare the interface commands
for [Catalyst 2960](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_1_se/command/reference/cr_2960/cli3.html) and [Catalyst 9300](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/command_reference/b_179_9300_cr/layer_2_3_commands.pdf#page=129).

| Native input | `config/ios-bpdu-guard` | Review |
| --- | --- | --- |
| `spanning-tree bpduguard enable` | Source profile and `enabled=true` | Receiving a BPDU can disable the port. Check downstream devices and recovery. |
| `spanning-tree bpduguard disable` | Source profile and `enabled=false` | Check whether this overrides an intended global default. |
| Neither command | Absent | Effective behavior may depend on defaults and PortFast. Rosetta infers neither. |

The [IOS examples](../fixtures/research/ios.json) retain the original
`ios-stp-edge-guard` fragment. The new `*-guard-*-explicit` examples
on IOS and [autonomous XE](../fixtures/research/iosxe.json) pair each
override with an access or trunk port and VLAN 120. The trunk cases are
isolated lab controls. Applying guard to an inter-switch link can cause
an outage.

The [tests](../tests/opennv/test_ios_bpdu_guard.py) require an explicit
access or trunk role on a physical Ethernet port. They reject routed ports,
aggregates and members, duplicate settings, conflicting merges and rendering
under another platform profile. Global defaults, reset commands, BPDU
filtering, errdisable policy and interface recovery are outside this field.
Managed XE and EOS have separate representations.

Use a disposable Layer 2 lab to compare the running configuration and the
operational spanning-tree state before and after a test BPDU. Observe the
affected interface and VLAN, compare with a second port, and restore the
port only after removing the stimulus. Repeat on the target hardware and
release. These source examples have offline checks only.

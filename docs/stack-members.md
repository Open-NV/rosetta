# Catalyst physical stack inventory and election preferences

A provision line reserves a switch number for a hardware model. An election command requests a priority for a future election. An observed member table reports the current state. Keep all three records separate. A provisioned switch can be absent, and an active member can have a lower priority than another member.

| Profile | Supported provisioning family | Priority command mode | Evidence |
| --- | --- | --- | --- |
| `ios` | Catalyst 3750-X, members 1–9 | Global configuration on the stack master. A confirmation can be required. | [IOS 15.2(4)E command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_4_e/command/reference/CR_3750X/cli3.html) and [stack management](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swstack.html) |
| `iosxe` | Catalyst 9300 modular uplink, members 1–8 | Privileged EXEC. Priority is recorded in ROMMON and read during boot. | [IOS XE 17.15 command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/stack_manager_and_high_availability_commands.html) and [Catalyst 9300 architecture](https://www.cisco.com/c/en/us/products/collateral/switches/catalyst-9300-series-switches/white-paper-c11-741468.html) |

The same priority statement can be valid in both families. Its text cannot establish command mode, persistence in a running configuration, a role transition or a successful reload. Priority values run from 1 through 15. Neither the parser nor the audit sends commands, confirms a prompt or schedules a reload.

## Persistent configuration

```text
switch 1 provision c9300-24u
switch 2 provision c9300-48p
vlan 231
!
interface GigabitEthernet2/0/48
 switchport
 switchport mode access
 switchport access vlan 231
!
```

Use `rosetta parse iosxe ring.cfg` to produce the [OpenNV device model](../opennv_rosetta/yang/opennv-rosetta.yang). The `stack-members/stack-member` key is the member number. Rosetta normalizes model names to lowercase and sorts declarations before rendering the ports. A partial merge cannot silently replace a reservation. Virtual switching domains, StackWise Virtual ports and Instant Access use different hardware paths.

| Example source | Exact model tokens |
| --- | --- |
| [Cisco LAN configuration examples](https://www.cisco.com/c/dam/en/us/td/docs/solutions/Enterprise/Borderless_Networks/Smart_Business_Architecture/February2012/SBA_Ent_BN_LANConfigurationGuide-February2012.pdf#page=16) and [fiber switch example](https://www.cisco.com/c/dam/en/us/td/docs/solutions/Enterprise/Borderless_Networks/Smart_Business_Architecture/February2012/SBA_Ent_BN_LANConfigurationGuide-February2012.pdf#page=27) | `ws-c3750x-48p`, `ws-c3750x-12s` |
| [Cisco foundation configuration examples](https://www.cisco.com/c/dam/en/us/td/docs/solutions/Enterprise/Borderless_Networks/Smart_Business_Architecture/February2012/SBA_Mid_BN_FoundationConfigurationFilesGuide-February2012.pdf#page=9) and [24P provisioning](https://www.cisco.com/c/dam/en/us/td/docs/solutions/Enterprise/Borderless_Networks/Smart_Business_Architecture/February2012/SBA_Mid_BN_FoundationConfigurationFilesGuide-February2012.pdf#page=35), with a [posted 24P configuration](https://community.cisco.com/t5/switching/ntp-config-on-ws3750-x/m-p/5356650) | `ws-c3750x-24s`, `ws-c3750x-24p` |
| [Catalyst 9300 IOS XE 17.18 system management example](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/system_management_commands.html) | `c9300-24s`, `c9300-24u`, `c9300-24ux`, `c9300-48p`, `c9300-48s`, `c9300-48un`, `c9300-48uxm` |
| [Cisco smart building deployment](https://www.cisco.com/c/en/us/solutions/collateral/enterprise-networks/molex-smart-building-solution-ig.pdf#page=30) and [posted C9300-48T example](https://community.cisco.com/t5/switching/9300-48t-stack-conversion-questions/m-p/5366694) | `c9300-48h`, `c9300-48t` |

The [IOS](../fixtures/research/ios.json) and [autonomous XE](../fixtures/research/iosxe.json) cases include examples at the member limits, reversed input order, sparse provisioning and downlink references. For a three-part physical port name, the closed-world check looks for the referenced switch. For slot zero it compares the port number with the modeled 12, 24 or 48 front-panel ports. A missing reference can indicate a partial export. Slot and media types, uplink modules, breakout lanes and actual member presence require inventory reconciliation.

## Compare requested priority and readback

Save just the desired actions in `priority.txt`.

```text
switch 2 priority 14
switch 1 priority 15
```

The optional `members.txt` contains the header, separator and Ready rows from `show switch`. The example below uses synthetic identifiers.

```text
Switch# Role Mac Address Priority Version State
---------------------------------------------------------------
*1 Active 0200.0000.0001 15 V01 Ready
2 Standby 0200.0000.0002 14 V01 Ready
```

```sh
rosetta audit-stack-priority iosxe catalyst-9300 priority.txt --readback members.txt
rosetta audit-stack-priority ios catalyst-3750x priority.txt
```

The first check compares requested priorities by member number and lists additional members separately. Addresses are checked for uniqueness and omitted from the result. The second checks the action plan alone and returns `unobserved`. The [election YANG](../opennv_rosetta/yang/opennv-catalyst-election.yang) keeps action order. See the [22 synthetic replays](../fixtures/supplements/stack-elections.json) and [tests](../tests/opennv/test_catalyst_stack.py). The [3750-X role table](https://www.cisco.com/c/en/us/td/docs/solutions/Enterprise/Campus/Borderless_Campus_Network_1-0/Borderless_Campus_1-0_Design_Guide/BN_Campus_Technologies.html) uses Master and Member. The [9300 table](https://www.cisco.com/c/en/us/products/collateral/switches/catalyst-9300-series-switches/white-paper-c11-741468.html) uses Active, Standby and Member.

Exit status 0 means the syntax was accepted and any supplied table matched the requested priorities. Status 1 means a requested member was missing or its priority differed. Status 2 means input was unreadable or outside this subset, including incomplete, duplicate or non-Ready rows. Each file is limited to 4,096 ASCII bytes. A successful result still sets `requires_hardware_review`.

## Physical checks

- Compare exact product IDs, licenses and software with [Catalyst 9300 stacking restrictions](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/release_notes/ol-17-18-9300.html) or the [3750-X stack rules](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swstack.html). The supported set omits fixed uplink, higher-scale and X variants of the 9300. Do not infer compatibility from shared command syntax.
- Inspect member numbers, actual interfaces and the saved configuration before replacing a member. An arriving switch of a different type can receive default configuration. Member deletion and renumbering are outside the renderer.
- Use the [Cisco StackWise troubleshooting procedure](https://www.cisco.com/c/en/us/support/docs/switches/catalyst-9300-series-switches/217684-verify-and-troubleshoot-stackwise-on-cat.html) to verify both stack paths, neighbors and error counters. Compare the requested priority with observed priority and record actual election behavior during an authorized maintenance test. These examples have no physical election, cable failure or power recovery evidence.

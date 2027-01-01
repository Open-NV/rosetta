# Ethernet port-security projection

`opennv_rosetta.port_security` projects a narrow interface-level MAC port
security subset for physical Ethernet interfaces. It preserves interface
enablement, maximum secure addresses, static and sticky addresses on supported
platforms, violation mode and the original order of these commands.
The caller passes the full interface config object, so an explicit routed
interface is rejected.

| Profile | Accepted interface commands | Documentation and scope |
| --- | --- | --- |
| IOS | `switchport port-security`, `maximum N`, `mac-address sticky`, `violation {protect\|restrict\|shutdown}` | [Cisco IOS 15.2(4)E command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_4_e/command/reference/CR_3750X/cli3.html). Numeric maximum is capped conservatively at 64. Exact platform limits vary. |
| IOS XE | Same common Cisco forms | [Catalyst 9500 IOS XE 17.17 port-security guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/port_security.html). Maximum secure-address capacity depends on the hardware and other MAC-table use. |
| Managed IOS XE SD-WAN | `switchport port-security`, `switchport port-security mac-address sticky` | [Cisco SD-WAN qualified command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html), IOS XE Catalyst SD-WAN 17.3.1a and later qualified entries. Cisco limits port-security support to ISR 4000/C8300 with listed switching modules. Maximum and violation commands are intentionally excluded because they are not in the qualified subset reviewed here. |
| EOS | Enable, maximum, and `violation {protect [log]\|shutdown}` | [EOS 4.37 Data Transfer](https://www.arista.com/en/um-eos/eos-data-transfer). The current `mac-address maximum` form and older documented plain `maximum` form are both preserved. The latter appears in [EOS 4.17](https://www.arista.com/assets/data/docs/Manuals/EOS-4.17.2F-Manual.pdf#page=780). EOS does not use the Cisco `restrict` form. |
| NX-OS | Interface enable, maximum, `mac sticky`, and `violation {protect\|restrict\|shutdown}` | [Nexus 9000 NX-OS 10.7 Security Guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-port-security.html). Rosetta checks the global `feature port-security` prerequisite separately. Port security applies to Layer 2 interfaces. |

Rosetta keeps the commands in their original order. Normally the first line
enables port security. EOS can start with `switchport port-security violation protect`
or `switchport port-security violation protect log`. Rosetta can read that shorter
form and write it back without inserting a separate enable line. A limit alone
still fails the check. When comparing an EOS readback with `protect log` and a
`mac-address maximum` limit, Rosetta recognizes the saved order and omitted
enable line. A changed limit, missing logging or missing access VLAN still
produces a difference. See the [cEOS traffic trials](../lab/eos/ethernet_security/README.md).

Cisco platforms use
`mac-address sticky`. NX-OS uses `mac sticky`. The projection does not translate
or equate the different violation semantics across vendors.

## Keep saved MAC addresses when reading a switch configuration

A switch can add addresses to its running configuration as it learns them.
Dropping those lines would change which devices can use a port after a restart.

```text
interface GigabitEthernet1/0/18
 switchport mode access
 switchport access vlan 125
 switchport port-security
 switchport port-security maximum 2
 switchport port-security mac-address 0200.0000.00a1
 switchport port-security violation restrict
 switchport port-security mac-address sticky
 switchport port-security mac-address sticky 0200.0000.00b2
```

The `secure-address` list records both bindings. The position counts only
`switchport port-security` commands, starting with the enable line as 1.
This keeps each address in sequence with the limit and the learning command.

```json
[
  {"position": 3, "mac-address": "0200.0000.00a1", "sticky": false},
  {"position": 6, "mac-address": "0200.0000.00b2", "sticky": true}
]
```

| Profile | Address forms |
| --- | --- |
| [Catalyst IOS](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/consolidated_guide/command_reference/b_consolidated_2960x_1522e_cr/b_consolidated_152ex_2960-X_cr_chapter_01011.pdf#page=89) and [autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/security_commands.html) | Static and sticky dotted addresses. Keep `vlan access` as an access role and `vlan N` as a numeric trunk VLAN. Enable sticky learning before a sticky binding. |
| [Nexus NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-port-security.html) | Static addresses with an optional VLAN number. Short words such as `0.0.1` expand to `0000.0000.0001`. Sticky learning remains a separate setting. |

Rosetta rejects multicast, all-zero and duplicate addresses in the same VLAN.
It assumes one secure address per port until a higher maximum is configured.
An omitted trunk VLAN uses the native VLAN for duplicate checks, defaulting to
VLAN 1. An explicit allowed list must include the binding's VLAN. Confirm
these defaults on the target. Review [protected ports](port-isolation.md)
separately. Managed IOS XE and EOS address bindings remain outside this subset.

The [IOS XE 17.13 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-13/configuration_guide/sec/b_1713_sec_9300_cg/port_security.html) shows a voice VLAN example while the
[17.15 command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/security_commands.html) restricts voice VLAN bindings. Rosetta
rejects that selector pending a release-specific check. For every binding,
compare the running and startup configurations, verify the secure MAC table
and test an unexpected source in a disposable lab. The [stored examples](../fixtures/research/iosxe.json)
use synthetic addresses. Replace production MAC addresses before contributing.

## API and limits

`consume(profile, name, command, config)` consumes one interface child command
and updates `config["port-security"]`. It returns `False` for unrelated
interface commands and rejects malformed or profile-incompatible port-security
forms. `validate(name, config)` validates the subtree within the complete
interface config, and `lines(profile, name, config)` returns unindented
interface child lines while rejecting profile changes.

Aging, VLAN-specific maximums, errdisable recovery, operational learned-address
state and actual traffic behavior are outside this interface model. A configured `shutdown` action can
err-disable a port after a violation. `restrict` and `protect` also have
vendor-specific behavior. Review the target's current platform/release guide
and endpoint MAC count before applying a candidate.

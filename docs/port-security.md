# Ethernet port-security projection

`opennv_rosetta.port_security` projects a narrow interface-level MAC port
security subset for physical Ethernet interfaces. It preserves interface
enablement, maximum secure addresses, sticky learning where documented,
violation mode, and the original order of these port-security statements.
The caller passes the full interface config object, so an explicit routed
interface is rejected.

| Profile | Accepted interface commands | Documentation and scope |
| --- | --- | --- |
| IOS | `switchport port-security`, `maximum N`, `mac-address sticky`, `violation {protect\|restrict\|shutdown}` | [Cisco IOS 15.2(4)E command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_4_e/command/reference/CR_3750X/cli3.html). Numeric maximum is capped conservatively at 64. Exact platform limits vary. |
| IOS XE | Same common Cisco forms | [Catalyst 9500 IOS XE 17.17 port-security guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/port_security.html). Maximum secure-address capacity depends on the hardware and other MAC-table use. |
| Managed IOS XE SD-WAN | `switchport port-security`, `switchport port-security mac-address sticky` | [Cisco SD-WAN qualified command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html), IOS XE Catalyst SD-WAN 17.3.1a and later qualified entries. Cisco limits port-security support to ISR 4000/C8300 with listed switching modules. Maximum and violation commands are intentionally excluded because they are not in the qualified subset reviewed here. |
| EOS | Enable, maximum, and `violation {protect [log]\|shutdown}` | [EOS 4.37 Data Transfer](https://www.arista.com/en/um-eos/eos-data-transfer). The current `mac-address maximum` form and older documented plain `maximum` form are both preserved. The latter appears in [EOS 4.17](https://www.arista.com/assets/data/docs/Manuals/EOS-4.17.2F-Manual.pdf#page=780). EOS does not use the Cisco `restrict` form. |
| NX-OS | Interface enable, maximum, `mac sticky`, and `violation {protect\|restrict\|shutdown}` | [Nexus 9000 NX-OS 10.7 Security Guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-port-security.html). The global `feature port-security` prerequisite is outside this interface projection and must be modeled separately. Port security applies to Layer 2 interfaces. |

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

## API and limits

`consume(profile, name, command, config)` consumes one interface child command
and updates `config["port-security"]`. It returns `False` for unrelated
interface commands and rejects malformed or profile-incompatible port-security
forms. `validate(name, config)` validates the subtree within the complete
interface config, and `lines(profile, name, config)` returns unindented
interface child lines while rejecting profile changes.

Only learned-address limits and the documented basic violation controls are
represented. Static secure MAC entries, aging, VLAN-specific maximums, global
NX-OS enablement, errdisable recovery, learned-address state, and actual
traffic behavior are outside the model. A configured `shutdown` action can
err-disable a port after a violation. `restrict` and `protect` also have
vendor-specific behavior. Review the target's current platform/release guide
and endpoint MAC count before applying a candidate.

# MAC address learning

A switch learns a device’s location from the source address of an incoming Ethernet frame. Disabling learning can send replies to additional ports. A [virtual Arista switch](../lab/eos/learning/README.md) showed this effect on one port and across a VLAN. A separate [static entry](static-fdb.md) fixes a destination. An aging timer controls how long dynamic entries last.

## What Rosetta can read and write

| System | Example | Evidence |
| --- | --- | --- |
| Cisco IOS | `no mac address-table learning vlan 222-223,225` | [Catalyst 2960-X LAN Base command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_5_e/command_reference/b_1525e_consolidated_2960x_cr/b_1525e_consolidated_2960x_cr_chapter_01011.pdf#page=62) and offline checks |
| Standalone Cisco IOS XE | `mac address-table learning vlan 223` | [Catalyst 9200 IOS XE 17.9 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/17-9/configuration_guide/sys_mgmt/b_179_sys_mgmt_9200_cg.pdf#page=51) and offline checks |
| Arista EOS | `no mac address learning` under a VLAN or `no switchport mac address learning` under an Ethernet or Port-Channel interface | [Arista command reference](https://www.arista.com/en/um-eos/eos-data-transfer) and [eight virtual switch checks](../lab/eos/learning/README.md) |
| SONiC | `{"PORT":{"Ethernet8":{"learn_mode":"disable"}}}` | [Seven database reads](../fixtures/captures/sonic/campaigns/sonic-learning-7/manifest.json) and the [upstream PORT model proposal](https://github.com/sonic-net/sonic-buildimage/pull/28531) |

## Review a change

```text
vlan 314
   no mac address learning
interface Ethernet2
   switchport access vlan 314
   no switchport mac address learning
```

Rosetta keeps both settings in the OpenNV extension below. It also retains the VLAN and interface declarations elsewhere in the device model. Turning learning back on at Ethernet2 alone left the VLAN-wide restriction in effect in our test.

```json
{
  "mac-learning": {
    "profile": "eos",
    "vlan": [{"vlan-id": 314, "enabled": false}],
    "interface": [{"name": "Ethernet2", "enabled": false}]
  }
}
```

Explicit enable, disable and omission are distinct. Devices can omit an enabled default when showing their running configuration. Rosetta rejects conflicting or repeated instructions for the same scope. It expands Catalyst lists and ranges into one command per VLAN. It flags missing VLAN declarations without creating them. These settings require review on their original platform.

- **Catalyst** supports different VLAN ranges by release. Rosetta uses 1–4094 for the cited IOS model and 2–4094 for the 9200 guide. The [9600 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/26-x/configuration_guide/sys_mgmt/b_26x_sys_mgmt_9600_cg/administering_the_device.html) stops at 4093. Check the actual switch, internal VLAN assignments, remote mirroring, port security, VLAN interfaces and flood exposure before use. No Catalyst hardware was tested here.
- **EOS** requires an existing VLAN or Layer 2 port for each override. The saved examples include the running text for an empty port-channel. Check active members on a switch before use.
- **SONiC** stores the physical port field as `sonic-learn-mode` in the interface configuration. The modeled values are `disable`, `hardware`, `drop`, `cpu_trap`, `cpu_log` and `notification`. Confirm that the installed YANG schema and management path support the field. The virtual database returned the submitted values. We did not verify hardware learning or packet handling on SONiC.

Run `python -m tools.replay_snippets --feature mac-learning` in the development checkout to check the saved variations. To contribute, [share a sanitized example](../CONTRIBUTING.md#share-a-production-example) with the switch model, version, intended scope and observed result.

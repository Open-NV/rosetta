# Control which Ethernet neighbors a device can discover

LLDP lets devices announce themselves to the other end of a link. A switch can send announcements, listen for them, do both or do neither. Those choices matter at a customer or partner handoff.

A port can also run other discovery protocols. Review [outgoing CDP fields and VMware discovery](cdp-filters.md) separately.

## Move a silent port from IOS XE to NX-OS

This IOS XE example enables discovery globally every 15 seconds and disables both directions on one Ethernet port.

```text
lldp run
lldp timer 15
interface GigabitEthernet0/0/1
 no lldp transmit
 no lldp receive
!
```

Rosetta produces this OpenConfig JSON. The timer is a string because the model uses a 64-bit unsigned integer. The port has one switch for both directions.

```json
{
  "openconfig-interfaces:interfaces": {
    "interface": [{
      "name": "GigabitEthernet0/0/1",
      "config": {"name": "GigabitEthernet0/0/1", "type": "iana-if-type:ethernetCsmacd"}
    }]
  },
  "openconfig-lldp:lldp": {
    "config": {"enabled": true, "hello-timer": "15"},
    "interfaces": {
      "interface": [{
        "name": "GigabitEthernet0/0/1",
        "config": {"name": "GigabitEthernet0/0/1", "enabled": false}
      }]
    }
  }
}
```

Save the first block as `source.cfg`. Review the port mapping for your destination.

```sh
rosetta parse iosxe source.cfg --openconfig > discovery.json
rosetta translate nxos discovery.json --openconfig --rename-interface GigabitEthernet0/0/1=Ethernet1/1
```

The resulting NX-OS configuration keeps discovery off on Ethernet1/1.

```text
feature lldp
lldp timer 15
interface Ethernet1/1
 no lldp transmit
 no lldp receive
!
```

A single `no lldp transmit` still allows the other direction to be configured independently. Rosetta refuses to replace it with `enabled: false`. Use the native structured format for one-way discovery, hold times, restart delays and other settings without a matching [OpenConfig field](../ntc_rosetta/yang/openconfig/release/models/lldp/openconfig-lldp.yang).

## What each profile preserves

| Profile and reference | Native settings | OpenConfig limits |
|---|---|---|
| [Cisco IOS](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst_digital_building_series_switches/software/15-2_6_e/configuration_guide/b_1526e_consolidated_cdb_cg/m_1525ex_lldp_cg.html) and [standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/application-services/application-services/m_ce-lldp-multivend.html) | Global on or off, separate port directions, timer, hold time and restart delay | Global switch, timer and matching directions on a port |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/config-groups/configuration-group-guide/m-system-profile-config-group.html) | Global enable and candidate port commands | Confirm allowed commands and template ownership on an onboarded edge. No timer or global disable mapping |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/sw/105x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-105x/m-configuring-lldp-10x.html) | Feature on or off, port directions and three timers | Timer from 5 through 254 seconds. Review feature removal for side effects |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/ethernet-interface-commands.html) | Global enable, flat or nested timers and separate disable commands on a physical port | Both port directions can be disabled together. No inferred enable commands |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-link-layer-discovery-protocol) | Global switch, port directions, three timers and six optional advertisement fields | Global switch, timer, matching port directions and suppression of the management address or port description |
| [SONiC](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-lldp.yang) | Global and port settings, mode, timers, system name and description, management address and system capabilities advertisements | Global switch, timer, port switch with a declared base port, and explicit suppression of management address or system capabilities |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/service/lldp.html) | Service, CDP compatibility, interface selection and mode, management addresses, SNMP, coordinates or emergency location number (ELIN) | Global service enable only. Listing interfaces can change which other ports participate |

Rosetta checks accepted timer ranges when parsing and again for the destination. The inventory links to [configuration examples](../inventory/case-review.csv) and their assumptions. A syntax check cannot establish whether a switch actually sends a field.

## Hide the management address on SONiC and EOS

This SONiC CONFIG_DB entry asks LLDP to omit the management address. **On the tested SONiC VS build, the peer still saw the address.** Review the [two Ethernet trials](../lab/discovery/README.md#sonic-kept-advertising-its-management-address) before relying on the setting.

```json
{"LLDP":{"GLOBAL":{"supp_mgmt_address_tlv":"true"}}}
```

Running `rosetta parse sonic sonic.json --openconfig` produces the following JSON.

```json
{
  "openconfig-lldp:lldp": {
    "config": {
      "suppress-tlv-advertisement": [
        "openconfig-lldp-types:MANAGEMENT_ADDRESS"
      ]
    }
  }
}
```

Save that result as `lldp.json`. Running `rosetta translate eos lldp.json --openconfig` produces one command.

```text
no lldp tlv transmit management-address
```

An explicit `false` tells SONiC to allow an advertisement. An omitted OpenConfig entry could also mean the setting was never supplied. Rosetta refuses that conversion to preserve the distinction. System names and descriptions stay in the SONiC model. The EOS profile does not accept suppression of system capabilities.

## What ran in the lab

The [isolated cEOS trial](../lab/eos/lldp/README.md) tested both directions using real discovery frames. [SONiC VS](../fixtures/captures/sonic/campaigns/sonic-lldp-10/manifest.json) stored and returned ten configurations. That test ends at the database. A [previous VyOS trial](../fixtures/captures/vyos/discovery/) checked service settings. The [Ethernet peer tests](../lab/discovery/README.md) show what happened when VyOS enabled and removed CDP. On SONiC VS, all 12 database examples read back correctly. Nine disagreed with the advertisements. The remaining three already matched the original advertisements.

To help test other releases, share a short sanitized configuration, the platform and release, and the discovery behavior observed from both ends. Remove identifying addresses, names, serial numbers and credentials. Avoid attaching complete device configurations or packet captures.

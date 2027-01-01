# Move static MAC entries between switches

Suppose a device must always receive VLAN 100 traffic for `0200.0000.0010` on a specific port. Moving just the MAC command can send traffic to a port in the wrong VLAN. Include the VLAN, port mode and membership with the entry. Rosetta checks them together on IOS, standalone IOS XE, NX-OS and EOS.

## Try it offline

The [IOS XE example](../examples/iosxe-fdb-access.cfg) points the address at an access port. The [NX-OS example](../examples/nxos-fdb-trunk.cfg) sends the same address over a trunk. Both include a sender and a separate VLAN so you can reproduce the traffic checks.

```sh
rosetta parse iosxe examples/iosxe-fdb-access.cfg --openconfig > access.json
rosetta translate eos access.json --openconfig \
  --rename-interface GigabitEthernet1/0/2=Ethernet2 \
  --rename-interface GigabitEthernet1/0/3=Ethernet3 \
  --rename-interface GigabitEthernet1/0/4=Ethernet4 \
  --rename-interface GigabitEthernet1/0/5=Ethernet5
```

In the default network instance, `fdb → mac-table → entries → entry` uses both the MAC address and VLAN as the key. The same address can point to another port on another VLAN. Here is the entry in [the full conversion](../fixtures/captures/eos/fdb/openconfig/observations.json).

```json
{
  "mac-address": "02:00:00:00:00:10",
  "vlan": 100,
  "config": {"mac-address": "02:00:00:00:00:10", "vlan": 100},
  "interface": {"interface-ref": {"config": {"interface": "GigabitEthernet1/0/3"}}}
}
```

The EOS configuration includes the renamed interface and its static destination.

```text
interface Ethernet3
 switchport
 switchport mode access
 switchport access vlan 100
!
mac address-table static 0200.0000.0010 vlan 100 interface Ethernet3
```

Rosetta checks the [bundled Layer 2 model](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance-l2.yang) on import and export. The bundled [network instance model](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance.yang) now follows the [upstream condition](https://github.com/openconfig/public/blob/master/release/models/network-instance/openconfig-network-instance.yang) for Layer 2 instances. Its local prefix matches the module name used in JSON so the validator recognizes the configured instance type.

## What moved on the wire

In the [recorded cEOSarm test](../fixtures/captures/eos/fdb/openconfig/provenance.json), Ethernet2 sent four frames to the test address and four to a different unknown unicast address per sample. Both samples at each stage had these results.

| Configuration | Test frames on Ethernet3, untagged | Test frames on Ethernet4, VLAN 100 | Test frames in VLAN 101 |
|---|---:|---:|---:|
| No entry | 4 | 4 | 0 |
| Translate IOS XE access port | 4 | 0 | 0 |
| Remove access entry | 4 | 4 | 0 |
| Translate NX-OS trunk port | 0 | 4 | 0 |
| Remove trunk entry | 4 | 4 | 0 |

The unknown address reached both VLAN 100 receivers every time. Removing the entry allowed flooding again. Review that exposure before moving a destination in production. The runner checks each switch MAC table, reads the port modes separately when EOS omits defaults, and compares the settings it reads back with the original Cisco configuration.

The Cisco inputs are synthetic. Only EOS ran in this test. Check persistence, hardware limits, port channels in service and peer synchronization on the intended switches. For a physical lab, see the [native syntax references and platform restrictions](static-fdb.md).

With the [authorized local cEOS image](../lab/eos/README.md), run `python -m lab.batch --eos fdb-openconfig`. The [runner](../lab/eos/fdb/context/portable.py) checks both conversions against the fixed private topology before sending any commands. Run `python -m pytest tests/opennv/test_openconfig_fdb*.py` to replay the saved checks without Docker.

## When to keep the native settings

- Only a single unicast destination on a declared access port, trunk or aggregate transfers. Use the aggregate itself for a port channel. Rosetta stops on a drop action, group replication, an unconfirmed switchport, missing membership or an unsupported target.
- A global [dynamic MAC aging timer](mac-aging.md) maps to `fdb/config/mac-aging-time` in seconds. The four profiles share the range 120–65,535. IOS, IOS XE and EOS also accept 10–119. Rosetta checks the target minimum before rendering. The timer applies to learned addresses. Static entries remain separate.
- Keep timer zero, larger values, routed timers and per-VLAN overrides in native format. Zero disables aging on the supported switches. The bundled OpenConfig field describes an inactivity interval and has no explicit disable option. Offline tests replay [four settings returned by cEOS](../fixtures/captures/eos/mac-aging/trial-1.json). The 10 and 120 second timers transferred to IOS XE. The zero and 1,000,000 second timers stayed in native format. The traffic trial did not measure expiry.

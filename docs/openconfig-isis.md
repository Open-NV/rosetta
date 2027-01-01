# Move an IS-IS Ethernet link from IOS XE to Arista EOS

Rosetta can translate a routed Ethernet link between six operating systems while preserving its IS-IS routing settings. The example uses two routers on a dedicated Ethernet segment. Check the equipment at both ends before changing the link type on a shared LAN.

## Try the conversion offline

The [IOS XE input](../examples/isis/iosxe.cfg) puts a cost of 45 on a Level 2 link.

```text
router isis EOS-ISIS-LAB
 net 49.0001.0000.0000.0101.00
 is-type level-2-only
interface GigabitEthernet1
 ip address 192.0.2.101 255.255.255.252
 ip router isis EOS-ISIS-LAB
 isis metric 45
 isis network point-to-point
```

From the checkout with Rosetta installed, convert the IOS XE commands to OpenConfig. Then choose the port on the replacement switch.

```sh
rosetta parse iosxe examples/isis/iosxe.cfg --openconfig > isis.json
rosetta translate eos isis.json --openconfig --rename-interface GigabitEthernet1=Ethernet1
```

The [complete OpenConfig data and both device configurations](../fixtures/captures/eos/isis/portable/translation.json) show how the process refers to the port. The OpenConfig interface settings below identify a point-to-point circuit. The cost is attached to the IPv4 unicast family under Level 2.

```json
{
  "interface-id": "GigabitEthernet1",
  "enabled": true,
  "circuit-type": "POINT_TO_POINT"
}
```

The translated EOS commands follow.

```text
interface Ethernet1
 no switchport
 isis enable EOS-ISIS-LAB
 isis network point-to-point
 isis metric 45
 ip address 192.0.2.101/30
!
router isis EOS-ISIS-LAB
  net 49.0001.0000.0000.0101.00
  is-type level-2
  address-family ipv4 unicast
```

**Review global routing separately.** The isolated switch had `ip routing` enabled as a lab prerequisite. The IOS XE fragment contains no global routing command. Rosetta leaves that decision to the operator. The test applies the process before the interface, then compares the saved values independently of command order.

## What the virtual switch did

The [selected running configuration](../fixtures/captures/eos/isis/portable/config.json) restored the original IOS XE model after reversing the port rename and accounting for the global prerequisite. A synthetic neighbor exchanged IS-IS hello packets with cEOSarm 4.35.8M. The [observed sequence](../fixtures/captures/eos/isis/portable/neighbor.json) was as follows.

| Observation | Neighbor |
| --- | --- |
| Before peer startup | Absent |
| After the three-way handshake | Up at Level 2 |
| Two seconds after the peer went silent | Still up |
| After its nine-second hold time elapsed | Absent, with the virtual Ethernet link still up |

The Cisco input was synthetic. The test established adjacency and expiry on EOS. Route exchange, traffic forwarding, physical equipment and persistence across a reboot remain open. [Run details and file hashes](../fixtures/captures/eos/isis/portable/provenance.json) identify the exact guest and runner.

## Exchange routes between two virtual routers

The [second IOS XE example](../examples/isis/iosxe-loopback.cfg) adds a passive loopback. The router advertises that address to its Ethernet neighbor. It does not look for a neighbor on the loopback.

```sh
rosetta parse iosxe examples/isis/iosxe-loopback.cfg --openconfig > link.json
rosetta translate eos link.json --openconfig --rename-interface GigabitEthernet1=Ethernet1
```

Compare the [input, OpenConfig and EOS commands](../fixtures/captures/extranet/isis/translation.json) with the [configuration EOS returned](../fixtures/captures/extranet/isis/learned.cfg). The [two-router lab](../lab/extranet/isis/) checks the learned route in both directions, changes the path cost, withdraws one host address and restores the original settings. The second router uses the FRR software in SONiC VS.

For IOS, standalone IOS XE and EOS, use a numbered loopback with one IPv4 /32, explicit IS-IS activation and an explicit passive setting. If you remove activation on EOS, the interface can keep `isis passive`. Rosetta preserves this standalone setting in native EOS output. It rejects an OpenConfig conversion that would lose it or attach the loopback to a process.

## Other platforms and limitations

The [automated tests](../tests/opennv/test_openconfig_isis.py) exercise all 36 source and target pairs, including same-platform conversions, for the one-link example.

| Profile | Example | Platform-specific behavior |
| --- | --- | --- |
| Cisco IOS | [GigabitEthernet0/1](../examples/isis/ios.cfg) | Explicit activation, dotted IPv4 mask and point-to-point command |
| Cisco IOS XE, standalone | [GigabitEthernet1](../examples/isis/iosxe.cfg) | Supports process-level passive ports and separate costs for each level |
| Cisco NX-OS | [Ethernet1/1](../examples/isis/nxos.cfg) | Requires `feature isis` and routed mode. A routed LACP bundle also needs `feature lacp` |
| Cisco IOS XR | [GigabitEthernet0/0/0/0](../examples/isis/iosxr.cfg) | The process owns each interface and its address families |
| Arista EOS | [Ethernet1](../examples/isis/eos.cfg) | Routed mode and interface activation. A passive link cannot form a neighbor relationship |
| VyOS | [eth0](../examples/isis/vyos.cfg) | Requires the local process name `default` |

To rename the process explicitly for VyOS, run the following command.

```sh
rosetta translate vyos isis.json --openconfig --rename-interface GigabitEthernet1=eth0 --isis-instance default
```

Use `--isis-instance` only when the target needs a different local process name. Rosetta retains the network entity title (NET), including the system ID. Avoid running the original and replacement router simultaneously with the same system ID.

- The portable model covers one process in the default routing table. Include the addresses, interface activation and any required LACP members. A metric on its own cannot establish which process owns a port.
- For IOS XR and NX-OS, four additional [XR examples](../fixtures/research/iosxr.json) cover a Level 2 port, a dual-stack aggregate, a port running only IPv6 IS-IS, and two Ethernet links. All four converted to NX-OS and back offline. An interface metric needs a single active address family in this mapping.
- The model preserves costs on the active levels. Equal costs on every active level may become one common metric. Review levels again if changing the circuit or process later. Explicit wide metrics require a target that can represent the style.
- Unsupported authentication, redistribution, extra timers, overload controls and unrepresented global settings stop the conversion. Use the [native model](isis.md) when those settings matter. Controller-managed IOS XE and SONiC have no portable IS-IS target here.

## Repeat the checks

```sh
python -m tools.replay_snippets --feature IS-IS --jobs 4
python -m pytest -q tests/opennv/test_openconfig_isis.py
```

For a fresh live test, first prepare the [cEOS lab](../lab/eos/README.md). The following commands check the fixed plan against the translation before starting an isolated switch. Use a new private output directory for each run.

```sh
python -m lab.eos.isis.portable && ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh isis-peer
```

The [Cisco IOS command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_isis/command/irs-cr-book.pdf#page=73) and [IOS XE guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=1253) document point-to-point operation on Ethernet. The [native profiles](isis.md#documentation) link to the other vendors. The bundled [network instance model](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance.yang) now checks the fully qualified IS-IS identity in configuration JSON, following the existing BGP and static route checks.

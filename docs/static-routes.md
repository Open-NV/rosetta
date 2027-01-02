# Move static routes without mixing routing tables

Two companies can use the same address space. The [SONiC example](../examples/sonic-static.json) sends traffic for `203.0.113.0/24` and `2001:db8:99::/64` through two gateways each in the default table. Each destination has a different gateway in `VrfRED`. A lookup by prefix alone would combine the two companies’ routes.

## Try the conversion offline

Run from the repository root after [installing Rosetta](../README.md#try-it-with-python-311-or-newer).

```sh
.venv/bin/rosetta parse sonic examples/sonic-static.json --openconfig > routes.json
.venv/bin/rosetta translate eos routes.json --openconfig > routes.cfg
diff -u examples/eos-static.cfg routes.cfg
```

The [expected output](../examples/eos-static.cfg) includes three commands for the same IPv4 prefix. The first one belongs to the named table.

```text
ip route vrf VrfRED 203.0.113.0/24 198.51.100.10
ip route 203.0.113.0/24 192.0.2.102
ip route 203.0.113.0/24 198.51.100.2
```

The example covers routes and the VRF declaration. Check that the destination supports the address families, routing is enabled, each port belongs to the correct table and every gateway is reachable. **The virtual EOS switch installed all six paths after we corrected the lab setup.** See the [lab results](#what-the-switch-installed).

## Keep a gateway on the right Ethernet port

The [IOS XE example](../examples/iosxe-static-port.cfg) sends `198.51.100.128/25` to `203.0.113.2` through `GigabitEthernet0/1`. The [Cisco command](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html) specifies both the interface and the next hop. Map the ports to their SONiC names when translating.

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-static-port.cfg --openconfig > port.json
.venv/bin/rosetta translate sonic port.json --openconfig \
  --rename-interface GigabitEthernet0/0=Ethernet0 \
  --rename-interface GigabitEthernet0/1=Ethernet4 > switch.json
diff -u examples/sonic-static-port.json switch.json
```

The route in [switch.json](../examples/sonic-static-port.json) now uses `Ethernet4`. Its gateway is unchanged. Here is the complete OpenConfig next hop from `port.json`.

```json
{
  "index": "203.0.113.2",
  "config": {
    "index": "203.0.113.2",
    "next-hop": "203.0.113.2",
    "recurse": false
  },
  "interface-ref": {
    "config": {
      "interface": "GigabitEthernet0/1",
      "subinterface": 0
    }
  }
}
```

The [OpenConfig interface reference](../ntc_rosetta/yang/openconfig/release/models/local-routing/openconfig-local-routing.yang) limits this path to one port. Include the routed interface and its address in the input. Rosetta checks that the gateway is on that link and in the same routing table. For multiple paths, each gateway keeps its own port.

- IOS and standalone IOS XE support this conversion for IPv4 routes in the default table and named VRFs on physical Ethernet ports and single-tagged subinterfaces. For `GigabitEthernet0/1.17` with `encapsulation dot1q 217`, the reference uses unit `17`. VLAN `217` stays on the interface. [Port rename tests](../tests/opennv/test_ios_wan_paths.py) check both directions.
- SONiC supports IPv4 and IPv6, named VRFs and single-tagged Ethernet subinterfaces. The [virtual restart test](../lab/sonic/rip/startup/README.md#static-route-control) used the same two port definitions, IPv4 addresses and static route as this conversion. It also supplied SONiC routing metadata and a separate FRR file. [Follow-up traffic tests](sonic-routes.md#static-routes-after-restart) show why the switch tables need a separate check even when packets reach the expected gateway.
- Other targets reject this conversion. A missing interface, unnumbered port, off-link gateway or unsupported route option also stops the conversion.

## How Rosetta keeps the paths separate

Rosetta groups routes by network instance, prefix and next hop. Each table has a single protocol named `STATIC` with identifier `openconfig-policy-types:STATIC`. Each prefix has one or more paths. The next-hop address doubles as the exported index. When importing another index, Rosetta checks it against its configuration and uses the address to identify the path. List order and arbitrary index labels may change. A duplicate gateway within one prefix and table is rejected.

The [bundled local routing model](../ntc_rosetta/yang/openconfig/release/models/local-routing/openconfig-local-routing.yang) defaults `recurse` to false. Rosetta represents a plain gateway address without a fixed exit port as `recurse: true`. This assumes the device may look up the next hop in the same table. Verify indirect next-hop resolution on the specific release. The lab used directly connected gateways. Without an interface reference the importer requires explicit `recurse: true`. With a reference it requires explicit `recurse: false`. The [network instance model](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance.yang) now checks the qualified static protocol identity during validation.

| OS | Named routes and limits |
|---|---|
| Cisco IOS and standalone IOS XE | Declare the VRF. IPv4 routes use a dotted mask and IPv6 routes use prefix length. Check the address families enabled on the target. |
| Managed IOS XE | Use an existing numeric service VPN ID. Check the resulting CLI in Manager before deployment. |
| [NX-OS](nxos-vrf-routes.md) | Named routes appear under the matching `vrf context`. The built-in management context has separate native rules. |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/implementing-static-routes-wrapper/configuration_examples.html) | The global families and each named VRF stay in separate sections of `router static`. |
| [EOS](https://www.arista.com/en/um-eos/eos-static-inter-vrf-route) | The VRF after `route` selects the destination table. These examples keep the gateway lookup in that same table. |
| SONiC | The default table uses a bare prefix key. A named key includes the VRF name before the prefix. Multiple gateways share one `nexthop` field. |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/vrf/) | Supply the local table number for each VRF. Check the table assignment on the target first. |

Use Rosetta’s native model to keep attributes outside this conversion. These include administrative distance, [route names and tags](tracked-static-routes.md#keep-the-ethernet-handoff-with-the-gateway), tracking and BFD, discard and reject actions, and next hops resolved in another VRF. The conversion also stops at extra VRF attributes such as route distinguishers and route targets. A metric in the bundled model cannot safely stand in for all vendor-specific preferences.

### VyOS table numbers

VyOS needs a local number for each named table. The OpenConfig document carries the VRF name. Keep the name-to-number mapping with your deployment inputs. This example uses table 101 for `VrfRED`.

```sh
.venv/bin/rosetta translate vyos routes.json --openconfig --vrf-table VrfRED=101 > routes.set
.venv/bin/rosetta parse vyos routes.set --openconfig --vrf-table VrfRED=101 > checked.json
```

Repeat `--vrf-table NAME=ID` for each VRF. Python callers can pass `vrf_tables={"VrfRED": 101}` to both conversion functions with `platform="vyos"`. Rosetta checks the supplied table against the source file on export and rejects missing, extra, repeated or inconsistent assignments.

## What the switch installed

In [trial 6](../fixtures/captures/eos/static-paths/trial-6/observations.json), cEOSarm-lab 4.35.8M installed both default paths and one `VrfRED` path for each destination. We added, removed and restored routes independently. At every step two readings of the configuration and routing tables agreed. IPv4 and IPv6 had the same path counts.

| Change | Default paths per family | VrfRED paths per family |
|---|---:|---:|
| Start empty | 0 | 0 |
| Add all six paths | 2 | 1 |
| Remove one default path per family | 1 | 1 |
| Leave only the named routes | 0 | 1 |
| Restore the default paths | 2 | 1 |
| Remove the named routes | 2 | 0 |
| Remove the remaining paths | 0 | 0 |

During three port checks, Ethernet1 and Ethernet2 belonged to the default table and Ethernet3 belonged to `VrfRED` for both address families. Both gateways in `VrfRED` answered two probes each. We tested traffic to the overlapping destinations in [a separate experiment](#which-network-received-the-packets). Restart behavior remains open.

### Why the earlier trials failed

- [Trial 1](../fixtures/captures/eos/static-paths/trial-1/observations.json) had one configured next hop. [Trial 2](../fixtures/captures/eos/static-paths/trial-2/observations.json) supplied all six addresses. The default paths appeared, while the named paths stayed absent.
- [Trial 3](../fixtures/captures/eos/static-paths/trial-3/observations.json) followed all seven changes. [Ethernet3 was configured in VrfRED](../fixtures/captures/eos/static-paths/trial-3/membership.json), yet the switch listed no active members there.
- [Trial 4](../fixtures/captures/eos/static-paths/trial-4/health.json) found read-only IPv4 and IPv6 settings inside `VrfRED`. The routing agent stopped four times. [Trial 5](../fixtures/captures/eos/static-paths/trial-5/provenance.json) stopped before configuration because a test peer lacked a required address.
- [Trial 6](../fixtures/captures/eos/static-paths/trial-6/provenance.json) used the [corrected guest permissions](../lab/eos/README.md#named-routing-tables) and set up the test peers’ IPv6 addresses after startup. The switch commands were identical to trial 4. The named routes appeared and we saw no routing agent restarts.

To repeat on an isolated guest, follow the [cEOS setup](../lab/eos/README.md), stop other guests and run `bash lab/eos/run.sh static-paths`. The runner exits unsuccessfully if any path disagrees. A passing [offline replay](../tests/opennv/test_eos_static_paths.py) checks both the original failure and the successful run. The [translation tests](../tests/opennv/test_openconfig_static_matrix.py) check the expected commands across the eight profiles. [Additional tests](../tests/opennv/test_openconfig_static.py) replay selected VyOS and EOS readbacks and check that unsupported settings stop conversion.

## Which network received the packets?

**All 256 probes with a route reached a gateway in the intended network. None of the 192 probes without a route reached a gateway in either network.** [The fourth run](../fixtures/captures/eos/static-traffic/trial-4/observations.json) also delivered all 84 direct checks to the three gateway links. The [run record](../fixtures/captures/eos/static-traffic/trial-4/provenance.json) identifies the virtual switch and test scripts.

We added two incoming Ethernet links to the [full lab configuration](../examples/eos-static-lab.cfg). Both sources use `192.0.2.106` and `2001:db8:4::2`. The switch uses the same gateway addresses on both links. The incoming port determines which routing table to use.

| Incoming port | Table | Allowed next-hop ports when all paths are present |
|---|---|---|
| Ethernet4 | default | Ethernet1 and Ethernet2 |
| Ethernet5 | VrfRED | Ethernet3 |

Each pair of UDP packets has the same source and destination addresses and ports. A label inside each packet identifies the stage, incoming port, address family and probe. We watched all five links. A delivery counts only if the full packet matches after a single routing hop. Both copies must reach their own gateways when both tables have a route. If we remove a route from one table, its packets must never use the other table’s route.

Each incoming port sent 16 IPv4 and 16 IPv6 probes per stage. The counts below combine both address families.

| Change | Default probes delivered | VrfRED probes delivered |
|---|---:|---:|
| Start empty | 0/32 | 0/32 |
| Add all six paths | 32/32 | 32/32 |
| Remove the first default path per family | 32/32 | 32/32 |
| Leave only the named routes | 0/32 | 32/32 |
| Restore both default paths per family | 32/32 | 32/32 |
| Remove the named routes | 32/32 | 0/32 |
| Remove the remaining paths | 0/32 | 0/32 |

With both default paths available, each family sent nine packets through Ethernet1 and seven through Ethernet2 in this run. The split can vary. With Ethernet1’s paths removed, all 16 per family went through Ethernet2.

### Why the test checks every link

[The first run](../fixtures/captures/eos/static-traffic/trial-1/observations.json) failed the opening check. All eight direct probes to the two default gateways went unanswered. Seeing no destination traffic at that point could have meant the test links were down. We kept that failure and added a check for each gateway in both address families before measuring traffic. In [the second run](../fixtures/captures/eos/static-traffic/trial-2/observations.json) all six gateway addresses answered pings from EOS. The same eight incoming probes still failed.

The synthetic endpoints were sharing the default network with EOS. For [the third run](../fixtures/captures/eos/static-traffic/trial-3/provenance.json) we moved the five peer ends into a separate network namespace inside the same guest. Each endpoint kept its own Ethernet link. EOS retained the same configuration and we kept the same packet checks. The traffic worker stopped before counting packets. Reproducing the startup check exposed extra inactive tunnel devices supplied by Linux. The worker now requires exactly the five test links and loopback to be active and allows only known inactive kernel devices alongside them.

To replay these checks offline, run `python -m pytest -q tests/opennv/test_eos_static_traffic.py`. The [tests](../tests/opennv/test_eos_static_traffic.py) also parse the full EOS example and recreate the routes at each stage. The [SONiC conversion above](#try-the-conversion-offline) supplies the route commands. Keep the device-specific routing switches and test interfaces in Rosetta’s native model.

For a live repeat, use the [isolated lab setup](../lab/eos/README.md#named-routing-tables) and run `bash lab/eos/run.sh static-traffic` with other network guests stopped. These are short, one-way tests to the first hop. Check downstream delivery, return paths, restart behavior and physical hardware before relying on this in production.

If you can test this on an Arista switch, compare the configured port, `show vrf`, and each address family’s routing table from the same point in time. Include the release and model when you [share a sanitized result](../CONTRIBUTING.md#share-a-production-example).

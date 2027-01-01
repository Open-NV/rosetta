# Move OSPFv3 settings between Dell Enterprise SONiC and FRR

OSPFv3 lets routers exchange IPv6 routes. Start with a saved Dell Enterprise SONiC configuration. The commands below work on files and never log in to a switch.

## Read and write Dell settings

Save this example as `switch.cfg`. It places a point-to-point Ethernet link in the backbone area.

```text
router ospfv3
 ospfv3 router-id 192.0.2.1
!
interface Eth1/1
 ipv6 ospfv3 area 0.0.0.0
 ipv6 ospfv3 network point-to-point
 ipv6 ospfv3 cost 30
 ipv6 ospfv3 hello-interval 2
 ipv6 ospfv3 dead-interval 8
!
```

```sh
rosetta parse-dell-ospfv3 switch.cfg > switch.json
rosetta translate-dell-ospfv3 switch.json > rendered.cfg
```

The [OpenNV YANG model](../opennv_rosetta/yang/opennv-sonic-dell-ospfv3.yang) keeps the router and interface settings separate.

```json
{
  "opennv-sonic-dell-ospfv3:ospfv3": {
    "profile": "dell-enterprise",
    "router": [{"vrf": "default", "router-id": "192.0.2.1"}],
    "interface": [{
      "name": "Eth1/1",
      "area": "0.0.0.0",
      "network": "point-to-point",
      "cost": 30,
      "hello-interval": 2,
      "dead-interval": 8
    }]
  }
}
```

## Convert the file

Map every interface, including any loopbacks. A port name can identify different physical connectors on different switches.

```sh
rosetta dell-ospfv3-to-frr switch.cfg --rename-interface Eth1/1=Ethernet0 > current.cfg
rosetta frr-to-dell-ospfv3 current.cfg --rename-interface Ethernet0=Eth1/1 > restored.cfg
```

The [FRR file](frr-split.md) uses its own command names.

```text
interface Ethernet0
 ipv6 ospf6 area 0.0.0.0
 ipv6 ospf6 cost 30
 ipv6 ospf6 network point-to-point
 ipv6 ospf6 hello-interval 2
 ipv6 ospf6 dead-interval 8
!
router ospf6
 ospf6 router-id 192.0.2.1
!
```

The conversion supports a single default instance with a router ID, interface area, network type, passive mode, cost and hello and dead intervals. It stops if it would lose a setting. Keep the native model for other controls. Never paste the routing file into CONFIG_DB. Verify which service loads it at startup and whether another service can replace it.

## Preview a change and its rollback

A router can lose all routes learned from its neighbor while the Ethernet link stays up. In the [first trial](../fixtures/captures/sonic/split/dell-ospfv3/trial-1.json), applying a new area over the old one stopped the test during configuration. In the [second trial](../fixtures/captures/sonic/split/dell-ospfv3/trial-2.json), removing the old assignment before adding the new one worked in both directions.

Use complete current and desired FRR OSPFv3 sections. An omitted passive command means the link is active in these snapshots. Do not use partial or filtered output. To reproduce the lab example, copy `current.cfg` to `desired.cfg` and change only the Ethernet area from `0.0.0.0` to `0.0.0.1`.

```sh
rosetta plan-sonic-ospf6-link current.cfg desired.cfg --interface Ethernet0
```

```json
{
  "interface": "Ethernet0",
  "change": "area",
  "forward": ["interface Ethernet0", " no ipv6 ospf6 area 0.0.0.0", " ipv6 ospf6 area 0.0.0.1", "!"],
  "rollback": ["interface Ethernet0", " no ipv6 ospf6 area 0.0.0.1", " ipv6 ospf6 area 0.0.0.0", "!"]
}
```

The preview handles one change on one point-to-point Ethernet port. It accepts an area change, a passive mode change, or one explicit hello or dead interval change. Compare the [other endpoint](frr-split.md#check-both-ends-of-a-link) before scheduling any change. Moving just one endpoint to another area breaks the adjacency.

## What was checked

| Check | Evidence |
|---|---|
| Dell router commands | [Dell’s router module](https://docs.ansible.com/projects/ansible/15/collections/dellemc/enterprise_sonic/sonic_ospfv3_module.html) shows the default router, named VRF, administrative distances, SPF timers, write multiplier and redistribution. Create the referenced VRF and policies separately. |
| Dell interface commands | [Dell’s interface module](https://docs.ansible.com/projects/ansible/15/collections/dellemc/enterprise_sonic/sonic_ospfv3_interfaces_module.html) shows the area, network, prefix advertisement, BFD, MTU handling, priority, passive mode, cost and timers. Check interface naming, BFD profiles and prefix lists on the target. |
| Offline translation | [21 cases](../fixtures/distribution/sonic-dell-ospfv3.json) include expected structured data, sources and assumptions. The two lab examples assume the loopback accepts the same area and passive commands. |
| Live virtual routing | [Two FRR processes](../lab/sonic/split/dell_ospfv3/README.md) on one SONiC VS image exchanged routes over a private Ethernet link. Passive mode and mismatched areas each removed both remote routes. Matching the settings restored connectivity. |
| Remaining checks | Confirm the exact CLI and release, save and restart on Dell Enterprise SONiC, then verify route selection and transit traffic. The community image cannot establish Dell behavior. |

To contribute, share only the relevant sanitized sections, distribution and release, expected peer behavior and observed result. Remove credentials, customer identifiers, addresses and device names or replace them with synthetic values.

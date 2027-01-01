# Move an OSPFv2 link between routers

Rosetta can move an IPv4 Ethernet link and its OSPF area, cost and point-to-point setting between all eight OS profiles. It keeps the router ID. **Use a distinct router ID if the original router will stay online.** These are configuration fragments. Check routing, interface state and the other end of the link before deployment.

## Try IOS XE to Arista EOS

The [IOS XE input](../examples/ospf/iosxe.cfg) assigns the port to the backbone of process 42.

```text
router ospf 42
 router-id 192.0.2.1
!
interface GigabitEthernet1
 ip address 203.0.113.1 255.255.255.252
 ip ospf 42 area 0
 ip ospf cost 45
 ip ospf network point-to-point
!
```

Run these commands from the checkout with Rosetta installed. They work offline.

```sh
rosetta parse iosxe examples/ospf/iosxe.cfg --openconfig > ospf.json
rosetta translate eos ospf.json --openconfig --rename-interface GigabitEthernet1=Ethernet1
```

The [complete OpenConfig JSON](../examples/ospf/openconfig.json) links the process to the port under area `0.0.0.0`. The interface entry contains the following fields.

```json
{
  "id": "GigabitEthernet1",
  "config": {
    "id": "GigabitEthernet1",
    "metric": 45,
    "network-type": "openconfig-ospf-types:POINT_TO_POINT_NETWORK"
  },
  "interface-ref": {
    "config": {"interface": "GigabitEthernet1", "subinterface": 0}
  }
}
```

Rosetta puts the EOS port into routed mode before applying the IP address and OSPF settings. The area command refers to the switch’s single process.

```text
interface Ethernet1
 no switchport
 ip address 203.0.113.1/30
 ip ospf area 0.0.0.0
 ip ospf cost 45
 ip ospf network point-to-point
!
router ospf 42
 router-id 192.0.2.1
!
```

## Choose the local process and port

A process name belongs to the device. Rosetta keeps it unless you choose a different one. When moving process 42 to VyOS or SONiC, select `default` explicitly. For the reverse move, choose a numeric ID on IOS, IOS XE or EOS.

```sh
rosetta translate vyos ospf.json --openconfig --rename-interface GigabitEthernet1=eth1 --ospf-instance default
rosetta parse sonic examples/ospf/sonic.json --openconfig > sonic-ospf.json
rosetta translate iosxe sonic-ospf.json --openconfig --rename-interface Ethernet0=GigabitEthernet1 --ospf-instance 42
```

| Input example | What to check |
|---|---|
| [Cisco IOS](../examples/ospf/ios.cfg) and [standalone IOS XE](../examples/ospf/iosxe.cfg) | The interface command names the same process as the router block. |
| [Managed IOS XE](../examples/ospf/iosxe_sdwan.cfg) | This example covers the device commands. Check approved commands, template ownership and policy in the Manager before use. |
| [Cisco NX-OS](../examples/ospf/nxos.cfg) | Include `feature ospf` and use a routed port. |
| [Cisco IOS XR](../examples/ospf/iosxr.cfg) | The area contains the interface, cost and network type. |
| [Arista EOS](../examples/ospf/eos.cfg) | Include `no switchport` on the physical port. Confirm that global IPv4 routing is enabled separately. |
| [SONiC](../examples/ospf/sonic.json) | The address key `0.0.0.0` selects the entire interface. The database stores the cost as a string. |
| [VyOS](../examples/ospf/vyos.set) | Use a release with interface-level area selection. |

One process in the default routing table can have multiple areas and links. Each attached Ethernet port or tagged subinterface needs an explicit IPv4 address. A port rename applies to the parent and keeps the subinterface number. Unspecified costs and network types stay unspecified. Default behavior can vary by OS.

Rosetta stops if exporting would drop information. Examples include a network wildcard, a second process, an address-specific SONiC key, passive settings, timer overrides and EOS overload limits. Use the native model without `--openconfig` to preserve supported vendor-specific settings. Review the [source assumptions](../fixtures/research/) for each release.

## What we checked

* The [automated conversions](../tests/opennv/test_openconfig_ospf_matrix.py) compare the translated configuration to a separate expected example for each destination. They check all 64 source and destination combinations twice. One link uses the backbone, cost 45 and point-to-point mode. The second uses area 7 and cost 90 with the network type omitted.
* On [cEOS 4.35.8M](../fixtures/captures/eos/ospf/portable.json), the lab enabled `ip routing` separately and applied the translated commands. A private Ethernet peer received a Hello from `203.0.113.1` with router ID `192.0.2.1`. Increasing the cost to 90 changed the saved port settings. The switch rejected `no ip ospf area` as incomplete. Adding `0.0.0.0` removed area membership while retaining the cost and network type. The peer saw no matching multicast packets for 22 seconds. Restoring the area and cost brought the Hello back. This test stops before forming a neighbor relationship or learning routes.
* The same switch supplied `max-lsa 12000`. We changed the limit, warning threshold and overload timers and restored the default. The native EOS model preserves these settings. The lab did not trigger overload. See [Arista’s OSPFv2 reference](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-2).
* SONiC VS [stored both configurations](../fixtures/captures/sonic/campaigns/sonic-ospf-portable-2/manifest.json) and the [matching build’s templates](../fixtures/captures/sonic/templates/ospf-portable-render.json) generated the expected commands. These two checks leave service startup and route exchange unverified.

The other six profiles have offline checks for these examples. Please contribute sanitized running configurations and results from additional releases through the [contribution guide](../CONTRIBUTING.md).

## Reproduce the checks

```sh
python -m pytest -q tests/opennv/test_openconfig_ospf_matrix.py tests/opennv/test_eos_ospf_portable.py
```

With the local images prepared as described in the [EOS lab](../lab/eos/README.md) and [SONiC lab](../lab/sonic/README.md), the isolated runs use the commands below. The SONiC campaign needs a fresh campaign directory in the verified image cache.

```sh
bash lab/eos/run.sh ospf-portable
bash lab/sonic/run.sh campaign lab/sonic/campaign-ospf-portable-2.json
```

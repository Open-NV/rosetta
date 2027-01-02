# EOS VXLAN and EVPN fabric subset

This subset models EOS VXLAN interfaces with a loopback source, optional UDP port, one-to-one VLAN/VNI mappings, and static head-end-replication flood lists. A global virtual-router MAC can be paired with IPv4 virtual gateway addresses on VLAN interfaces. Ethernet segments support an explicit identifier or `identifier auto lacp`, an explicit import route target, single-active redundancy and a designated forwarder preference. The [LACP system ID](lacp.md) belongs to the port channel. BGP VLAN MAC-VRF policies support RD, one `route-target both` value, and `redistribute learned`.

The projection does not own global VLAN definitions, interface headers, ordinary interface IP settings, BGP headers, EVPN address-family settings, or neighbor configuration. A static flood list is the documented VXLAN flood-list mechanism; it does not represent dynamically learned EVPN flood state. BGP VLAN policies must refer to VLANs with a VXLAN VNI mapping. One device-wide virtual-router MAC is used for all modeled VARP addresses.

The syntax follows the Arista EOS 4.37 VXLAN configuration and command guides, the EOS sample configuration MAC-VRF examples, and the VARP command guide.

- [VXLAN configuration and EVPN multihoming](https://www.arista.com/en/um-eos/eos-vxlan-configuration)
- [VXLAN commands](https://www.arista.com/en/um-eos/eos-vxlan-commands)
- [EOS sample configurations](https://www.arista.com/en/um-eos/eos-sample-configurations)
- [VRRP and VARP commands](https://www.arista.com/en/um-eos/eos-vrrp-and-varp)

## Move static VXLAN between Nexus and Arista

Convert the [two Nexus VLANs](../examples/nxos-vxlan-static.cfg) to [Arista EOS](../examples/eos-vxlan-static.cfg) and back. The final comparison should print nothing.

```sh
rosetta parse nxos examples/nxos-vxlan-static.cfg > nexus.json
rosetta translate eos nexus.json > arista.cfg
rosetta parse eos arista.cfg > arista.json
rosetta translate nxos arista.json > nexus.cfg
diff -u examples/nxos-vxlan-static.cfg nexus.cfg
```

Rosetta uses its own YANG model for these static peer lists. It matches each VLAN to a VXLAN network identifier (VNI) and finds that VNI's remote tunnel endpoints (VTEPs), even when the lists appear in different orders.

| VLAN | VNI | Remote endpoints that receive broadcasts |
|---|---|---|
| 120 | 10120 | 192.0.2.99 and 192.0.2.102 |
| 130 | 10130 | 192.0.2.99 and 192.0.2.100 |

Supply just the mapped VLANs, one source loopback with an IPv4 /32 and one tunnel (`nve1` or `Vxlan1`). Set `shutdown` or `no shutdown` explicitly on the tunnel. Check that choice on the source device if its saved configuration omits a default. Include both Nexus feature commands shown in the example. Use UDP port 4789. Supply access ports, routes to remote endpoints and the appropriate MTU separately for the destination network.

Rosetta expands [Nexus member ranges](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_vxlan_93x.html) and [EOS VLAN flood ranges](https://www.arista.com/en/um-eos/eos-vxlan-configuration) into individual entries. On EOS, a [VLAN-specific list replaces the default list](https://www.arista.com/en/um-eos/eos-vxlan-commands). When converting to Nexus, Rosetta writes the effective list for each current VLAN. Revisit those lists when adding a VLAN. This conversion rejects dynamic EVPN, multicast replication, incomplete mappings and unrelated settings.

In the [two virtual EOS trials](../fixtures/captures/eos/vxlan-tenants/README.md), both VLANs used the same client and server MAC addresses. Each reply went only to the remote endpoint that had sent traffic on that VLAN. The Nexus side has offline checks only.

## Compare two switches on the same Ethernet segment

A server or switch can connect to two Arista switches for redundancy. Both switches must recognize the shared connection. Compare [leaf A](../examples/eos-esi-leaf-a.cfg) with [leaf B](../examples/eos-esi-leaf-b.cfg) offline.

```sh
rosetta check-pair eos examples/eos-esi-leaf-a.cfg examples/eos-esi-leaf-b.cfg
```

The examples pass. They use different physical ports. Both present the same LACP system ID to the device on VLAN 120. On a separate trunk, only one switch should forward at a time. Leaf A uses preference 10000 and leaf B uses 5000. These values can differ so one switch wins the election.

Try changing the last byte of the first `route-target import` on leaf B from `10` to `11`. Rosetta reports `eos-esi-import-target-mismatch`. The two switches could miss each other's advertisements for that connection.

| What the check compares | What to verify on the network |
|---|---|
| Static Ethernet segment identifiers, import targets and redundancy modes | Confirm both switches discover the same peers. With `identifier auto lacp`, Rosetta asks for the learned identifier because the attached device supplies the MAC and key. |
| Explicitly enabled access or trunk ports, defined VLANs, native VLAN, MTU and any configured VLAN to VNI mappings | Check traffic in each VLAN and confirm the rest of the fabric can reach both switches. |
| Active LACP members, explicit port-channel system ID and configured system priority | Confirm both links join the intended bundle and the partner sees compatible keys. Static and passive bundles fall outside this check. |
| Whether both switches use preference-based election and agree on `dont-preempt` | Verify which switch wins each VLAN and what happens when a link fails and returns. |

Use complete, symmetric service definitions with explicit `no shutdown`, switchport mode and VLAN selection. Keep MLAG and EVPN examples separate. A passing comparison still lists the live checks under `reviews`.

## What the virtual switch returned

The [Arista EVPN example](https://www.arista.com/en/um-eos/eos-configuring-evpn) enters `lacp system-id` from the Ethernet segment prompt. In our [first trial](../fixtures/captures/eos/esi/trial-1/report.json), the prompt changed unexpectedly. The [replay](../fixtures/captures/eos/esi/trial-2/report.json) confirmed that cEOSarm 4.35.8M returned to interface mode and stored the command alongside the Ethernet segment.

```text
interface Port-Channel20
   evpn ethernet-segment
      identifier 0000:0000:0000:0000:0020
      route-target import 02:00:00:00:00:20
   lacp system-id 0200.0000.0020
```

All eight replay checks matched the stored configuration. The last two changed the existing preference to 0 and then 65535. The [regression test](../tests/opennv/test_eos_esi.py) combines each change with the segment captured earlier. The [Arista data model](https://avd.arista.com/devel/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html) describes the preference range.

To repeat the readback with the [local lab setup](../lab/eos/README.md), run `bash lab/eos/run.sh campaign-esi-replay`. The lab used one isolated switch at a time. Negotiation, election, forwarding and failover between two switches still need testing.

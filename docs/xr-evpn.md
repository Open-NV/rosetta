# IOS XR EVPN EVI, Ethernet segment, and VXLAN subset

The typed subset covers global EVPN EVI identifiers, the EVI BGP route-target import/export lists, the `advertise-mac` flag, a Bundle-Ether EVPN Ethernet segment with a type-0 identifier and ES import route target, NVE interface VXLAN settings, and bridge-domain EVI/member-VNI association. A VXLAN bridge domain may use `member vni` without an EVI when that VNI is configured on an NVE interface. The subset deliberately leaves `router bgp`, the L2VPN EVPN address family, neighbors, and unrelated EVPN/L2VPN commands to other parsers.

An NVE interface requires a loopback source and at least one VNI mapping. Rosetta checks that VNI intervals do not overlap. Different NVE interfaces cannot share a multicast group or a source interface. Verify unicast reachability to remote tunnel endpoints and multicast routing separately.

The `member vni` bridge-domain form is documented for the ASR 9000 VXLAN gateway and DCI workflows. The EVI-plus-VNI form is retained for DCI associations. The VNI-only form requires a matching NVE membership. An EVI must be mapped to a bridge domain for service forwarding, and advertised MAC routes require `advertise-mac`. Route-target policy and the BGP EVPN control plane must agree across peers. An Ethernet segment must use the same ESI and import route target on each participating PE. Single-active mode directs a VLAN service through one PE at a time and has failover consequences.

## One group or one group per VNI

The [ASR 9000 IOS XR 24.x guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-24xx/implementing-VxLAN.html) describes two ways to map a consecutive VNI range. These examples show alternative commands on an NVE interface.

| Command | Result |
|---|---|
| `member vni 50100-50102 mcast-group 239.1.1.1` | All three VNIs share one multicast group. |
| `member vni 50100-50102 mcast-group 239.1.1.1 239.1.1.3` | Each VNI has its own group, in order. |

IOS XR changes membership at the original range boundaries. Rosetta keeps each range in one record under `xr-evpn/nve-interface/member-vni`. The second command reads as follows.

```json
{
  "id": 50100,
  "end-id": 50102,
  "multicast-group": "239.1.1.1",
  "end-multicast-group": "239.1.1.3"
}
```

A bridge domain still takes **one** `member vni`. The [complete examples](../fixtures/research/iosxr.json) attach VLANs 100, 101 and 102 to three separate bridges. The [tests](../tests/opennv/test_xr_vxlan_ranges.py) catch a swap between two tenants even when the set of VNIs is unchanged. They also reject mismatched range lengths, gaps at a referenced VNI and a bare `vni` under the bridge.

For one VNI, the guide also shows a trailing `0.0.0.0`. Rosetta preserves that exact suffix. Its acceptance on a particular release still needs a device check. All examples here have offline parsing and rendering tests. They need a supported router and multicast underlay to verify forwarding and isolation.

## References

- [ASR 9000 IOS XR 26.x EVPN features](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html)
- [Cisco 8000 IOS XR EVPN configuration guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/evpn/25xx/configuration/guide/b-evpn-cg-cisco8000-25xx.pdf)
- [ASR 9000 IOS XR 24.x VXLAN implementation guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-24xx/implementing-VxLAN.html)

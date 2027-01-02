# Replaying incomplete configuration examples

A fragment can name a port, VLAN or routing process that is defined elsewhere. Use the [context tests](../tests/opennv/test_fragment_context.py) to see what Rosetta needs to interpret 30 such examples across all eight profiles. The [case ledger](../inventory/case-review.csv) retains the original result, source link, fixture path and hash. The tests verify each saved input, check which ones work on their own and add dependencies in memory. For accepted inputs they check the model, rendered configuration and references. Separate tests keep unsupported commands rejected even when their dependencies are supplied. A new native form that can stand alone requires reviewing both the original result and the dependency test.

| Original fragment | Cases | Supplied context | What the tests check |
|---|---:|---|---|
| IOS inbound BGP policy | 1 | Remote AS and synthetic deny clause | The route map remains inbound on the original neighbor. |
| [Nexus IS-IS](nexus-isis.md) | 3 | NET, level and IPv4 family or an attached interface | The staged process works before an address family is configured. Check the family and Ethernet activation separately. A bare overload command remains unsupported. |
| [EOS repair and SR](eos-segment.md) | 2 | MPLS forwarding, NET, address family and SR activation | The original TI-LFA protection setting stays in its address family. |
| [Managed XE GRE](managed-bootstrap.md#service-tunnels-and-controller-commands) | 1 | Service VRF and Ethernet source with address | Keep the source port by name even if its address is known. An omitted service VPN still fails. |
| [Static forwarding](static-fdb.md) on IOS, autonomous XE, NX-OS and EOS | 4 | VLAN and Layer 2 access port with matching membership | The entry keeps the exact MAC, VLAN and port. A VLAN alone still fails. |
| [Wired access](dot1x.md) on IOS, autonomous XE and NX-OS | 4 | Global authentication control, default Catalyst RADIUS list or Nexus feature and port controls as needed | MAB, authenticator role and explicit host mode survive. A server address and method list cannot establish access. |
| [Snooping, inspection and source guard](l2-protection.md) on autonomous XE and NX-OS | 5 | VLANs, DHCP snooping and switchport role | Uplink trust stays separate from access-port source guard and the inspection VLAN list. |
| [EOS MAC ACL](mac-acl.md) | 1 | A named ACL for the existing attachment | Binding direction, list identity and interface survive. The synthetic rule is only a dependency for the test. |
| [Managed XE relay](dhcp-relay.md) and [DHCPv6 pool](dhcpv6.md) | 2 | Service VPN 25, associated interface and address, plus the IPv6 pool binding | Relay destination, DNS options and VPN association are preserved. Manager preview and device deployment remain open. |
| [IOS XR segment identifiers](xr-sid.md) | 2 | IS-IS NET, address family, label blocks and interfaces | The original large adjacency index remains unchanged. The synthetic local block starts at 24000 and spans 16768 labels. Verify supported block size and allocations on the target before use. |
| [VyOS segment routing](vyos-segment.md) | 3 | IS-IS process and a point-to-point Ethernet interface | Check TI-LFA flags, a prefix index and the order of two labels independently. |
| [SONiC VLAN and VNI](sonic-vxlan.md) | 2 | VLAN definition and an explicit numeric string in the map | A VLAN alone still fails. Rosetta cannot infer the missing field from the map name. Preserve the optional NVO only where supplied. |

## Local replay

```sh
python -m pytest -q tests/opennv/test_fragment_context.py tests/opennv/test_wired_combinations.py
```

The [wired combinations](../tests/opennv/test_wired_combinations.py) vary host mode, method order, priority, periodic activation, server selection, accounting groups and timers. They compare deliberately changed readbacks, including reversals of priority with unchanged method order. The [isolated EOS trial](../fixtures/captures/eos/wired-auth/trial-1.json) covers only six selected settings on one image.

These are offline parsing checks. Neither supplying the context nor detecting a changed command proves deployability, packet handling or convergence. The inventory counts each original example once and gives no additional device credit for synthetic combinations.

# Keep Nexus BGP neighbors in the right routing table

Two customers can use the same neighbor address. In this [Nexus example](../examples/nxos-bgp-vrf.cfg), RED and BLUE both use `192.0.2.102`. Each VRF has its own router ID, remote AS and filters. Both belong to local AS 64512.

| Routing table | Neighbor AS | Import 203.0.113.0/25 | Export 198.51.100.0/25 |
|---|---:|---|---|
| RED | 64513 | Permit | Permit |
| BLUE | 64514 | Deny | Deny |

The example reverses the import and export policies in BLUE on purpose. This makes a mix-up visible even when the peer address and prefix stay the same.

## Try the four route checks

Run these commands from the repository root after [installing Rosetta](../README.md).

```sh
rosetta check-bgp-filters nxos examples/nxos-bgp-vrf.cfg --routes examples/nxos-bgp-vrf-routes.json
rosetta parse nxos examples/nxos-bgp-vrf.cfg --openconfig > nexus-bgp.json
rosetta translate nxos nexus-bgp.json --openconfig > nexus-bgp.cfg
diff -u examples/nxos-bgp-vrf.cfg nexus-bgp.cfg
```

Expect a passing report with the four decisions above and an empty diff. The [route file](../examples/nxos-bgp-vrf-routes.json) specifies the VRF on every row. Omitting `vrf` selects the default table. A missing table, peer or policy produces an error. The check evaluates prefix filters only. It cannot determine whether a BGP session will establish or which path will win.

## What survives conversion

- **NX-OS configuration.** Rosetta reads a remote AS on the neighbor line or underneath it. It keeps the VRF's unicast families separate from the families enabled on each neighbor. It can preserve IPv4 and IPv6 networks, session timers, source interfaces, multihop, community settings, route maps, route reflection and prefix limits in the [tested forms](../tests/opennv/test_common_nxos_bgp_vrf.py).
- **OpenConfig.** Each named table needs a matching `vrf context`. Its BGP protocol goes under that network instance. Rosetta can read these named unicast sessions back for NX-OS. All tables must agree on the local AS. The [conversion tests](../tests/opennv/test_common_bgp_instances.py) include the default table and two VRFs sharing one neighbor address.
- **Limits.** The example assumes BGP is already enabled. Platform feature switches, network origination, send-community and unsupported policies prevent this OpenConfig conversion. Keep the complete configuration for a native comparison. Rosetta refuses to move a Nexus VRF peer into a different platform's default table.
- **Incomplete inputs.** An undeclared VRF or missing route map remains visible in reference checks. A source interface assigned to the wrong table, an unconfirmed process family or an IPv6 neighbor without an explicit VRF router ID triggers review. Rosetta does not invent any of these settings.

## What still needs a router

These are documentation-based examples and offline checks. On an isolated Nexus pair, enable BGP, provide reachability in each VRF and verify the local router ID, remote AS, received prefixes and advertised prefixes separately in RED and BLUE. Confirm that a policy change in one table leaves the other unchanged. Check IPv6 next-hop reachability independently.

Cisco documents the [Nexus BGP hierarchy and neighbor options](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html), [IPv6 router ID considerations](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) and [Layer 3 virtualization](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_layer_3_virtualization.html).

For IOS and autonomous IOS XE, the [inbound policy tests](../tests/opennv/test_common_bgp_policy.py) use a second peer to catch a misplaced attachment, a reversed direction or a changed policy action. The [IOS XE edge lab](../fixtures/captures/iosxe/c8000v-edge/README.md) also returned that type of inbound policy on one of two peers. The saved IOS attachment alone lacks a peer AS. Rosetta continues to reject that incomplete input.

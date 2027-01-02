# Check a Cisco IOS campus border against its control plane

A campus border asks where to send traffic for an endpoint. The control plane holds the registrations it can use to answer. Rosetta compares the saved configurations for those two roles on a Catalyst 6500. A wrong routing instance can send the query to the wrong set of registrations even when the IP addresses look right.

**These examples come from documentation.** We have no readback or forwarding results for this hardware. The samples omit site authentication and routing beyond the interfaces shown. Keep keys private and remove them from input files before parsing. The parser rejects authentication commands.

## Try the saved pair

From the repository root, with Rosetta installed, run

```sh
rosetta check-campus-pair fixtures/devices/ios-campus/border.cfg fixtures/devices/ios-campus/control.cfg
```

The [border](../fixtures/devices/ios-campus/border.cfg) uses an IPv4 loopback to reach the [control plane](../fixtures/devices/ios-campus/control.cfg) for both IPv4 and IPv6 endpoints. The two examples combine Cisco's separate address-family examples. They use synthetic addresses and one site. Instance 0 is implicit in the default site entries.

| Border table | Instance | IPv4 pool | IPv6 pool |
| --- | ---: | --- | --- |
| Default | 0 | `203.0.113.0/25` | `2001:db8:203::/64` |
| BLUE | 51 | `203.0.113.128/25` | `2001:db8:51::/64` |

A matching pair reports `passed_pair_checks` as true. Exit code 1 indicates a mismatch. Exit code 2 indicates unreadable or unsupported input. Try changing instance 51 to 52 in a copy of the control file. The report flags the instance mismatch and the pools that lost their match.

| Example issue | What to check |
| --- | --- |
| `ios-campus-pool-coverage` | For each border pool, look for a site entry in the same instance. A broader site entry qualifies only with `accept-more-specifics`. |
| `ios-campus-vrf-address-family` | Confirm the named routing table enables the address family of each pool. |
| `ios-campus-source-locator` | Check that the fabric-facing Ethernet port has IPv4 addressing and selects a global loopback in the local locator set. |
| `ios-campus-resolver` | Check the remote resolver addresses for each family against the control node's locators. |

The comparison assumes a self-contained pair. Both sides must cover the same instances and serve the requested families. Extra resolvers or sites in another instance require a separate review. The pool check compares configuration intent. A border query and an endpoint registration are different operations, so a match cannot establish that an endpoint actually registered.

## What Rosetta keeps

```sh
rosetta parse ios fixtures/devices/ios-campus/border.cfg > border.json
rosetta translate ios border.json
```

The [OpenNV YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) stores the campus settings under `ios-campus-vxlan`. An explicit `encapsulation vxlan` selects this model. It preserves locator priorities and weights, source interfaces, per-instance map requests, site permissions, security group tagging, proxy settings and resolver roles. The plain [LISP ingress parser](lisp-itr.md) still handles configurations without campus encapsulation. Classic IOS retains the distinction between `ip vrf` and `vrf definition`.

The campus model uses IPv4 locators even when the endpoint family is IPv6, following Cisco's complete examples. It limits the number of remote resolvers to two per family, locator priority to 0–255 and weight to 0–100. These are conservative modeling choices pending a check on the target release. The standard OpenConfig export rejects this extension to avoid losing intent.

## What needs a physical lab

1. Confirm the chassis, supervisor, Ethernet modules, IOS release and fabric license. Check the [IOS 15.4(1)SY release notes](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/release_notes/release_notes_15_4_SY.html) for hardware limits.
2. Configure authentication privately and establish underlay reachability. Verify accepted registrations for both instances and the device response to an unauthorized prefix.
3. Read back both configurations. Check that each pool resolves to the intended endpoint location and that traffic stays in the correct routing table.
4. Inspect VXLAN encapsulation and security group policy in each direction. Test IPv6 endpoint traffic separately. Cisco excludes IPv6 Layer 3 mobility.

Cisco's [Campus Fabric guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/Campus_Fabric.html) limits this switch to border and control-plane roles and describes capacity and licensing. The [router commands](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-config-cmds.html) and [interface commands](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-if-config-cmds.html) provide additional syntax. Fabric edge configuration, generic EVPN and managed IOS XE require separate evidence.

To contribute, share a sanitized input, expected output, device model and release, plus any differences seen on readback. Replace identifying addresses consistently across both files and remove keys, account data and customer identifiers.

# Move BGP route filters from Cisco IOS XE to Arista EOS

A partner advertises two networks. Both match a broad permit rule, but one also matches an earlier deny rule. Reversing those rules would let the blocked network through.

## Try it offline

After [installing Rosetta](../README.md#try-it-with-python-311-or-newer), run these commands from the repository root. They only read and write local files.

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-bgp-filters.cfg --openconfig > filters.json
.venv/bin/rosetta translate eos filters.json --openconfig > eos-filters.cfg
.venv/bin/rosetta parse eos eos-filters.cfg --openconfig > checked.json
diff -u filters.json checked.json
```

The comparison should print nothing. Inspect the [Cisco input](../examples/iosxe-bgp-filters.cfg), [OpenConfig JSON](../fixtures/captures/eos/openconfig-filters/openconfig.json) and [Arista output](../fixtures/captures/eos/openconfig-filters/translated.cfg).

The first prefix list uses `permit` to identify a network and its more specific routes. **The route map decides whether to accept or reject that match.** The partner rule allows networks inside `203.0.113.0/24` with a prefix length of 25 or 26.

```text
ip prefix-list BLOCKED seq 10 permit 203.0.113.128/25 le 32
ip prefix-list PARTNER seq 10 permit 203.0.113.0/24 ge 25 le 26
route-map FROM-PARTNER deny 10
 match ip address prefix-list BLOCKED
!
route-map FROM-PARTNER permit 20
 match ip address prefix-list PARTNER
!
```

In OpenConfig, the statements are named `10` and `20`. The first has the result `REJECT_ROUTE` and the second has `ACCEPT_ROUTE`. The neighbor’s IPv4 unicast settings select the route maps for each direction.

```json
{
  "import-policy": ["FROM-PARTNER"],
  "default-import-policy": "REJECT_ROUTE",
  "export-policy": ["TO-PARTNER"],
  "default-export-policy": "REJECT_ROUTE"
}
```

## What the virtual switch did

A single Arista cEOSarm 4.35.8M switch ran the translation. An isolated test peer advertised both partner routes and recorded what EOS sent back. The [lab setup](../fixtures/captures/eos/openconfig-filters/support.cfg) supplied Ethernet1 and the two local routes separately. Both local routes were present, so the export check could detect a missing filter.

| Direction | Network | [Observed result](../fixtures/captures/eos/openconfig-filters/exchange.json) |
|---|---|---|
| Partner to EOS | `203.0.113.0/25` | EOS selected the route through the partner. |
| Partner to EOS | `203.0.113.128/25` | Absent from the BGP table. The earlier deny took precedence. |
| EOS to partner | `198.51.100.0/25` | The only network the partner received. |
| EOS to partner | `198.51.100.128/25` | Present on EOS and absent at the partner. |

When the partner withdrew its routes, EOS removed the learned route and kept both local routes. The [configuration read from EOS](../fixtures/captures/eos/openconfig-filters/observed.cfg) shows both filters under IPv4 unicast. [Replay the test](../lab/eos/policy/README.md#translated-route-filters) or inspect the [offline checks](../tests/opennv/test_openconfig_policy_lab.py), which also cover /24, /26 and /27 boundaries and the effect of reversing the rules.

The live check covers IPv4 route selection, advertisement and withdrawal. The IOS XE input was synthetic. IPv6, packet forwarding, restarts, hardware and controller behavior still need separate checks for this translation.

## Supported combinations

| Filter location | Profiles tested offline |
|---|---|
| Explicit IPv4 or IPv6 unicast family | Cisco IOS, standalone IOS XE, SD-WAN managed IOS XE, NX-OS and Arista EOS |
| Direct IPv4 neighbor in router mode | Cisco IOS, standalone IOS XE and Arista EOS |

Keep the inbound and outbound route maps together with all referenced prefix lists. The conversion preserves the attachment location. Router mode can affect additional address families on EOS. Check the [Arista BGP guide](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp), [Arista route maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) and [Cisco IOS XE eBGP guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_irg-external-sp-0.html) for native behavior.

- Use single-family, permit-only prefix lists numbered 10, 20 and so on. The bundled [OpenConfig prefix set](../ntc_rosetta/yang/openconfig/release/models/policy/openconfig-routing-policy.yang) has no field for native list numbers or deny actions. Express a rejection in a route-map statement.
- Use exact networks or a canonical length range. A lower bound above the network length uses `ge`. An upper bound below the family maximum uses `le`. Use `le` alone to include the original network and its more specific routes.
- Each route-map statement matches one prefix list and ends with permit or deny. A final unconditional rule may follow. Rosetta stops on missing references, mixed address families, unsupported actions, a single unpaired direction or multiple policies in the same direction.
- If Rosetta rejects your configuration, keep its filters intact. [Share a sanitized example](../CONTRIBUTING.md#share-a-production-example) with the OS version, one route you expect to allow and one you expect to block.

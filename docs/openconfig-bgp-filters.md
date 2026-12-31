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

The IPv4 lab covered route selection, advertisement and withdrawal. The IOS XE input was synthetic. We tested packet forwarding separately with IPv6. Neither experiment establishes hardware or controller behavior.

## IPv6 filters across a restart

The [IPv6 example](../examples/iosxe-bgp-ipv6-filters.cfg) uses an IPv6 connection to the partner. The first rule blocks `2001:db8:111::/48` and more specific routes. The next rule accepts /64 through /72 routes inside `2001:db8:110::/47`. Both test routes match that second rule. Keeping the deny first matters.

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-bgp-ipv6-filters.cfg --openconfig > ipv6.json
.venv/bin/rosetta translate eos ipv6.json --openconfig > eos-ipv6.cfg
.venv/bin/rosetta parse eos eos-ipv6.cfg --openconfig > checked-ipv6.json
diff -u ipv6.json checked-ipv6.json
```

[OpenConfig JSON](../fixtures/captures/eos/ipv6-filter-restart/trial-4/openconfig.json) · [Translated EOS commands](../fixtures/captures/eos/ipv6-filter-restart/trial-4/translated.cfg) · [Full lab commands](../fixtures/captures/eos/ipv6-filter-restart/trial-4/submitted.txt)

One isolated cEOSarm 4.35.8M switch connected the partner on Ethernet1 and a separate sender on Ethernet2. We saved the configuration once and tested traffic. The partner then withdrew its routes. We removed one local advertisement without saving and restarted the switch. Before repeating the exchange, we compared the [saved settings](../fixtures/captures/eos/ipv6-filter-restart/trial-4/before/startup-withdrawn.cfg), the [unsaved change](../fixtures/captures/eos/ipv6-filter-restart/trial-4/before/running-withdrawn.cfg) and the [restored settings](../fixtures/captures/eos/ipv6-filter-restart/trial-4/restored/running.cfg).

In each phase we sent eight numbered packets to each destination. The [receiver counts](../fixtures/captures/eos/ipv6-filter-restart/trial-4/progress.json) include only packets that crossed one router.

| Destination | Before restart | After withdrawal | After restart | After second withdrawal |
|---|---:|---:|---:|---:|
| Always connected · `2001:db8:1::2` | 8 | 8 | 8 | 8 |
| Allowed · `2001:db8:110::7` | 8 | 0 | 8 | 0 |
| Blocked · `2001:db8:111::7` | 0 | 0 | 0 | 0 |

[Before](../fixtures/captures/eos/ipv6-filter-restart/trial-4/before/readback.json) and [after](../fixtures/captures/eos/ipv6-filter-restart/trial-4/restored/readback.json) restarting, the peer received only `2001:db8:210::/64` and observed its withdrawal. The unsaved removal disappeared on restart. The blocked local route `2001:db8:211::/64` stayed in EOS and never reached the peer.

### Why we ran four trials

The [first trial](../fixtures/captures/eos/ipv6-filter-restart/trial-1/provenance.json) exchanged routes but received no packets, including the always-connected check. It also stopped at an unexpected prompt after restarting. Neither packet filtering nor recovery could be confirmed from that run.

The [second trial](../fixtures/captures/eos/ipv6-filter-restart/trial-2/before/sender.json) tested the sender separately. With [checksum offload](https://docs.kernel.org/networking/checksum-offloads.html) enabled, the receiver recorded 11 bad checksums, including three warm-up packets. With the virtual sender calculating checksums, it recorded zero errors and received all eight measured packets. The change applies only to the isolated test endpoint.

In the second trial, the switch [restored the saved hostname and filters](../fixtures/captures/eos/ipv6-filter-restart/trial-2/restored/readiness.json), but its command prompt differed from the expected one. The test stopped before it could check traffic again. The [third trial](../fixtures/captures/eos/ipv6-filter-restart/trial-3/provenance.json) timed out while reading the running configuration after restart. The runner now retries a slow read and requires both configurations to match in the same attempt.

In the fourth trial we [verified the hostname and filters directly](../fixtures/captures/eos/ipv6-filter-restart/trial-4/restored/readiness.json) and used the prompt only to track command mode.

[Repeat the lab](../lab/eos/ipv6/README.md#translated-ipv6-filters-across-a-restart) or review [how EOS loads startup configuration](https://www.arista.com/en/um-eos/eos-configuration-files). This tests recovery in a virtual switch. It does not measure uninterrupted service, a hardware power cycle or an upgrade.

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

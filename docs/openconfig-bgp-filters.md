# Move BGP route filters from Cisco IOS XE to IOS XR, Arista EOS, SONiC or VyOS

A partner advertises two networks. Both match a broad permit rule, but one also matches an earlier deny rule. Reversing those rules would let the blocked network through.

For a Cisco neighbor with a prefix list attached directly, or a managed IOS XE service VPN, see [Check Cisco neighbor filters](ios-bgp-prefix-lists.md).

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

## Check which provider should win

Both providers can pass the same import filter even if someone swaps their preferences. To catch that error, check the value assigned by each policy. This example follows [Cisco's route-map syntax](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-a1.html) and [Arista's BGP route preference rules](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp).

```sh
rosetta parse iosxe examples/iosxe-bgp-failover.cfg --openconfig > providers.json
rosetta translate eos providers.json --openconfig > providers.cfg
rosetta check-bgp-filters eos providers.cfg --routes examples/bgp-routes-failover.json
```

The [six checks](../examples/bgp-routes-failover.json) expect local preference 200 on the primary and 120 on the backup. Each provider must also reject the adjacent network and prevent transit. A missing or different preference fails the check even when the route is permitted.

```json
{"neighbor": "192.0.2.102", "direction": "import", "prefix": "203.0.113.0/25", "expect": "permit", "expect-local-preference": 200}
```

The optional `expect-local-preference` field checks an explicit setting on a permitted import. Rosetta makes no assumption about the router's default value. IOS, standalone IOS XE and EOS can exchange the [OpenConfig BGP action](../ntc_rosetta/yang/openconfig/release/models/bgp/openconfig-bgp-policy.yang) `openconfig-bgp-policy:bgp-actions/config/set-local-pref` on IPv4 and IPv6 prefix matches. Unsupported actions and export use stop conversion.

The offline command checks policy results. The [live IPv4 test](../fixtures/captures/eos/policy-competing/README.md) also checked which link carried packets when the primary route was withdrawn and restored.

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

## Check specific routes before a migration

For [NX-OS peers in different routing tables](nxos-bgp-vrf.md), include the exact `vrf` name in each route case. Without it, Rosetta checks only the default table. A missing filter in the selected table is an error.

List the networks you expect a peer to send or receive. [IPv4 cases](../examples/bgp-routes-ipv4.json) and [IPv6 cases](../examples/bgp-routes-ipv6.json) include both sides of the permitted length range, overlapping rules, an exact export and the default route.

```json
[
  {"neighbor": "192.0.2.102", "direction": "import", "prefix": "203.0.113.0/25", "expect": "permit"},
  {"neighbor": "192.0.2.102", "direction": "import", "prefix": "203.0.113.128/25", "expect": "deny"}
]
```

`import` checks what the local router accepts from the neighbor. `export` checks what the local router allows toward it. Use the same cases on both sides of a conversion.

```sh
.venv/bin/rosetta check-bgp-filters iosxe examples/iosxe-bgp-filters.cfg --routes examples/bgp-routes-ipv4.json
.venv/bin/rosetta parse iosxe examples/iosxe-bgp-filters.cfg --openconfig > filters.json
.venv/bin/rosetta translate vyos filters.json --openconfig > filters.set
.venv/bin/rosetta check-bgp-filters vyos filters.set --routes examples/bgp-routes-ipv4.json
```

If the report includes `prefix-limits-not-evaluated`, that number counts configured receive limits. Each test route is checked separately. A passing filter test cannot predict whether the combined routes would exceed a [neighbor’s prefix limit](openconfig-bgp-limits.md).

The first route matches rule 20. The second matches rule 10 first and is denied. A null `statement` means no rule matched and the default rejected the route. The command returns 0 when every expectation matches, 1 when a decision differs and 2 when it cannot check the input. Cases must use canonical network addresses and unique combinations of neighbor, direction and prefix.

The checker evaluates the prefix filters offline. A permit does not guarantee that BGP selects or advertises the route. The report counts plain BGP `network` statements separately. It does not evaluate route origination. Keep those statements outside the file you translate through OpenConfig.

## How IOS XR evaluates the filters

IOS XR uses named prefix sets and Routing Policy Language (RPL). In the [IPv4 configuration](../examples/iosxr-bgp-filters.cfg), `203.0.113.128/25` matches both sets. The earlier drop wins. The other half of the network, `203.0.113.0/25`, matches only the second set and passes.

```text
route-policy FROM-PARTNER
 if destination in BLOCKED then
  drop
 elseif destination in PARTNER then
  pass
 else
  drop
 endif
end-policy
```

The neighbor uses `route-policy FROM-PARTNER in` and `route-policy TO-PARTNER out` under `address-family ipv4 unicast`. Both directions stay with that family. The [IPv6 example](../examples/iosxr-bgp-ipv6-filters.cfg) uses a separate peer and a separate pair of policies.

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-bgp-filters.cfg --openconfig > filters.json
.venv/bin/rosetta translate iosxr filters.json --openconfig > xr.cfg
.venv/bin/rosetta check-bgp-filters iosxr xr.cfg --routes examples/bgp-routes-ipv4.json
.venv/bin/rosetta parse iosxr xr.cfg --openconfig > returned.json
diff -u filters.json returned.json
.venv/bin/rosetta check-bgp-filters iosxr examples/iosxr-bgp-ipv6-filters.cfg --routes examples/bgp-routes-ipv6.json
```

Both reports should show `"passed": true` for 12 routes each. The comparison should print nothing. These are offline checks against synthetic configurations based on the Cisco NCS 540 guide for IOS XR 25.1.x through 25.4.x. We have yet to check them on [an XR router](../lab/README.md).

- [Prefix sets](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/25xx/b-routing-cg-25xx-ncs540.pdf#page=195) can use exact networks, `eq`, `ge` and `le`. Rosetta represents an exact length above the base mask as an equal lower and upper bound in OpenConfig. Keep IPv4 and IPv6 in separate sets.
- [RPL can continue after a pass](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/25xx/b-routing-cg-25xx-ncs540.pdf#page=206). Rosetta converts one ordered chain ending at `endif`. It rejects attribute changes, nested policies and later actions during this conversion. With no attribute changes, an omitted `else` and an explicit `else drop` both become default rejection. An `else pass` becomes a final unconditional permit.
- XR branches have no sequence numbers. Rosetta assigns statement names `10`, `20`, and so on in evaluation order. For conversion to XR, use that numbering and express an unmatched rejection through the default action.
- [Neighbor attachments](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/25xx/b-routing-cg-25xx-ncs540.pdf#page=184) are separate from process settings. If a file also declares a global unicast family, Rosetta preserves it between XR and NX-OS. Other targets reject that additional scope. The examples assume the process and peer reachability are already in place.

## How VyOS attaches the filters

VyOS configures the family directly on each neighbor. Both lines create the `ipv4-unicast` node. No additional activation command is needed for this family.

```text
set protocols bgp neighbor '192.0.2.102' address-family ipv4-unicast route-map export 'TO-PARTNER'
set protocols bgp neighbor '192.0.2.102' address-family ipv4-unicast route-map import 'FROM-PARTNER'
```

The [VyOS BGP guide](https://docs.vyos.io/en/1.5/configuration/protocols/bgp.html) shows the attachment syntax. [Prefix lists](https://docs.vyos.io/en/1.5/configuration/policy/prefix-list.html) select networks. [Route maps](https://docs.vyos.io/en/1.5/configuration/policy/route-map.html) decide whether to accept a match, and [FRR rejects an unmatched route](https://docs.frrouting.org/en/latest/routemap.html). Rosetta keeps direct prefix-list attachments and extra neighbor controls in the native model. An OpenConfig conversion stops if it cannot preserve them.

### What VyOS kept

A [single VyOS rolling 2026.12.24-0014 guest](../fixtures/captures/vyos/openconfig-filters/provenance.json) committed the [translated commands](../lab/vyos/filter_review/candidate.set) in two stages. Each pair of [configuration reads](../fixtures/captures/vyos/openconfig-filters/observations.json) returned the same settings.

| Stage | Commands returned on each read | Expected route decisions checked offline |
|---|---:|---:|
| IPv4 peer and filters | 20 | 12 |
| Add IPv6, retain IPv4 | 38 | 24 |

[Replay the lab](../lab/vyos/commit_review/README.md#reproduction) or [inspect the checks](../tests/opennv/test_bgp_filter_check.py). Each read converted back to IOS XE through OpenConfig. We compared each named definition separately because VyOS lists them in a different order. The order of rules inside a policy must stay the same.

The offline checks also matched four IPv4 and four IPv6 decisions from the Arista exchanges above.

### What VyOS forwarded

A [separate VyOS test with a live BGP peer](../lab/vyos/bgp_transit/README.md) used the same 38 translated commands. Rosetta’s eight decisions matched the routes accepted and advertised by VyOS. For both IPv4 and IPv6, packets reached the permitted destination while the route was present, stopped after withdrawal and arrived again after restoration. The blocked destinations received no packets. All 64 control packets arrived.

The peer also saw VyOS withdraw and restore the two permitted exports. The [saved observations](../fixtures/captures/vyos/bgp-transit/trial-2/observations.json) cover one virtual router and one release. Persistence across a VyOS reboot remains untested.

## How SONiC applies the filters

The [combined SONiC example](../examples/sonic-bgp-filters.json) has one IPv4 and one IPv6 neighbor. Convert the [same two neighbors on VyOS](../lab/vyos/filter_review/candidate.set) and check the expected routes with these commands.

```sh
.venv/bin/rosetta parse vyos lab/vyos/filter_review/candidate.set --openconfig > dual.json
.venv/bin/rosetta translate sonic dual.json --openconfig > sonic.json
diff -u examples/sonic-bgp-filters.json sonic.json
.venv/bin/rosetta check-bgp-filters sonic sonic.json --routes examples/bgp-routes-ipv4.json
.venv/bin/rosetta check-bgp-filters sonic sonic.json --routes examples/bgp-routes-ipv6.json
```

Each `BGP_NEIGHBOR_AF` row enables one family. Its [inbound and outbound lists](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang#L356-L412) each name one declared route map. Use `PREFIX_SET` to specify the address family and `PREFIX` for the networks and lengths. Each rule in `ROUTE_MAP` uses `match_prefix_set` for either family.

The [SONiC schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang#L171-L185) also defines `match_ipv6_prefix_set`. The [routing software in this image](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py#L1983-L1984) chooses the command from the mode of the referenced set. Rosetta preserves the separate IPv6 field for native configurations, flags it for review and declines OpenConfig conversion for that form.

**Check the running filters before relying on the stored configuration.** On [SONiC VS after restart](../lab/sonic/bgp_startup/README.md), the database kept every supplied table. Neither running configuration sample contained any BGP filters. On the same build, [direct handler delivery](../lab/sonic/bgp_filters/README.md) and a separate run with the packaged routing manager started explicitly both applied the filters.

### Compare saved and active SONiC filters

Use `--sonic-active` to check a local copy of the relevant FRR running configuration alongside the route decisions. The first command checks the normal export policy. The second checks a temporary hold on both exports.

```sh
.venv/bin/rosetta check-bgp-filters sonic examples/sonic-bgp-filters.json --routes examples/bgp-routes-ipv4.json --sonic-active examples/sonic-bgp-filters.active.txt
.venv/bin/rosetta check-bgp-filters sonic examples/sonic-bgp-hold-exports.json --routes examples/bgp-routes-export-hold.json --sonic-active examples/sonic-bgp-hold-exports.active.txt
```

Compare the [32 original lines](../examples/sonic-bgp-filters.active.txt) with the [36 lines during the hold](../examples/sonic-bgp-hold-exports.active.txt). The added sequence 5 rules deny each local prefix before the sequence 10 permits. SONiC withdrew both advertisements while SONiC kept both local routes. Removing those two rules restored the advertisements.

Use an extract in the same order as the examples. Include all prefix lists, all route-map statements with their matches, the BGP process and router ID, remote AS numbers, family boundaries, activations and both policy bindings. Keep additional actions and rules in the extract so they cause a mismatch. Omit headings, separators and unrelated sections. Keep the file private. This comparison covers explicit set modes, numbered permit entries, declared maps and simple default-table neighbors with both directions enabled. It ignores indentation and blank lines. Other orders or additional options can fail even if they are equivalent.

A mismatch returns exit code 1 even when all offline route decisions pass. A match checks only the supplied lines. Confirm actual routes with a peer before drawing conclusions about forwarding.

## Supported combinations

| Filter location | Profiles tested offline |
|---|---|
| Explicit IPv4 or IPv6 unicast family | Cisco IOS, standalone IOS XE, SD-WAN managed IOS XE, IOS XR, NX-OS, Arista EOS, SONiC and VyOS |
| Direct IPv4 neighbor in router mode | Cisco IOS, standalone IOS XE and Arista EOS |

Keep the inbound and outbound policies together with all referenced prefix lists or sets. The conversion preserves the attachment location. Router mode can affect additional address families on EOS. Check the [Arista BGP guide](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp), [Arista route maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) and [Cisco IOS XE eBGP guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_irg-external-sp-0.html) for native behavior.

- Use single-family, permit-only prefix lists numbered 10, 20 and so on. The bundled [OpenConfig prefix set](../ntc_rosetta/yang/openconfig/release/models/policy/openconfig-routing-policy.yang) has no field for native list numbers or deny actions. Express a rejection in a route-map statement.
- Use exact networks or a canonical length range. A lower bound above the network length uses `ge`. An upper bound below the family maximum uses `le`. Use `le` alone to include the original network and its more specific routes.
- Each route-map statement matches one prefix list and ends with permit or deny. A final unconditional rule may follow. Rosetta stops on missing references, mixed address families, unsupported actions, a single unpaired direction or multiple policies in the same direction.
- If Rosetta rejects your configuration, keep its filters intact. [Share a sanitized example](../CONTRIBUTING.md#share-a-production-example) with the OS version, one route you expect to allow and one you expect to block.

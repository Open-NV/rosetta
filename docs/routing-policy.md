# Routing policy

Rosetta keeps prefix selection, route disposition and controller-managed objects separate. The [model](../opennv_rosetta/yang/opennv-rosetta.yang) accepts fragments. A reference may point to a policy elsewhere on the device. Resolve all references, default actions and attachment points against the intended target before using a rendered fragment.

## Ordered lists and maps

The common profile preserves a list name, address family, sequence number, permit or deny, canonical network and optional prefix-length bounds. Explicit rules retain numeric sequence order. The IOS IPv4 exception is described below. Duplicate keys are rejected. A host prefix cannot be replaced with a covering network. Check release-specific sequence and prefix-length limits separately.

In a route map, Rosetta can model an explicit disposition, one named IPv4 or IPv6 prefix-list match, local preference and one additive standard community. Outside the SONiC-specific inline action, a community replacement, multiple match clauses in one family, call or a set action on a deny clause requires additional modeling. Community display format, address-family support and attachment semantics vary. A prefix-list denial used in a match can cause evaluation to continue to another route-map clause. Do not turn it into an unconditional route-map denial.

- [IOS](../fixtures/research/ios.json), [autonomous IOS XE](../fixtures/research/iosxe.json) and [managed XE](../fixtures/research/iosxe_sdwan.json) have separate release assumptions. The [IOS XE route map model](https://netascode.cisco.com/docs/data_models/iosxe/device/route_map/) is a cross-check for common options.
- [Nexus route policy management](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_route_policy_manager.pdf) and [EOS ACLs and route maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) have different native forms. The parser accepts submode lists on these two profiles. An explicit NX-OS exact-length qualifier stays on NX-OS.
- VyOS uses distinct [prefix-list and prefix-list6](https://docs.vyos.io/en/rolling/configuration/policy/prefix-list.html) paths and [route-map rules](https://docs.vyos.io/en/rolling/configuration/policy/route-map.html). The pinned path checker verifies command structure only.
- SONiC [PREFIX_LIST](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-prefix-list.yang) keys include the list name and prefix. Rules with the same name and network would collide regardless of sequence. Translation rejects that case. The [ROUTE_MAP](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) profile covers disposition, local preference and explicit MED and inline community actions. The [recorded cases](recorded-readbacks.md) retain list order and keep this action distinct from an additive community. Its match reference targets PREFIX_SET, a separate table. Rosetta refuses to substitute a PREFIX_LIST reference.

## Route-map continuation

Rosetta preserves an explicit `on-match` transition on a permit clause. The model includes the source profile, plus either `next: true` or a numeric `goto`. The target must exist later in the same map. Rosetta rejects a terminal next, a backward jump, a missing target or a partial merge of a map containing transitions. Supply the complete map to change its control flow. A missing successor remains visible in the [VyOS research examples](../fixtures/research/vyos.json).

| Profile | Next rule | Numbered jump | Limit of this projection |
|---|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-c1.html) and [autonomous XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-route-map-continue.html) | `continue` | `continue 30` | Verify BGP direction, release and set order. |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_route_policy_manager.html) | Excluded | `continue 30` | Confirm consumer and redistribution support on the release. |
| [EOS](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) | `continue` | `continue 30` | Supports explicit positive sequences through 16777215. |
| [VyOS](https://docs.vyos.io/en/1.6/configuration/policy/route-map.html) | `on-match next` | `on-match goto 30` | Requires an explicit following rule. |

Other modeled sequence numbers stay within 1–65535. The model rejects automatic conversion of these transitions between dialects. Managed XE, XR route policies, SONiC actions and packet forwarding policies need separate qualification. The offline checker calls for review of the consumer and set order. It cannot predict which route a particular daemon will select.

In the [cEOSarm lab](../lab/eos/policy/README.md#continuation-trial), both inbound prefixes matched permit 10. The jump to 30 skipped a denial at 20. A filter at 30 then denied only `203.0.113.128/25`. Outbound, implicit continuation sent both candidates to the next test and only `198.51.100.0/25` reached the peer. See the [scoped running configuration](../fixtures/captures/eos/policy-continue/continuation.cfg) and [exchange and withdrawal checks](../fixtures/captures/eos/policy-continue/readback.json). The trial measured prefix selection without set actions or forwarding traffic.

## Distinct policy languages

[IOS XR Routing Policy Language](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/routing-policy-language-wrapper/routing-policy-language-structure.html) has named membership sets and explicit control flow. Positions preserve set member presentation. They do not assign first-match permit or deny behavior. Rosetta models an unconditional pass with optional actions, an unconditional drop, or a destination test against a named set with a pass branch and an explicit drop fallback. An unconditional [drop](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/cumulative/command/reference/b-routing-cr-cisco8000/m-rpl-commands-1.html) uses `drop-all: true` with no conditions or actions. This distinction protects the [passive RIP port](examples/extranet-xr/iosxr.cfg) when policies are merged. Changing an existing unconditional pass to a drop or the reverse requires separate review. A partial branch or missing terminator is rejected. There is no automatic conversion to or from ordered route maps.

[Catalyst SD-WAN policy lists](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) under `policy lists` are represented in the managed tree. Route prefix lists may include length ranges. Data prefix lists use exact members in this profile. Activation, delivery, default policy and effective traffic behavior still require a controller lab.

## Verification

[Regression tests](../tests/opennv/test_policy.py) exercise positive and negative cases and cross-profile model preservation. To qualify behavior, advertise a permitted prefix, a denied host, a prefix outside the range, both range boundaries and a route matching no explicit rule. Compare the accepted and advertised paths, attributes and counters with the intended policy before and after each change. Test route refresh and rollback in both directions. These operational checks are outstanding.

## EOS IPv6 list form

The [Arista IPv6 prefix-list command](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2520) selects a list submode. In [trial 1](../fixtures/captures/eos/campaign/trial-1.json) cEOSarm-lab 4.35.8M rejected an inline IPv6 rule. [Trial 3](../fixtures/captures/eos/campaign/trial-3.json) confirmed the same sequence and prefix in list mode. The EOS renderer emits one header followed by the ordered rules. Inline IPv4 rules are still supported.

The same campaign verified per-VRF IPv4 forwarding. The [EOS L3 VPN examples](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) also document per-VRF IPv6 forwarding. Rosetta keeps both switches under each network instance and requires a matching VRF declaration. Per-VRF IPv6 forwarding remains a documentation-based case.

## BGP community and AS-path filters

`routing-policy/bgp-filter` records the native profile, filter kind, name and
member list. A filter-rule position preserves order. An explicit sequence
has its own leaf. A fragment using a route-map `match community` or
`match as-path` must include the referenced definition of the correct kind.
Identical definitions and new filters can be merged. Changing a filter
already present requires review as a complete replacement.

| Profile | Included input | Preserved distinction |
|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp2.html), [IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-external-sp-0.html) and [managed XE](../fixtures/research/iosxe_sdwan.json) | Standard community lists, AS-path lists, single-name route-map matches | Numbered and named standard communities, decimal and paired values, implicit order and selected well-known names. Check Manager qualification separately. |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m_configuring_route_policy_manager.html) and [EOS](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) | Named AS-path and standard paired community lists | Implicit order. NX-OS also accepts consistently sequenced standard community entries. |
| [IOS XR](../fixtures/research/iosxr.json) | Community pairs and quoted AS-path ios-regex members | Set membership, with no implicit disposition. An RPL program must decide what to do with matching routes. |
| [VyOS](../fixtures/research/vyos.json) | Numbered policy rules with action and regex | Rule order follows the numeric key even when set commands are interleaved. |
| [SONiC](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-routing-policy-sets.yang) | Standard COMMUNITY_SET with ANY or ALL, AS_PATH_SET | The action belongs to the set. [Local observations](../fixtures/captures/sonic/campaigns/sonic-services-37/) establish only CONFIG_DB storage. |

The [regression cases](../tests/opennv/test_bgp_filters.py) exercise a limited
character set for expressions. Rosetta neither executes the patterns nor
converts them between regex engines. Successful translation does not validate
an expression against the target daemon. Test empty, matching, nonmatching,
and overlapping paths and community sets before attaching policy.

### cEOS syntax by release

In [trial 5](../fixtures/captures/eos/campaign/trial-5.json), cEOSarm 4.35.8M rejected the legacy `ip community-list standard NAME` form. [The older manual](https://www.arista.com/assets/data/docs/Manuals/EOS-4.17.2F-Manual.pdf#page=1755) includes it. Preserve that input through inspection. Typed EOS uses [the current named form](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=3432) without `standard`. The [AS-path command reference](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) describes an optional origin selector. Rosetta preserves explicit `any`, `igp`, `egp` and `incomplete` separately from an omitted selector. This allows comparisons with the exact running form.

[Trial 6](../fixtures/captures/eos/campaign/trial-6.json) returned both corrected list commands and the matching clauses in their separate route maps on cEOSarm 4.35.8M. In a separate guest, [VyOS rolling](../fixtures/captures/vyos/policy/) returned all 34 policy commands after commit. These runs leave route selection and advertisement through those policies untested.

## Implicit IOS prefix-list order

[IOS prefix-list syntax](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp2.html) permits omitted sequence
numbers, as does [IPv6 prefix-list syntax](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_08.html). For IOS and autonomous IOS XE, a wholly unnumbered IPv4 or IPv6 list stores
the original order as consecutive positions with `implicit-sequence-profile`.
The renderer omits sequence numbers. Those positions cannot identify entries
in a running list. The merger rejects edits to an existing implicit list or a
change between implicit and explicit numbering. Mixed numbering and duplicate
implicit matches also fail. Compare a device's assigned sequences separately.

An [IOS neighbor route map](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html) under the
BGP process retains its scope and direction. See the [path-selection cases](bgp-paths.md).

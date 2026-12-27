# Routing policy

Rosetta keeps prefix selection, route disposition and controller-managed objects separate. The [model](../opennv_rosetta/yang/opennv-rosetta.yang) accepts fragments. A reference may point to a policy elsewhere on the device. Resolve all references, default actions and attachment points against the intended target before using a rendered fragment.

## Ordered lists and maps

The common profile preserves a list name, address family, sequence number, permit or deny, canonical network and optional prefix-length bounds. It accepts explicit sequences only. It emits numeric sequence order and rejects duplicate keys. A host prefix cannot be replaced with a covering network. Check release-specific sequence and prefix-length limits separately.

In a route map, Rosetta can model an explicit disposition, one named IPv4 or IPv6 prefix-list match, local preference and one additive standard community. A community replacement, multiple match clauses in one family, call, continue, or set action on a deny clause requires additional modeling. Community display format, address-family support and attachment semantics vary. A prefix-list denial used in a match can cause evaluation to continue to another route-map clause. Do not turn it into an unconditional route-map denial.

- [IOS](../fixtures/research/ios.json), [autonomous IOS XE](../fixtures/research/iosxe.json) and [managed XE](../fixtures/research/iosxe_sdwan.json) have separate release assumptions. The [IOS XE route map model](https://netascode.cisco.com/docs/data_models/iosxe/device/route_map/) is a cross-check for common options.
- [Nexus route policy management](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_route_policy_manager.pdf) and [EOS ACLs and route maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) have different native forms. The parser accepts submode lists on these two profiles. An explicit NX-OS exact-length qualifier stays on NX-OS.
- VyOS uses distinct [prefix-list and prefix-list6](https://docs.vyos.io/en/rolling/configuration/policy/prefix-list.html) paths and [route-map rules](https://docs.vyos.io/en/rolling/configuration/policy/route-map.html). The pinned path checker verifies command structure only.
- SONiC [PREFIX_LIST](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-prefix-list.yang) keys include the list name and prefix. Rules with the same name and network would collide regardless of sequence. Translation rejects that case. The [ROUTE_MAP](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) profile covers disposition and local preference. Its match reference targets PREFIX_SET, a separate table. Rosetta refuses to substitute a PREFIX_LIST reference.

## Distinct policy languages

[IOS XR Routing Policy Language](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/routing-policy-language-wrapper/routing-policy-language-structure.html) has named membership sets and explicit control flow. Positions preserve set member presentation. They do not assign first-match permit or deny behavior. Rosetta models an unconditional pass with optional actions, or a destination test against a named set with a pass branch and an explicit drop fallback. A partial branch or missing terminator is rejected. There is no automatic conversion to or from ordered route maps.

[Catalyst SD-WAN policy lists](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) under `policy lists` are represented in the managed tree. Route prefix lists may include length ranges. Data prefix lists use exact members in this profile. Activation, delivery, default policy and effective traffic behavior still require a controller lab.

## Verification

[Regression tests](../tests/opennv/test_policy.py) exercise positive and negative cases and cross-profile model preservation. To qualify behavior, advertise a permitted prefix, a denied host, a prefix outside the range, both range boundaries and a route matching no explicit rule. Compare the accepted and advertised paths, attributes and counters with the intended policy before and after each change. Test route refresh and rollback in both directions. These operational checks are outstanding.

## EOS IPv6 list form

The [Arista IPv6 prefix-list command](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2520) selects a list submode. In [trial 1](../fixtures/captures/eos/campaign/trial-1.json) cEOSarm-lab 4.35.8M rejected an inline IPv6 rule. [Trial 3](../fixtures/captures/eos/campaign/trial-3.json) confirmed the same sequence and prefix in list mode. The EOS renderer emits one header followed by the ordered rules. Inline IPv4 rules are still supported.

The same campaign verified per-VRF IPv4 forwarding. The [EOS L3 VPN examples](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) also document per-VRF IPv6 forwarding. Rosetta keeps both switches under each network instance and requires a matching VRF declaration. Per-VRF IPv6 forwarding remains a documentation-based case.

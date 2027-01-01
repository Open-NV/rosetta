# NAT44 translation profiles

Rosetta models selected IPv4 translation rules in `device/nat44` and keeps
inside and outside roles on the interface that owns them. The profile records
the original platform. The translator refuses automatic conversion between
profiles. Each operating system resolves packet matches, zones, routing and
overlapping translations differently. Changes to an existing policy or
interface role require explicit replacement review.

| Profile and reference | Examples covered | Required target checks |
|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-sy/nat-15-sy-book/iadnat-addr-consv.html) and [autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html) | Static inside source, TCP and UDP ports, list to pool with optional overload, list to interface with overload | ACL selection, interface roles, return path, port exhaustion and timeouts |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/solutions/CVD/SDWAN/cisco-sdwan-zscaler-deploy-guide.html) | Explicit inside and outside roles and interface overload for an IPv4 ACL | Manager preview, service VPN, forwarding path, centralized policy and readback after attachment |
| [Nexus NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_static_and_dynamic_nat_translation_9x.html) | Explicit feature activation, interface roles, static addresses and pool with prefix length | SKU, ASIC table allocation, direction, capacity and rule installation |
| [IOS XR CGN](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/cgnat/configuration/guide/b-cgnat-cg-asr9k-711x/cgipv6-over-vsm.html) | Service, optional active location, inside and outside VRFs, application name, public pool prefix and [per-VRF TCP sequence checks and return filters](iosxr-cgn-firewall.md) | Service card, VRFs, return routes, session capacity and standby failover |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-data-plane-security) | Dynamic source NAT profile with ACL and overload | Profile attachment, platform support and hardware counters |
| [SONiC](https://github.com/sonic-net/SONiC/blob/master/doc/nat/nat_design_spec.md) | STATIC_NAT, STATIC_NAPT, NAT_GLOBAL, NAT_POOL and NAT_BINDINGS | Confirm table schemas on the selected image, NAT zones, ACLs and ASIC programming |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html) | Numbered source and destination rules, masquerade, fixed address, source pool, translated port and paired hairpin rules | Rule execution order, route lookup, connection tracking, firewall direction and unintended matches |

## Evidence and limits

[Tests](../tests/opennv/test_nat44.py) round-trip the native examples,
reject mixed profiles and check missing fields, invalid IPv4 ranges,
malformed ports and conflicting mappings. SONiC uses string-valued database
fields. The [pinned schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-nat.yang)
defines distinct timeouts. The [static destination](../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-nat-static-destination.json)
and [global timeouts](../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-nat-lifetime.json)
matched the isolated CONFIG_DB readback. Those records establish database
behavior only.

The [reference checker](references.md) can identify omitted ACLs, interfaces,
VRFs and pools. External dependencies remain possible in fragments. Route
map selection, overlapping policy rules, additional VRF qualifiers, dynamic
state, underlay reachability and hardware behavior need independent review.
For an isolated test, compare the pre-translation and post-translation
tuples for an allowed packet and an unmatched packet. Repeat in the reverse
direction and after session expiration. Verify return traffic and collect
hit counts on the intended rule before testing failover.

## SONiC policy checks

The [SONiC design](https://github.com/sonic-net/SONiC/blob/master/doc/nat/nat_design_spec.md)
prohibits reusing the same global address for whole-address and port-specific
static mappings. Rosetta also checks static global ports against both ends
of each pool range. These checks use interval comparisons without expanding
the pool. Twice NAT in this profile requires two compatible static entries,
one SNAT and one DNAT. The default static direction is DNAT. Unsupported
mixed dynamic and static groups fail validation. Check their exact behavior
on the intended software build before extending the model.

**An unfiltered binding can select all hosts.** The pinned schema lacks
the optional ACL selector described in the design. Rosetta refuses that
selector on this profile. The pool example is for an isolated database test.
A table match provides no evidence of NAT activation. The schema defaults
the global administrative mode to disabled.

For a complete device, run `require_resolved(candidate)` before rendering.
This rejects a missing ACL, NAT pool or modeled interface reference.
For EOS, separately confirm the service profile attachment on the intended
tunnel. Preserving a profile definition alone provides no attachment.

The isolated image returned [four additional exact database matches](../fixtures/captures/sonic/campaigns/sonic-nat-4/manifest.json).
These cover a TCP/UDP pair, a pool binding, administrative disable with timeouts,
and a twice NAT pair. None exercised conntrack, dynamic allocations or forwarding.

## VyOS software forwarding

A [live ISO trial](../lab/vyos/nat44/) verified the committed settings and
three TCP request/reply exchanges over isolated links. The server checked
the translated source on one flow, the unchanged address on an adjacent
control flow and the translated inbound destination and port on the third.

## cEOS 4.35.8M limitation

In the [second routing feature trial](../fixtures/captures/eos/routing-features/#trial-two)
the cEOSarm CLI reported the NAT profile command unavailable and remained
at the global configuration prompt. The ACL alone appeared in the selected
readback. Offline translation of the documented profile cannot establish
its availability on an EOS image. Verify the exact release, platform,
profile attachment and translated traffic before use.

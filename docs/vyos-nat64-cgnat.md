# VyOS NAT64 and carrier-grade NAT

The `vyos-nat` subtree is restricted to the VyOS profile. NAT64 and CGNAT
are distinct from the existing NAT44 policy subtree and can appear alongside
it. Changing an existing allocation configuration through merge requires
reviewing the complete profile subtree.

## Source NAT64

The projection models one explicit Jool netfilter source rule, including
its numeric rule and pool identifiers, the IPv6 translation prefix,
optional firewall mark and description, explicitly disabled rules/pools,
IPv4 pool address or prefix, port or port range, and optional protocol
selection (TCP, UDP, ICMP).

The rolling VyOS CLI definition and implementation require rule and pool
numbers in 1–999999, a canonical /96 translation prefix with the RFC 6052
reserved ninth octet set to zero, and both address and port information
for explicit pools. The offline subset requires at least one explicit
pool and a single netfilter rule because the model has no namespace
selector. Active pool address/port/protocol intersections are rejected.
Omitting protocols preserves implicit VyOS protocol selection.

The original named-pool /64 research fragment was inconsistent with the
rolling CLI and commit verifier. Rosetta now projects the following configuration.

```
set nat64 source rule 120 source prefix 64:ff9b::/96
set nat64 source rule 120 translation pool 10 address 198.51.100.10
set nat64 source rule 120 translation pool 10 port 8192-16383
set nat64 source rule 120 translation pool 10 protocol tcp
set nat64 source rule 120 translation pool 10 protocol udp
```

The actual translation address must be appropriately routed/owned, and the
client network must reach the translation prefix, including DNS64 when
appropriate. Actual Linux ephemeral-port settings determine whether a pool
can be committed. Review these conditions before application.

## Carrier-grade NAT

The projection models named internal and external IPv4 address pools
with explicit prefixes or inclusive ranges, optional external range
sequence, external port range, per-subscriber port allocation limit,
source/translation pool bindings, and allocation logging.

The rule and sequence identifiers are 1–999999. Each rule requires both
pools and each used pool may be bound by only one rule. The default port
range 1024–65535 and per-user port limit 2000 are considered for capacity
validation when omitted. Rendering does not materialize absent defaults.
External range order and sequence are preserved, as are ordered internal
ranges. Used-pool address overlap, port range overlap and deterministic
block capacity are checked using inclusive interval arithmetic. The
validator does not expand entire pools into individual addresses. Pools
sharing a public address require disjoint external port ranges.

`check-device` reports NAT64 prefix/routing/kernel-port review, CGNAT
subscriber allocation/logging review, and NAT44 coexistence review when
applicable. Kernel Jool availability, actual packet translation, subscriber
allocation logs, and address/port collision behavior need device
qualification.

## Guest evidence

Independent [NAT64](../fixtures/captures/vyos/nat64/provenance.json) and [CGNAT](../fixtures/captures/vyos/cgnat/provenance.json) guests retained seven and nine statements respectively. The CGNAT trial used the full explicit external port range and omitted the optional sequence. The research fixture also tests an explicit sequence. The [lab guide](../lab/vyos/README.md#ethernet-edge-controls) describes the remaining traffic and exhaustion tests.

## Sources

- [VyOS rolling NAT64](https://docs.vyos.io/en/rolling/configuration/nat/nat64.html)
- [VyOS rolling CGNAT](https://docs.vyos.io/en/rolling/configuration/nat/cgnat.html)
- [NAT64 CLI definition](https://github.com/vyos/vyos-1x/blob/current/interface-definitions/nat64.xml.in)
- [NAT64 implementation](https://github.com/vyos/vyos-1x/blob/current/src/conf_mode/nat64.py)
- [CGNAT CLI definition](https://github.com/vyos/vyos-1x/blob/current/interface-definitions/nat_cgnat.xml.in)
- [CGNAT implementation](https://github.com/vyos/vyos-1x/blob/current/src/conf_mode/nat_cgnat.py)

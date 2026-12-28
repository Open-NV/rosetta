# VyOS IPv4 and IPv6 base firewall filters

Rosetta models a bounded subset of the VyOS rolling IPv4 and IPv6 base `input`
and `forward` filter chains. Input filters apply to traffic addressed to the
router. Forward filters apply to transit traffic. Rules are evaluated by
ascending rule number. The model preserves an explicitly configured
`default-action`. When it is absent, it stays absent because VyOS supplies the
chain default. These base-chain rules are distinct from named ACL definitions
and interface references.

Supported rule settings are accept/drop/reject action, source and destination
prefix, TCP/UDP/ICMP/ICMPv6 protocol, TCP/UDP destination port, connection
state, a packet rate limit, and forward-chain DSCP marking. The [pinned firewall definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/firewall/set-packet-modifications-dscp.xml.i) accepts a numeric DSCP in the range 0–63. Use 46 for expedited forwarding. An alias such as `ef` is rejected on this path. A rate limit matches packets at or below the configured rate. Packets
above it continue to later rules or the chain default. Rule order and the
remaining rules therefore affect the result.

Review flags call attention to input policy changes, forwarding policy changes,
rate limits, and DSCP marking. They do not establish whether a rule is safe for
a particular router or whether a target image supports the whole subset.

## Guest evidence

The [signed rolling image](../fixtures/captures/vyos/filter/provenance.json) retained the [twelve-line candidate](../fixtures/captures/vyos/filter/candidate.set) on an isolated guest. The ICMP rule matches all ICMP types from the specified prefix. It has no echo-only restriction. The observed DSCP setting is numeric 46. Only configuration was compared. A lab with data traffic must check the forwarding path, actual rate and burst, policy counters and DSCP after egress.

## References

- [VyOS IPv4 firewall](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html)
- [VyOS IPv6 firewall](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html)
- [VyOS firewall state and rate controls](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html)

The parser and renderer provide offline syntax/model round trips. They do not
claim packet behavior, firewall backend behavior, performance, or acceptance by
a running VyOS release. Validate candidate syntax and policy order against the
specific release and intended topology before applying it.

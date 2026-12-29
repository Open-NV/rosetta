# VyOS Ethernet traffic policies

The `vyos-qos` container holds policies keyed by name, classes keyed by ID,
named DSCP or Ethernet MAC selectors and bindings keyed by interface and
direction. An interface must select a declared policy. Every accepted
configuration retains the policy and direction on rendering. A successful
model comparison still requires queue, traffic and link capacity review.

| Policy | Direction | Modeled controls |
| --- | --- | --- |
| CAKE | Egress | Rate, flow isolation, optional NAT lookup, numeric RTT in milliseconds, normal or aggressive ACK filtering |
| Fair Queue | Egress | Packet limit 1–127, hash interval 0–2147483647 seconds |
| Priority Queue | Egress | Class 1–7, IPv4 and IPv6 DSCP selectors, Ethernet source or destination MAC selectors, queue type and required default queue |
| Limiter | Ingress | Class 1–4090, DSCP selection, bandwidth, burst, exceed action and default settings |

The parser preserves explicit burst suffixes so it never has to guess
whether a target expands a unit in powers of two or ten. The bandwidth
subset includes positive integers, bit-rate suffixes and 1–100 percent.
Link speed must be checked separately for percentage rates. The typed
controls do not cover every matching rule, shaper tree or RED threshold. Each
named Priority Queue match currently carries one criterion.

The [rolling guide](https://docs.vyos.io/en/rolling/configuration/trafficpolicy/index.html)
explains policy selection. The pinned [CLI definitions](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in),
[commit checks](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/qos.py#L251-L308)
and [rate conversion](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/python/vyos/qos/base.py#L176-L213)
supply additional constraints. The negative cases in the
[research fixtures](../fixtures/research/vyos.json) preserve three earlier
assumptions. The model rejects a literal `100ms` RTT, a Fair Queue limit
of 1024 and a Priority Queue class of 10. Check the exact target release
when moving between versions.

The pinned [DSCP selector](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/qos/match-dscp.xml.i)
accepts numeric values 0–63 and a case-sensitive set of named classes.
The model preserves the number or name instead of silently interchanging
the two. Use `EF` for the named class. The second lab trial records why
the earlier lower-case spelling needs review.

See the [lab notes](../lab/vyos/qos/README.md) and
[regression tests](../tests/opennv/test_vyos_qos.py). A qdisc family
alone cannot verify DSCP classification, fairness, bandwidth, policing
or hardware offload under load.

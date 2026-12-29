# VyOS QoS policy variants

The VyOS QoS projection covers offline policy declarations and Ethernet interface attachments for CAKE, Fair Queue, Priority Queue, and ingress Limiter. It does not apply policies or estimate queue behavior.

## Supported variants

CAKE accepts an optional bandwidth rate or percentage, one documented flow-isolation mode, the valueless `flow-isolation-nat` option, integer RTT milliseconds, and normal or aggressive ACK filtering. RTT values must be written as integers. `rtt 100ms` is rejected. The parser rejects `nat` as a flow-isolation value. Use the separate `flow-isolation-nat` command. These distinctions match the pinned VyOS CLI definition and the official traffic-policy reference ([pinned QoS CLI definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in), [VyOS CAKE documentation](https://docs.vyos.io/en/1.5/configuration/trafficpolicy/index.html#cake)).

Fair Queue accepts an optional `queue-limit` from 1 through 127 and `hash-interval` from 0 through 2,147,483,647 seconds. A policy declaration with no child settings is valid because the pinned CLI supplies a queue limit of 127 and hash interval 0. An attached declaration is therefore represented as a policy with no explicit settings. The research case using queue limit 1024 remains rejected. See the [pinned queue definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) and the [official Fair Queue reference](https://docs.vyos.io/en/1.4/configuration/trafficpolicy/index.html#fair-queue).

Priority Queue class IDs are priorities 1 through 7, where lower numbers have higher priority. The typed subset supports named IPv4 or IPv6 DSCP matches and named Ethernet source or destination MAC matches. Each named match is one criterion; combinations inside a single named matcher remain unsupported. Class queue types and an explicit default queue type are supported. A class 10 fragment stays rejected. Queue-policy binding is egress only. The pinned [`class-match` definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/qos/class-match.xml.i) defines Ethernet source and destination leaves, while the [pinned QoS CLI definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) limits Priority Queue classes to 1–7. The [VyOS Priority Queue reference](https://docs.vyos.io/en/1.4/configuration/trafficpolicy/index.html#priority-queue) describes the scheduler and its class priorities.

Limiter remains ingress only and retains the existing requirement for a bandwidth on each configured class. Interface attachment keys are unique per interface and direction, and every attachment must resolve to a typed policy.

## Scope and review

Policy names and DSCP values are rendered as literal configuration tokens. The projection does not model other match criteria, nested queue-policy trees, queue capacity, hardware scheduling behavior, or operational activation. A policy can be syntactically valid while its effectiveness depends on bottleneck placement and device traffic load. Review those conditions before deployment. The vendor docs note that non-shaping Fair Queue and Priority Queue are useful only when the egress interface is congested.

The pinned Fair Queue hash interval range is 0 through 2,147,483,647 seconds. The current rolling prose describes a larger maximum, so this projection deliberately follows the pinned command definition for reproducible versioned behavior.

Three original examples exercise rejection paths.

- CAKE `rtt 100ms` is invalid because the leaf is an integer number of milliseconds.
- Fair Queue `queue-limit 1024` exceeds the pinned 1–127 range.
- Priority Queue class 10 is outside its 1–7 range.

The Fair Queue declaration uses the existing `policy` list with `kind=fair-queue` and an empty optional settings set. `tools/vyos_qos_vectors.py` contains independent expected projections for CAKE, defaulted Fair Queue, and a priority class at the documented upper bound.

`tests/opennv/test_vyos_qos_ether_match.py` adds positive round trips for Ethernet source and destination matches, DSCP matches on both address families, CAKE options, and Fair Queue limits. It also checks malformed MACs and preserves the three historical invalid inputs. The typed Ethernet match values are syntax and configuration projections; they do not prove a packet classifier’s behavior under load.

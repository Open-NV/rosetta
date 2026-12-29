# Offline scale checks

Run `python tools/scale.py --size 5000` from an installed development checkout.
The generator processes one synthetic document at a time. To isolate families,
repeat the case option, for example
`python tools/scale.py --case xr-peers --case sonic-routes --size 5000`.

| Profile | Generated data |
|---|---|
| Classic IOS | A standard BGP community list, a RIP passive-interface list and named firewall inspection classes |
| Autonomous IOS XE | Separate documents for basic BGP neighbors, peers with TTL security, default origination and inbound update storage, IPv4 host routes, ordered prefix lists, classic EIGRP network statements, extended IPv4 ACL entries, per-interface RIP prefix filters, named explicit paths and one-to-one NAT64 bindings |
| Controller-managed IOS XE | IPv4 host routes scoped to service VRF 25, TrustSec IPv4 host bindings and named local policer definitions |
| NX-OS, IOS XR | Nested BGP neighbor address families with distinct export policy references and separate BGP-LS neighbor documents |
| EOS | IPv6 prefix-list submode with ordered host matches, IPv4 RIP network selectors and eBGP neighbors with explicit zero-hop GTSM |
| SONiC | CONFIG_DB static host routes, OSPFv2 networks with composite keys and fine-grained ECMP members |
| VyOS | IPv6 host routes, IPv4 VRF routes, numbered input firewall rules, BGP-LS neighbors and distinct NAT64 translation pools |

The neighbor workloads exercise large configuration documents. They cannot establish feasible peer capacity, route memory needs or support for the generated topology on an image.

Each case checks the typed row count. It compares every rendered statement
with the generated input in order, ignoring standalone CLI separators.
SONiC comparison checks the decoded JSON entries independently of object
ordering or whitespace. CI repeats a smaller batch with 512 entries per
document. A second test adds an unsupported final command or an unknown
field to the last CONFIG_DB entry and requires rejection.

The JSON output separates parsing from rendering and its validation pass.
Timings depend on the Python interpreter, CPU load, architecture and other
work on the host. Use the same environment when comparing revisions.
These tests measure offline configuration handling only. Device limits,
forwarding capacity, TCAM consumption, convergence and recovery require
measurements on the intended equipment.

The generator also injects one unsupported last statement or field in each full-size document. It reports success only when the strict parser rejects that change. The negative check is excluded from the positive timing measurements.

A run with 5,000 entries per document processes 120,000 entries across 24 independent documents. The ECMP member and translation pool counts stress parser behavior only. These examples do not predict available buckets or the kernel translation capacity. The RIP cases exercise parsing and order preservation. Their synthetic interface counts and externally named filters do not imply hardware capacity or a complete partner deployment.

## Overlapping Ethernet handoffs

Run `PYTHONPATH=. python3 tools/tracking_scale.py --pairs 250` to check IOS,
autonomous IOS XE and managed IOS XE. The [generator](../tools/tracking_scale.py)
uses two VRFs with the same 250 prefixes, source subnets and next hops.
Each of the 500 routes depends on its own Ethernet subinterface, VLAN and
line-protocol tracker. Only the autonomous examples set a distance.

The test calculates the expected bindings from each route's prefix and VRF,
checks the parsed model, renders it, parses it again and checks both the
bindings and the normalized models. It reports SHA-256 digests of the input
and output so runs can be reproduced. Rendering can change command order.
The checks compare the meaning of the declarations even when their digests
differ.

The [smaller examples](../fixtures/devices/wan-tracking/README.md) also
exercise IP SLA and named endpoint trackers. These are offline tests.
The managed profile still requires Manager validation, and the generated
counts do not establish the number of subinterfaces or trackers supported
on any specific device.

## Fleet comparisons

Run `python tools/scale_fleet.py --copies 128` from the repository root with the project installed. The [batch checker](fleet.md) processes each of 1,024 synthetic device pairs in sequence. The generator uses a different hostname for every device and changes the observed hostname in 64 pairs, spread across all eight profiles. All other pairs retain the alternate native formatting.

The test verifies the row number, profile, comparison, issue code and result for every pair. It also requires the batch to fail when deliberate changes are present. The timer covers comparison, excluding input creation and cleanup. Temporary files are removed at the end. This measures repeated processing of eight configuration shapes. It cannot establish how often unseen production syntax will be supported.

## Larger local run

On revision `d2fcb87` with Python 3.12.8 on ARM64, the following checks passed.

| Command | Observed result |
|---|---|
| `python tools/scale.py --size 10000` | All 16 independent documents retained 10,000 entries each. The parser rejected all 16 mutations of the final entry. |
| `python tools/scale_fleet.py --copies 256` | Across eight profiles, 1,920 pairs compared equal and all 128 deliberate hostname changes were detected. No unexpected results in 2,048 pairs. |

These generated inputs repeat known patterns. A deployment review still needs sanitized full configurations, expected changes beyond hostnames and device-specific capacity measurements.

## Mixed drift across all eight profiles

Run `python tools/scale_fleet.py --copies 768 --mixed` for 6,144 synthetic pairs. Every six copies of a profile include one equivalent control and five independent readback changes. The candidate and readback share a unique hostname except in the hostname case.

| Field | Readback change |
|---|---|
| Hostname | Replace the generated name |
| NTP server | Change the server address |
| Ethernet address | Change the IPv6 address and retain the prefix length |
| BGP | Change the remote AS |
| Routing | Change the export list action on IOS, both XE profiles, NX-OS, EOS and VyOS. Narrow the XR export prefix. Change the static next hop on SONiC. |

The harness checks each record in order, including its platform, comparison outcome and exact issue codes. A missed edit, an unexpected change, a reference error or a failure to parse a changed document fails the run even if the total count happens to match. Every replacement must match exactly once. The original [combined device fixtures](../fixtures/devices/) and [deterministic edits](../tools/scale_fleet.py) are checked in. The hostname-only run remains available without the flag.

Each pair has at most one injected change. These tests exercise the comparison API and leave the operational impact of a change, deployment concurrency and recovery to dedicated labs.

A local Python 3.12.8 mixed run with 768 copies per profile found all 5,120 of the injected differences, with all 1,024 clean pairs recognized. The run included 1,024 changes each to hostnames, NTP servers, IPv6 addresses and peer AS numbers, 896 export filter changes and 128 SONiC static next-hop changes.

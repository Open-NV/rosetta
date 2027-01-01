# Review EIGRP on SONiC

**Check the installed route even when the configuration and neighbors look correct.** Two minutes after we removed the second network, [two separate trials](../lab/sonic/split/eigrp/README.md#which-link-carried-the-packets) still delivered 13 of 24 packets in each direction over Ethernet4. Both routers showed the original settings and only the Ethernet0 neighbor.

On the tested virtual switch, the routing software returned `passive-interface Ethernet4` on both routers. Both still formed a neighbor relationship on Ethernet4 and installed a path through it. All the test pings in that stage succeeded. A ping alone would have missed the unwanted path.

Rosetta reads EIGRP configuration files for FRRouting (FRR) separately from the SONiC switch database. The [virtual lab](../lab/sonic/split/eigrp/README.md) started the routing processes directly. The packaged EIGRP process was disabled by default. Verify who loads the files, which services start and what survives a reboot on your own release.

[Two independent follow-up trials](../lab/sonic/split/eigrp/README.md#what-happens-after-withdrawal) found the extra path after removing a network with and without a passive setting. Removing the entire EIGRP process interrupted routing and the daemons exited abnormally. Keep production deployment blocked for this case.

## Convert a Cisco configuration

The [classic Cisco IOS example](../lab/sonic/split/eigrp/red-ios.cfg) selects one loopback address and the Ethernet link to a partner.

```text
router eigrp 100
 eigrp router-id 192.0.2.1
 network 192.0.2.1 0.0.0.0
 network 203.0.113.0 0.0.0.3
 no auto-summary
!
```

From a checkout with Rosetta installed, try the following commands. No device is contacted.

```sh
rosetta cisco-eigrp-to-frr ios lab/sonic/split/eigrp/red-ios.cfg > partner.cfg
rosetta parse-sonic-frr-eigrp partner.cfg > partner.json
rosetta translate-sonic-frr-eigrp partner.json > restored.cfg
rosetta frr-eigrp-to-cisco iosxe restored.cfg
```

The first command converts the wildcard masks to prefixes. The two selectors still cover exactly the same addresses.

```text
router eigrp 100
 eigrp router-id 192.0.2.1
 network 192.0.2.1/32
 network 203.0.113.0/30
!
```

The JSON file records the EIGRP process and both selectors.

```json
{
  "opennv-sonic-frr-eigrp:eigrp": {
    "autonomous-system": 100,
    "router-id": "192.0.2.1",
    "network": ["192.0.2.1/32", "203.0.113.0/30"]
  }
}
```

The reverse conversion writes a numbered process with `no auto-summary`. The two conversion commands accept classic IOS and autonomous IOS XE only. They require one IPv4 process, an explicit router ID and disjoint, aligned network selectors with explicit contiguous masks. They reject a catch-all selector, implicit masks, automatic summarization and settings outside this subset. A passive port can still advertise a connected network. Dropping that network from the configuration could change what an upstream router learns, so Rosetta refuses this conversion.

Cisco documents [classic EIGRP](https://www.cisco.com/en/US/docs/ios-xml/ios/iproute_eigrp/configuration/15-1s/config-eigrp.html) and [IOS XE network selectors](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_ire-enhanced-igrp.html). The [FRR guide](https://docs.frrouting.org/en/latest/eigrpd.html) describes interface selection and passive mode. The [FRR 10.7.1 command definitions](https://github.com/FRRouting/frr/blob/frr-10.7.1/eigrpd/eigrp_cli.c) and [YANG module](https://github.com/FRRouting/frr/blob/frr-10.7.1/yang/frr-eigrpd.yang) provide version-specific syntax and ranges.

## Preserve path limits and variance

For classic IOS and standalone IOS XE, both conversion directions preserve
`maximum-paths` and `variance` when present. An omitted setting stays omitted.
For example, the [IOS XE two-link configuration](../examples/eigrp/iosxe-variance.cfg)
allows up to two paths and sets the variance multiplier to two.

```sh
rosetta cisco-eigrp-to-frr iosxe examples/eigrp/iosxe-variance.cfg > paths.cfg
rosetta frr-eigrp-to-cisco ios paths.cfg
```

The first command produces this FRR file.

```text
router eigrp 100
 eigrp router-id 192.0.2.2
 variance 2
 maximum-paths 2
 network 192.0.2.2/32
 network 203.0.113.0/30
 network 203.0.113.4/30
!
```

The [one-path IOS example](../examples/eigrp/ios-limit.cfg) leaves variance
unspecified. A limit of one does not choose a preferred port. Variance
can admit additional feasible paths based on their metrics.
[The Cisco command guide](https://www.cisco.com/c/en/us/td/docs/ios/iproute_eigrp/command/reference/ire_book/ire_s1.html)
explains eligibility. Rosetta accepts 1–32 paths and variance 1–128 in this
conversion, following the shared model and the [FRR command definitions](https://github.com/FRRouting/frr/blob/frr-10.7.1/eigrpd/eigrp_cli.c).
Check the supported limits and defaults for the target hardware and release.

## Check a saved neighbor table

Collect the complete IPv4 table from `show ip eigrp neighbor` and the matching process and related interface sections from `show running-config`. Save them privately as `peers.txt` and `running.cfg`. Use one default-VRF process in the FRR 10.7.1 format. List every peer that should be present, repeating `--expect-neighbor` as needed.

```sh
rosetta check-sonic-frr-eigrp partner.cfg --running running.cfg --neighbors peers.txt --expect-neighbor Ethernet0=203.0.113.2
```

Exit status 1 flags changed settings, unexpected or missing neighbors, or a neighbor on a port requested as passive. Exit status 2 means Rosetta could not read or validate the inputs. A match only compares supplied files. It cannot prove which routes carry traffic. Inspect the routes in the switch and check what happens when each link fails. The command prints counts and issue names. It never prints the raw files or peer addresses.

## Check the installed route too

A neighbor can disappear while its next hop remains installed. For a single destination, save the complete output of `ip -4 -j route show exact 192.0.2.2/32` from the corresponding routing environment in `route.json`. Then include both route options.

```sh
rosetta check-sonic-frr-eigrp partner.cfg --running running.cfg --neighbors peers.txt --expect-neighbor Ethernet0=203.0.113.2 --prefix 192.0.2.2/32 --routes route.json
```

Rosetta checks every gateway and interface in that Linux route against both the neighbor table and your allowed peers. An empty result, an unexpected path or a path with no neighbor fails the check. The route must be an IPv4 EIGRP route in the main table. An omitted route file leaves `installed_paths` null. An allowed neighbor need not be a selected path for every destination.

### Compare FRR and Linux before accepting a rollback

Save the output of `show ip route 192.0.2.2/32 json` in FRR and
`ip -4 -j route show exact 192.0.2.2/32` in the matching Linux network
namespace. Take both readings during the same stable interval. Use
`--frr-route` alongside `--prefix` and `--routes` to check the FRR selection
against the kernel. For a saved lab example, run this from the checkout.

```sh
sample=fixtures/captures/sonic/split/eigrp-recovery/removed
rosetta check-sonic-frr-eigrp lab/sonic/split/eigrp/red-frr.cfg \
  --running "$sample/running.cfg" --neighbors "$sample/neighbors.txt" \
  --expect-neighbor Ethernet0=203.0.113.2 --prefix 192.0.2.2/32 \
  --routes "$sample/kernel.json" --frr-route "$sample/frr.json"
```

In this example both tables agree. Both still include a path through a port
that has lost its neighbor. The check exits with status 1 and reports
`path-without-neighbor` and `unexpected-installed-path`. A path present only
in Linux produces `frr-path-missing`. A path present only in FRR produces
`frr-unexpected-path`. An incomplete or ambiguous file causes an input error.
No addresses or port names appear in the summary.

The comparison covers the default IPv4 table and one EIGRP destination.
It cannot tell which link a packet used. For that, see the [paired Ethernet
tests](../lab/sonic/split/eigrp/README.md#what-happens-after-withdrawal).

### Check path limits during a change

A matching configuration and a successful ping can still hide a route through
the wrong port. With route files supplied, Rosetta reports `maximum-paths-exceeded`
if either table lists more installed paths than an explicit intended or running
limit. A limit is a ceiling. Rosetta does not require every eligible peer to
be used.

The [FRR 10.7.1 status bits](https://github.com/FRRouting/frr/blob/frr-10.7.1/lib/nexthop.h)
identify active and installed paths. Some replies omit a false value. Rosetta
checks the flags and all three next-hop totals before interpreting that form.

| Finding | What to investigate |
|---|---|
| `frr-inactive-installed-path` | FRR marks a path as installed even though it is inactive. Check what Linux actually installed. |
| `frr-invalid-next-hop` | A reported next hop is in 0.0.0.0/8. Check the route and interface state before using it. |
| `frr-direct-next-hop` | FRR lists a port without a gateway. Rosetta counts a Linux multipath entry without a gateway only when FRR explicitly confirms the direct path. It cannot match a numbered neighbor. |

Replay the [two-link experiments](../lab/sonic/split/eigrp/README.md#does-the-order-of-changes-matter)
from the checkout with `python -m lab.sonic.split.eigrp.withdraw_review`.
The command needs no switch or Docker guest. It returns 1 for the recorded
mismatches, including problems seen only during an intermediate step.

## Other FRR settings

The [30 examples](../fixtures/supplements/sonic-frr-eigrp.json) also cover a named VRF, specific and default passive settings, variance, maximum paths, redistribution with or without a metric, route filters, interface timers, delay, bandwidth and summary addresses. Check referenced filters separately. Interface sections currently require the default VRF. The file reader preserves these settings for review even when conversion to another system would be unsafe.

Use `python -m tools.replay_snippets --feature EIGRP` to replay the saved cases offline. A syntax check alone cannot establish that a running service will accept the changes. Please [contribute a sanitized example](../CONTRIBUTING.md#share-a-production-example) if your release behaves differently.

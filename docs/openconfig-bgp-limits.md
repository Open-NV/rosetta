# Keep a BGP route limit when moving a neighbor

An inbound prefix limit controls how many routes a neighbor can send before
the router takes action. Rosetta keeps the limit with the neighbor and the
address family it protects. A peer using IPv4 transport can carry both
IPv4 and IPv6 routes with independent limits.

## Try the conversion offline

The [IOS XE example](../examples/iosxe-bgp-limits.cfg) uses a limit of **one**
for each of two lab sessions. A second distinct route can close the session.
Keep this example off production routers.

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-bgp-limits.cfg --openconfig > limits.json
.venv/bin/rosetta translate vyos limits.json --openconfig > limits.set
.venv/bin/rosetta parse vyos limits.set --openconfig > checked.json
diff -u limits.json checked.json
```

Compare the [full OpenConfig JSON](../examples/iosxe-bgp-limits.json)
and [VyOS commands](../examples/vyos-bgp-limits.set). The diff should be empty.

## What the numbers mean

Consider this IOS XE line under an explicitly activated IPv4 address family.

```text
neighbor 192.0.2.102 maximum-prefix 200 87 restart 5
```

The [OpenConfig model](../ntc_rosetta/yang/openconfig/release/models/bgp/openconfig-bgp-common-multiprotocol.yang)
records a warning at 87 percent of 200 prefixes and a restart after five minutes.
Under the neighbor's IPv4 unicast family, the `prefix-limit` object contains

```json
{
  "config": {
    "max-prefixes": 200,
    "warning-threshold-pct": 87,
    "restart-timer": "300.0"
  }
}
```

The timer uses seconds. A value of 91 seconds cannot be converted to a whole
number of minutes. Rosetta stops in that case. The separate IOS XR neighbor
restart timer has a different scope and remains outside this conversion.

| Target | Inbound limit | Warning percentage | Log only | Restart setting |
|---|---|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-m1.html) and [standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-max-prefix.html) | Yes | Yes | Yes | Minutes |
| [SD-WAN managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) | Yes | Yes | No | Minutes. Check Manager delivery separately. |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_m_cmds.pdf#page=140) | Up to 300,000 in this profile | Yes | Yes | Minutes |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) | Yes | Yes | Yes | Minutes under the neighbor family |
| [SONiC](sonic-prefix-limits.md) | Yes | Yes | Yes | Seconds, 1 through 65,535 |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) | Yes | No | No | No |
| [EOS](bgp-prefix-limits.md) | Session-level settings stay in the native model | — | — | — |

These are conversion capabilities for explicitly enabled unicast families in the
default routing table and in [named NX-OS routing tables](nxos-bgp-vrf.md).
Review platform limits, memory and routing policy before
choosing a value. OpenNV aligned the identity prefix in the bundled
BGP model to recognize the module-qualified identities in OpenConfig JSON.

- A warning percentage controls early notification. `prevent-teardown: true`
  means log only. It cannot be combined with a restart timer.
- An explicit `false` on SONiC remains distinct from omitting the database field.
  Rosetta stops on targets that cannot preserve that distinction.
- Discarding excess routes, limiting outbound announcements and counting all
  routes on a session have different effects. Rosetta rejects these cases in
  this conversion. Use the [native examples](bgp-prefix-limits.md) to review them.
- [Import and export filters](openconfig-bgp-filters.md) can accompany the limit.
  The filter check evaluates each route independently. Verify the number of
  routes the target actually counts when a filter rejects some of them.

## Check both the filters and the limit

In the [filtered example](../examples/iosxe-bgp-limits-filtered.cfg), the
import policy allows two distinct routes per session. The limit is one.
Both routes can pass their individual policy checks and still exceed
the limit together. On VyOS, also check the [requirement for explicit eBGP filters](vyos-bgp-policy.md#when-a-session-is-up-but-no-routes-arrive).

```sh
.venv/bin/rosetta check-bgp-filters iosxe examples/iosxe-bgp-limits-filtered.cfg --routes examples/bgp-limits-routes.json
.venv/bin/rosetta check-bgp-filters vyos examples/vyos-bgp-limits-filtered.set --routes examples/bgp-limits-routes.json
```

Both reports show ten matching policy decisions and
`prefix-limits-not-evaluated` equal to two. See the [VyOS guest trials](../lab/vyos/bgp_limits/)
for the separate test of how the router handles successive announcements.

## Evidence

[Offline tests](../tests/opennv/test_openconfig_bgp_limits.py) compare the
converted settings across the seven supported profiles. They also replay
[twelve saved SONiC database examples](sonic-prefix-limits.md), including
explicit booleans and restart intervals of one second and 65,535 seconds.
These captures establish database storage only.

In the [second VyOS trial](../lab/vyos/bgp_limits/), both sessions accepted
one route and kept it when the same announcement was repeated. Sending a
second distinct route closed that session. IPv6 stayed up when IPv4 went
over its limit. In the [unfiltered follow-up](../lab/vyos/bgp_limits/README.md#why-the-unfiltered-test-lost-both-routes),
both routes stayed installed when the test peer tolerated receiving those
prefixes back. The original peer would close both sessions on such an update.

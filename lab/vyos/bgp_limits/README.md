# Verify a one-route BGP limit on VyOS

This lab translates an [IOS XE configuration](../../../examples/iosxe-bgp-limits-filtered.cfg)
through OpenConfig to [VyOS commands](../../../examples/vyos-bgp-limits-filtered.set).
Both neighbors have a one-prefix receive limit. Use these values only in an
isolated lab. A second distinct route can shut down the session.

One signed VyOS rolling 2026.12.24-0014 guest uses a private Ethernet link
to a test peer inside the guest. Docker runs the emulator with one CPU and
3 GiB of memory. The guest has no external network connection. The test
peer opens two independent BGP sessions.

| Session | First advertisement | Second distinct advertisement |
|---|---|---|
| IPv4 | `203.0.113.0/25` | `203.0.113.128/25` |
| IPv6 | `2001:db8:110::/64` | `2001:db8:111::/64` |

## What happened

[Trial 1](../../../fixtures/captures/vyos/bgp-limits/trial-1/) used the
[six BGP commands](../../../examples/vyos-bgp-limits.set) and two Ethernet addresses.
All eight settings came back and both sessions opened. Neither initial route
appeared in the last sample of the BGP and kernel routing tables. The trial
stopped before sending a second prefix. The cause remains unconfirmed.

[Trial 2](../../../fixtures/captures/vyos/bgp-limits/trial-2/) included import
and export filters. All [32 commands](../../../fixtures/captures/vyos/bgp-limits/trial-2/readback.set)
came back. The routing software showed a limit of one on each peer.
VyOS listed the four route maps in a different order. Rosetta compares
each definition by name and checks the order of the rules inside it.
These are the [observed routes](../../../fixtures/captures/vyos/bgp-limits/trial-2/observations.json)
in both the BGP and kernel routing tables.

| Peer action | IPv4 routes | IPv6 routes | Notification |
|---|---:|---:|---|
| Connect both sessions | 0 | 0 | None |
| Announce one route each | 1 | 1 | None |
| Repeat the same routes | 1 | 1 | None |
| Add the second IPv4 route | 0 | 1 | IPv4 Cease 6/1 |
| Add the second IPv6 route | 0 | 0 | IPv6 Cease 6/1 |

The [saved events](../../../fixtures/captures/vyos/bgp-limits/trial-2/progress.txt)
show that the IPv6 path survived the IPv4 limit breach. We did not isolate
the reason for the difference between trials. [FRR can require explicit eBGP filters](https://docs.frrouting.org/en/stable-10.7/bgp.html#clicmd-bgp-ebgp-requires-policy),
so check the effective settings and routes on your target.

## What the test requires

The [VyOS guide](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)
describes inbound `maximum-prefix` as a session limit. The filtered example
explicitly permits both incoming test routes in each family. A rejected route
could otherwise make a limit appear to work.

1. Check that the router returns the translated configuration.
2. Confirm the first route in each family appears in BGP and in the kernel
   through the right Ethernet next hop. Repeat the first announcements.
3. Send a second IPv4 prefix. Require a [Cease notification with subcode 1](https://www.rfc-editor.org/rfc/rfc4486.html)
   for the maximum number of prefixes. Verify that IPv4 routes disappear
   and the IPv6 path remains.
4. Repeat on the IPv6 session. Verify that both route tables are clear.

The check concerns two independent sessions. A single shared session carrying
several address families can have a different failure scope. Packet delivery,
restart timers, warning thresholds, reboot persistence and scale require
separate tests.

## Reproduce

From the repository root with the test dependencies installed, run the
[offline checks](../../../tests/opennv/test_vyos_bgp_limits.py).

```sh
python -m pytest -q tests/opennv/test_openconfig_bgp_limits.py tests/opennv/test_vyos_limit_peer.py tests/opennv/test_vyos_bgp_limits.py
```

For a live run use the [VyOS lab setup](../commit_review/README.md#reproduction).
Stop any other network OS guest first. Use a new output directory outside the
repository. The runner checks the converted commands before boot and prompts
for the live CD console password. It removes the guest after the test.

```sh
bash lab/vyos/bgp_transit/run.sh --limits "$HOME/rosetta-vyos-bgp-limit-trial"
```

The [replay decoder](report.py) accepts the saved `progress` file contents.
It recovers the exact order and quoting from command numbers and quote
positions. Keep the original trial directory private.

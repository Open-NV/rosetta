# NAT64 prefix discovery over Ethernet

A router can advertise a NAT64 prefix in IPv6 Router Advertisement (RA)
option 38. The client can use this information to synthesize an IPv6
destination. A working path still needs a translator and a return route.
[Stateful translation on Cisco](cisco-nat64.md) and [VyOS translation pools](vyos-nat64-cgnat.md)
have independent tests. DNS64 is a separate service.

## Evidence by platform

| Profile | Configuration evidence | Where to verify |
|---|---|---|
| Arista EOS | [Seven matched configurations and one rejected command](../fixtures/captures/eos/pref64/trial-1.json) on cEOSarm 4.35.8M | Isolated SVI, then a receiving Ethernet client |
| Autonomous IOS XE | [Seven hardware examples](../fixtures/hardware/iosxe.json) for eligible Catalyst 9600 ports | Physical switch with the required SKU, release and line card |
| VyOS | [Six prefixes received in one RA](../fixtures/captures/vyos/pref64/trial-2/trial.json) on rolling 2026.12.24-0014 | Client use, prefix replacement and withdrawal remain open |
| Classic IOS, managed IOS XE, NX-OS, IOS XR, SONiC | Native option 38 configuration remains unresolved | Establish the command or schema on the exact profile first |

The [Arista release index](https://www.arista.com/en/support/toi/tag/pref64)
documents the per-interface setting. In the [EOS campaign](../lab/eos/campaign/pref64-v1.json),
each case has a separate SVI. The final case intentionally uses an unassigned
length. The CLI returned invalid input, the line was absent from readback and
the overall runner exited with status 1. Keep that result in the negative
evidence. The raw report records parser support **at capture time**. The
[offline replay](../tests/opennv/test_pref64_observations.py) independently
checks the current model against those same readbacks.

Cisco lists the command in the [Catalyst 9600 release notes](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-11/release_notes/ol-17-11-9600/whats_new_in_cisco_ios_dublin_1711x.html).
The [Catalyst 9500 notes](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-11/release_notes/ol-17-11-9500.pdf#page=14)
limit that family to High Performance models. The [DFN operating example](https://www.dfn.de/wp-content/uploads/2023/10/IPv6-Mostly_DFNBT80_v2.pdf#page=18)
illustrates the well-known prefix on Catalyst and EOS. The additional prefix
and interface combinations are assumptions to check on hardware. Neither
C8000V nor a Manager template inherits switch qualification.

## How Rosetta handles each form

The EOS and Catalyst profiles share a single `neighbor-discovery/pref64`
leaf per interface. On [two fresh EOS SVIs](../fixtures/captures/eos/pref64-multi/trial-1.json),
the guest accepted both commands and retained only the **last prefix**.
Vlan880 retained the network-specific prefix. Vlan881 retained the well-known
prefix when the order was reversed. Both coexistence checks remain recorded
as mismatches. Rosetta rejects repeated settings in the same configuration
so it cannot discard one silently. The experiment establishes the behavior
of this EOS build only. The Catalyst limit is still an offline assumption.

Compare these two independent fragments.

```text
interface Vlan870
   ipv6 nd ra pref64 64:ff9b::/96
```

```text
interface Vlan870
 ipv6 nd ra nat64-prefix 64:ff9b::/96
```

[VyOS](https://docs.vyos.io/en/rolling/configuration/service/router-advert.html)
permits several entries on the same interface. Its `router-advert/pref64-prefix`
list uses the prefix as key. An ordinary `advertised-prefix` on that interface
remains independent, even if it has the same value. In this smaller example
only the second PREF64 entry contains an explicit lifetime.

```text
set service router-advert interface eth0 interval max 600
set service router-advert interface eth0 nat64prefix 2001:db8::/32
set service router-advert interface eth0 nat64prefix 64:ff9b::/96 valid-lifetime 3600
```

The [pinned command path](../inventory/schema/search.md#match-vyos-pref64-router-advertisements)
identifies the lifetime field. Allow 4 through 65,528 seconds, at least the
maximum advertisement interval. An omitted interval has a documented maximum
of 600 seconds. The model preserves omission and checks explicit values
against that bound. [RFC 8781 section 4](https://www.rfc-editor.org/rfc/rfc8781.html#section-4)
encodes /96, /64, /56, /48, /40 and /32 in the low three bits. The wire lifetime
uses eight-second units. A configured value of 601 stays 601 and triggers a
review of the emitted option. The parser never guesses how a release rounds it.

## What the VyOS receiver saw

The [initial readback check](../fixtures/captures/vyos/pref64/trial-1/trial.json)
failed. It retained no matching command set and identified no individual
command as rejected. A bare interface parent can disappear when an address
is added. The [revised verifier](../lab/vyos/pref64/probe.py) permits that
one empty line to disappear. This explanation remains a hypothesis for
the first run.

In a fresh image the [second trial](../lab/vyos/pref64_wire/README.md)
matched all eight [candidate lines](../fixtures/captures/vyos/pref64/trial-2/candidate.set).
The [active commands](../fixtures/captures/vyos/pref64/trial-2/running-readback.set)
retain device quoting in candidate order. A second NIC on the same isolated
hub received a single valid RA with these option values.

| Prefix | Configured seconds | Received seconds |
|---|---:|---:|
| `2001:db8::/32` | implicit | 65,528 |
| `2001:db8:4000::/40` | 1,200 | 1,200 |
| `2001:db8:4800::/48` | implicit | 65,528 |
| `2001:db8:5600::/56` | 1,800 | 1,800 |
| `2001:db8:6400::/64` | implicit | 65,528 |
| `64:ff9b::/96` | 3,600 | 3,600 |

The receiver checked the source MAC, link-local IPv6 source, all-nodes
destination, hop limit, ICMPv6 checksum and option boundaries. The public
record contains validated prefix and lifetime values. The raw frame remains
unrecorded. No other network OS ran during the probe.

## Packet and translation checks

1. Verify IPv6 routing and active Ethernet adjacency. Confirm the applicable
   interface, VLAN, link-local source and RA policy.
2. On a separate receiving port, check the RA hop limit, checksum, prefix
   values, length codes and scaled lifetimes. Check ordinary prefix information
   options independently.
3. Change one prefix. Check whether the previous option is withdrawn with a
   zero lifetime or expires on the receiver. Verify that unrelated options
   survive the change.
4. Test client synthesis, DNS64 where configured, forward and return traffic,
   policy enforcement and rollback separately. Use only an isolated translator.
   A CLI match alone cannot establish any of these results.

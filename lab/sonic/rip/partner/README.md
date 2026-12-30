# Ethernet partner filters and passive interfaces

These trials check whether a change to a partner permit list changes the routes
learned and advertised by FRR 10.7.1 packaged in SONiC VS
`master.1318746-cbd805516`. In both families the candidates change **only**
the prefix selected by each of the two filters. A and B run in separate
containers. This is a comparison of two clean starts. It does not measure
convergence or route leakage during an in-service policy edit.

| Run | Allowed inbound on Ethernet0 | Allowed outbound on Ethernet0 | After inbound withdrawal |
|---|---|---|---|
| [A](partner-a.cfg) | `192.0.2.0/24`, `2001:db8:1::/64` | `198.51.100.0/24`, `2001:db8:2::/64` | [Neither learned route remained](../../../../fixtures/captures/sonic/rip/partner/partner-a.json) |
| [B](partner-b.cfg) | `198.18.0.0/24`, `2001:db8:11::/64` | `198.19.0.0/24`, `2001:db8:22::/64` | [Neither learned route remained](../../../../fixtures/captures/sonic/rip/partner/partner-b.json) |

## What was measured

1. The [guest](guest.py) starts zebra, mgmtd, ripd and ripngd directly.
   It loads the fixed candidate with `vtysh -f`. Before and after exchange it
   checks both RIP status outputs for the exact inbound and outbound bindings.
   Compare the scoped running configurations for
   [A](../../../../fixtures/captures/sonic/rip/partner/partner-a.cfg) and
   [B](../../../../fixtures/captures/sonic/rip/partner/partner-b.cfg).
   These preserve the returned statement order under each protocol. Separators
   and unrelated global statements are omitted. Each projection must parse
   to the same typed model as its input. The trial uses timers 5, 40 and 20
   seconds because default timers can disappear from running configuration.
2. A [fixed peer](peer.py) lives in another network namespace in the same
   container. The two ends of a virtual Ethernet link use 203.0.113.1 and
   203.0.113.2 in a /30 and link-local fe80::1 and fe80::2. Ethernet4 is
   passive with all four outbound networks directly connected. At baseline
   the guest must have none of the four possible partner routes.
3. The peer offers **all four** candidate inbound networks at metric 1
   approximately every 1.5 seconds for 11 seconds, using UDP 520 to
   224.0.0.9 and UDP 521 to ff02::9. The guest samples the Linux route table
   and requires exactly the selected routes with protocol rip or ripng and
   the correct peer address and interface. The peer checks received
   announcements throughout the window. Only reachable advertisements
   count toward the outbound set.
4. The same peer poisons all four offers at metric 16 for four seconds.
   The guest samples the table again, before normal expiry at 40 seconds.
   `during_withdrawal` lists reachable outbound advertisements seen in this
   shorter window. It can contain any subset of the permitted exports.
   A forbidden reachable export in either window fails the trial. Route
   table samples cannot exclude a transient installation between samples.

Reviewed references include [FRR RIP](https://docs.frrouting.org/en/latest/ripd.html),
[FRR RIPng](https://docs.frrouting.org/en/latest/ripngd.html),
[FRR prefix lists](https://docs.frrouting.org/en/latest/filter.html),
[RFC 2453](https://www.rfc-editor.org/rfc/rfc2453.html) and
[RFC 2080](https://www.rfc-editor.org/rfc/rfc2080.html).
The peer implements only this fixed exchange. It is not an independent
router implementation or a general protocol conformance test.

## Asymmetric filters and passive peer links

Five additional [recorded trials](../../../../fixtures/captures/sonic/rip/partner/provenance.json)
used the same image and a fresh, isolated guest for each configuration.
The crossover cases explicitly deny one candidate before permitting its
alternative. The import and export choices differ in both families.
The passive cases keep A's filters and change only the family or families
where Ethernet0 is passive. Ethernet4 stays passive throughout.

| Candidate | Learned from peer | Reachable routes observed by peer | Result |
| --- | --- | --- | --- |
| [Cross A](partner-cross-a.cfg) | 192.0.2.0/24 and 2001:db8:11::/64 | 198.19.0.0/24 and 2001:db8:2::/64 | [Matched](../../../../fixtures/captures/sonic/rip/partner/partner-cross-a.json) |
| [Cross B](partner-cross-b.cfg) | 198.18.0.0/24 and 2001:db8:1::/64 | 198.51.100.0/24 and 2001:db8:22::/64 | [Matched](../../../../fixtures/captures/sonic/rip/partner/partner-cross-b.json) |
| [IPv4 passive](partner-passive4.cfg) | 192.0.2.0/24 and 2001:db8:1::/64 | 2001:db8:2::/64 | [Matched](../../../../fixtures/captures/sonic/rip/partner/partner-passive4.json) |
| [IPv6 passive](partner-passive6.cfg) | 192.0.2.0/24 and 2001:db8:1::/64 | 198.51.100.0/24 | [Matched](../../../../fixtures/captures/sonic/rip/partner/partner-passive6.json) |
| [Both passive](partner-passive-both.cfg) | 192.0.2.0/24 and 2001:db8:1::/64 | Neither test prefix | [Matched](../../../../fixtures/captures/sonic/rip/partner/partner-passive-both.json) |

All five started and ended with no routes from the offered set. The peer
sent metric 16 to withdraw them. The packet observations count reachable
prefixes during an 11-second announcement window and check for unexpected
exports for four more seconds during withdrawal. They cannot establish
that a passive interface never sends any packet. No explicit unicast
neighbor was configured. FRR documents passive behavior for
[RIPv2](https://docs.frrouting.org/en/latest/ripd.html) and
[RIPng](https://docs.frrouting.org/en/latest/ripngd.html).

To repeat just one case after checking the isolation requirements below,
use `python -m lab.sonic.rip.partner.run --variant passive4`. Replace
`passive4` with `passive6`, `passive-both`, `cross-a` or `cross-b`.
The default invocation still runs A and B serially.

## Reproduce

Offline replay requires no container or device.

```sh
python -m pytest -q tests/opennv/test_sonic_partner_*.py
```

The [offline matrix](../../../../tests/opennv/test_sonic_partner_matrix.py)
varies the selected prefix and permit or deny action independently in all
four lists. It combines these choices with four interface forms, explicit
or omitted timers and both protocol section orders. Each of the 4,096
models must survive rendering and CRLF input. Each must reject an unknown
command and a missing prefix list. The two real captures are each checked
against every generated input. Exactly four projections should match,
allowing either section order for the two original inputs. The generated
variants have no additional device acceptance or reachability evidence.

For live replay use a dedicated Docker lab with the [pinned VS image](../../)
loaded locally. Review the [launcher](run.py) first. It uses root in the
guest and adds Linux capabilities including SYS_ADMIN for the private network
namespace and packaged zebra, plus NET_ADMIN, NET_RAW, NET_BIND_SERVICE,
SETUID, SETGID, KILL and CHOWN. Use an isolated lab host that permits this
configuration. Do not relax the checks on a shared or production host.

With the lab slot free, from the repository root run the following command.

```sh
python -m lab.sonic.rip.partner.run
```

The launcher checks the image ID and four input hashes across the two runs.
Each guest has no external network, no host bind mounts or published ports,
a read-only root, three memory filesystems, 42 processes at most, half a CPU
and 512 MiB of memory. The launcher checks an immutable ID and a unique label
before cleanup. Failure stops the sequence. An interrupted Docker service
can require manual inspection of the lab slot. The launcher prints the
private output directory under `ROSETTA_CACHE_DIR` or the default user cache.
Only fixed scoped lines and allowlisted observations enter a passing report.
The archive digest is provenance from the pinned image manifest.

## Scope

The packaged daemon file has both RIP services disabled. This test bypasses
normal startup, leaves that file unchanged and never writes CONFIG_DB.
Native SONiC enablement, service ownership, persistence, hardware programming,
traffic forwarding, authenticated exchanges and interoperability with a
partner's actual equipment still require separate evidence. The
[earlier dry run](../) remains a distinct syntax test.

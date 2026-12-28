# Ethernet link failure and recovery with packaged FRR

This experiment exercises the OSPFv3 and IS-IS daemons shipped in SONiC VS
`master.1318746-cbd805516`. It tests two endpoints of the same FRR 10.7.1
build in one container. Each protocol gets a fresh container. They run
one after the other. The earlier [syntax-only probe](../) remains
independent.

| Protocol | Inputs | Scoped running configurations | Measured results |
|---|---|---|---|
| OSPFv3 | [Red](ospf6-red.cfg) and [blue](ospf6-blue.cfg) | [Red](../../../../fixtures/captures/sonic/split/interior/ospf6-red.cfg) and [blue](../../../../fixtures/captures/sonic/split/interior/ospf6-blue.cfg) | [One Full adjacency observed from both ends, two IPv6 host routes, 12 echo replies](../../../../fixtures/captures/sonic/split/interior/ospf6.json) |
| IS-IS | [Red](isis-red.cfg) and [blue](isis-blue.cfg) | [Red](../../../../fixtures/captures/sonic/split/interior/isis-red.cfg) and [blue](../../../../fixtures/captures/sonic/split/interior/isis-blue.cfg) | [One level 2 adjacency, four host routes, 24 echo replies](../../../../fixtures/captures/sonic/split/interior/isis.json) |

## Topology

| Property | Red | Blue |
|---|---|---|
| Routing processes | zebra, mgmtd and one protocol daemon | Same three processes in a second network namespace |
| Ethernet0 | 203.0.113.1/30, 2001:db8:100::1/64, fe80::1/64 | 203.0.113.2/30, 2001:db8:100::2/64, fe80::2/64 |
| Passive Loopback0 | 192.0.2.1/32, 2001:db8:1::1/128 | 192.0.2.2/32, 2001:db8:2::1/128 |
| OSPFv3 router ID | 192.0.2.1 | 192.0.2.2 |
| IS-IS system ID | 0000.0000.0001 | 0000.0000.0002 |

The [guest](guest.py) creates a virtual Ethernet pair and a dummy loopback
interface per endpoint. The red and blue FRR pathspaces use different
sockets and PID files. The second network namespace provides a separate
Linux route table. The daemon startup flags for both protocols are off
in this image. The guest starts the processes directly and selects each
endpoint's socket directory when loading the fixed candidate with
`vtysh -f`. Startup files remain unchanged.

## Pass conditions

1. Check the packaged versions, limits, namespace separation and absence
   of existing learned routes. Compare the scoped running configuration on
   each side with the reviewed input. The one permitted expansion is
   described below.
2. Require OSPFv3 Full with the other router ID on a point-to-point link
   or a single IS-IS Up level 2 neighbor on Ethernet0. Check each remote
   loopback in both zebra and Linux. Require a selected, installed host
   route, metric 40, administrative distance 110 for OSPFv3 or 115 for
   IS-IS, and the expected active next hop on Ethernet0. Linux reports
   the OSPFv3 route origin as `ospf`, while zebra uses `ospf6`.
3. From each loopback send three echo requests per tested family with a
   1,400-byte payload. All three must receive replies. OSPFv3 tests IPv6.
   IS-IS tests IPv4 and IPv6. Check route and neighbor state again.
4. Disable red Ethernet0. Both endpoints must lose their established
   neighbor and the remote host routes. Each Linux route lookup must report
   network unreachable. No echo counts are inferred from this lookup.
5. Restore the port and reapply the two missing IPv6 addresses on red.
   Require the same neighbor, route, echo and scoped readback checks as at
   baseline. No routing candidate is reloaded.

The runner polls for up to 26 seconds per establishment phase and 13 seconds
for withdrawal. These are test deadlines. It samples the state and cannot
measure convergence time, exclude brief transients or prove uninterrupted
traffic. The JSON checks assume this release's output and empty private
routing tables. The guests do not test third-party interoperability,
SONiC service ownership, CONFIG_DB integration, persistence, transit
forwarding, path MTU discovery, line rate or ASIC behavior.

## What earlier attempts exposed

The [observations](../../../../fixtures/captures/sonic/split/interior/exploration.json)
record the rejected metric order and incomplete trials. The parser and
[case set](cases.json) now distinguish `isis metric level-2 30` from the
rejected trailing level. A level 2 metric alone also produced the running
line `isis metric level-1 10`. Both are explicit in the final candidates.

An earlier IS-IS neighbor reached Up while its remote loopbacks were still
absent. The final trial uses an explicit two-second LSP generation interval
and waits for route installation. This does not establish the cause of the
earlier delay. The single `lsp-gen-interval 2` statement came back as
`lsp-timers gen-interval 2 refresh-interval 900 max-lifetime 1200`.
The parser preserves the distinction. Only the pinned lab check allows this
exact expansion. The first OSPFv3 link restoration missed both IPv6
addresses. Recovery here includes manual readdressing inside the guest.

## Reproduce

Offline tests need no Docker service.

```sh
python -m pytest -q tests/opennv/test_frr_interior.py tests/opennv/test_sonic_interior_*.py
```

The [generated matrix](../../../../tests/opennv/test_sonic_interior_matrix.py)
checks 144 OSPFv3 and 576 IS-IS configurations, including CRLF input.
The [packaged CLI report](../../../../fixtures/captures/sonic/split/interior/syntax.json)
covers 19 accepted and nine rejected fragments. Only the four fixed
endpoint files in the table above were used in the successful live pair
experiments.

For a live replay on a dedicated Docker lab host, load the
[pinned image](../../) locally and review the [launcher](run.py) and
[container checks](../../frr_lab.py). From the repository root run

```sh
python -m lab.sonic.split.interior.run
```

The initial syntax guest runs without capabilities. Each routing guest
starts as root inside an isolated container with SYS_ADMIN for namespace
operations and zebra, NET_ADMIN, NET_RAW, NET_BIND_SERVICE, CHOWN, KILL,
SETUID and SETGID. The launch requires a read-only root, no host mounts,
no external network, no published ports, temporary memory filesystems,
a 42-process limit, half a CPU and 512 MiB of memory. Each guest must be
removed by immutable ID and owner label before the next starts. Failure
stops the sequence. Inspect the lab slot after an interrupted Docker
service. Successful reports and scoped configurations go to a new
directory under `ROSETTA_CACHE_DIR` or the private user cache.

## References

- [FRR network namespaces and pathspaces](https://docs.frrouting.org/en/stable-10.3/setup.html#network-namespaces)
- [OSPFv3 commands and counters](https://docs.frrouting.org/en/latest/ospf6d.html) and [RFC 5340](https://www.rfc-editor.org/rfc/rfc5340.html)
- [IS-IS circuit, timer and topology commands](https://docs.frrouting.org/en/latest/isisd.html), [integrated IS-IS](https://www.rfc-editor.org/rfc/rfc1195.html) and [IPv6 reachability](https://www.rfc-editor.org/rfc/rfc5308.html)
- [Zebra route display](https://docs.frrouting.org/en/stable-10.3/zebra.html#zebra-terminal-mode-commands)

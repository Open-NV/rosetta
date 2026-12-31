# Can a passive RIP port still learn routes?

**Yes.** The [earlier partner trials](../partner/README.md#asymmetric-filters-and-passive-peer-links) learned the permitted routes even on a passive Ethernet port. We changed the inbound prefix list on that port and ran four more trials with FRR 10.7.1 from SONiC VS `master.1318746-cbd805516`.

| Configuration | Routes the switch learned | Routes the peer saw advertised |
|---|---|---|
| [Block IPv4 on the passive port](ipv4.cfg) | [Only 2001:db8:1::/64](../../../../fixtures/captures/sonic/rip/guard/ipv4.json) | 2001:db8:2::/64 |
| [Block IPv6 on the passive port](ipv6.cfg) | [Only 192.0.2.0/24](../../../../fixtures/captures/sonic/rip/guard/ipv6.json) | 198.51.100.0/24 |
| [Block both families on the passive port](both.cfg) | [None of the four offered routes](../../../../fixtures/captures/sonic/rip/guard/both.json) | None of the test networks |
| [Use prefix length ranges on an active port](range.cfg) | [192.0.2.0/24 and 2001:db8:1::/64](../../../../fixtures/captures/sonic/rip/guard/range.json) | 198.51.100.0/24 and 2001:db8:2::/64 |

The peer offered two prefixes per family over Ethernet0. Each trial used a fresh guest and the [same peer and timing](../partner/README.md#what-was-measured). In every trial the selected running configuration and filter bindings matched before and after exchange. No offered routes remained in the sampled route tables after withdrawal. These samples cannot exclude transient changes between measurements.

The [FRR RIP manual](https://docs.frrouting.org/en/latest/ripd.html) describes how passive ports handle incoming updates. Our [IPv4 and IPv6 prefix lists](https://docs.frrouting.org/en/latest/filter.html) used `deny 0.0.0.0/0 le 32` and `deny ::/0 le 128` respectively. We checked outbound advertisements from both RIP processes, including [RIPng](https://docs.frrouting.org/en/latest/ripngd.html). Defaults may vary by release and distribution. Check the actual interface status on your system.

## Repeat the checks

Replay the [recorded results](../../../../fixtures/captures/sonic/rip/guard/provenance.json) without starting a network OS.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_rip_guard.py
```

For a live run, first stop any other network OS guest and check the [SONiC lab prerequisites](../../README.md). The [runner](run.py) uses the existing pinned image, limits each guest to half a CPU and 512 MiB of memory, and removes it before starting the next one. Use `--variant ipv4` for just the first case.

```sh
cache=$(mktemp -d)
ROSETTA_CACHE_DIR="$cache" .venv/bin/python -m lab.sonic.rip.guard.run
```

These are isolated tests of the packaged routing processes. The image had both RIP processes disabled by default. We started them directly and bypassed CONFIG_DB. We did not test normal service startup, persistence, packet forwarding or physical switch ports. The [offline partner comparison](../../../../docs/ethernet-wan.md#sonic-with-a-separate-frr-file) checks a separate example with a passive LAN and an active handoff.

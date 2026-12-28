# VyOS passive RIP receive filters

Run `bash lab/vyos/run.sh rip-guard` from the checkout with the [verified rolling ISO](../README.md). Use one guest and leave the other network OS runners stopped. This fixed test uses three separate QEMU Ethernet hubs inside one guest. There is no uplink to the host network.

| Router port | Peer in guest namespace | Role |
|---|---|---|
| eth0 | eth1 | The [partner trial](../rip/README.md) exercises import, export and withdrawal. |
| eth2 | eth4 | Local 198.51.100.0/24. The synthetic sender announces 198.18.10.0/24. |
| eth3 | eth5 | Local 198.19.0.0/24. The synthetic sender announces 198.18.11.0/24. |

[VyOS](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html) provides per-interface prefix list bindings. [FRR passive mode](https://docs.frrouting.org/en/latest/ripd.html) still processes received packets. The guest first commits and checks the [original 25 statements](../rip/candidate.set). It must select both synthetic LAN prefixes through their respective senders, then remove both after metric 16 withdrawals. This establishes that each sender can reach its corresponding RIP receiver.

The second commit adds five statements. One prefix list denies all IPv4 prefix lengths, and both passive ports apply it on import. The runner compares the [full 30-line candidate](candidate.set) with the original boot baseline and [committed readback](../../../fixtures/captures/vyos/rip-guard/running-readback.set). It repeats the two announcements four times, takes three route-selection samples after each pair and checks withdrawal. It then runs the independent partner exchange on eth0 to check allowed and denied imports, advertised routes and recovery after withdrawal. The [probe](probe.py) deletes each guest namespace.

The [2026.12.24-0014 rolling result](../../../fixtures/captures/vyos/rip-guard/trial.json) passed both positive controls. Neither LAN prefix appeared in any of the twelve guarded samples per port. The permitted partner exchange passed. The [paired example](../../../docs/examples/extranet-vyos/) uses the same guards with a different transit address and a 30-second update interval to match its Cisco peer. The isolated guest used a 10-second update interval. Recheck the actual release, both endpoints, authentication, traffic and failure recovery before deployment. Sampling leaves changes between observations unmeasured.

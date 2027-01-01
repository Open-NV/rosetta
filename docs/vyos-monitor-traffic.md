# Check a VyOS packet capture

Use Rosetta to review a `monitor traffic` command before anyone starts a
capture. Rosetta reads files locally. It never starts a capture or saves this
temporary operation as router configuration.

## Try it offline

```sh
work=$(mktemp -d)
echo "monitor traffic interface eth2.100 filter 'udp and dst host 192.0.2.53 and dst port 53'" > "$work/monitor.txt"
echo "set interfaces ethernet eth2 vif 100 description 'TRANSIT'" > "$work/router.set"

rosetta parse-vyos-monitor-traffic "$work/monitor.txt" > "$work/monitor.json"
rosetta translate-vyos-monitor-traffic "$work/monitor.json"
rosetta audit-operation monitor-traffic vyos "$work/monitor.txt" --config "$work/router.set"
```

The second command prints the original capture command. The audit reports
`configured` because the saved configuration declares VLAN 100 on eth2.
It checks the parent Ethernet port and both levels of stacked VLANs for a
disable setting. It cannot tell if the link is up. Without `--config` the
interface is `not-checked`. Deployment stays blocked. Review authorization,
the stop condition and any file retention before running a capture.

The [VyOS monitoring guide](https://docs.vyos.io/en/rolling/troubleshooting/monitoring.html)
describes interface, filter and file options. Rosetta accepts Ethernet names
such as `eth0`, `eth2.100` and `eth3.210.12`. The optional
[packet filter](https://man7.org/linux/man-pages/man7/pcap-filter.7.html)
matches a single IPv4 or IPv6 host with `icmp`, `icmp6`, `tcp` or `udp`.
TCP and UDP filters can include a port. Each host or port can match a source,
a destination or either. An omitted filter triggers an extra warning.
A save path must be a simple filename ending in `.pcap` under `/tmp`.

## What ran in the lab

A VyOS rolling 2026.12.24-0014 guest sent three IPv4 and two IPv6 echo
requests over an isolated Ethernet link during each test. All received
replies. The guest reported zero drops in all four tests.

| Filter on eth0 | Output | Expected traffic | Packets counted |
| --- | --- | --- | ---: |
| `icmp and src host 192.0.2.10` | Screen | IPv4 requests | 3 |
| `icmp6 and dst host 2001:db8:1::20` | Screen | IPv6 replies | 2 |
| `icmp and dst host 192.0.2.10` | File | IPv4 replies | 3 |
| `icmp6 and src host 2001:db8:1::20` | File | IPv6 requests | 2 |

The screen tests checked counts only. For both files, the guest checked the
addresses and confirmed zero packets in the reverse direction, then deleted
the files. The [saved results](../fixtures/captures/vyos/packet-directions/trial-1/provenance.json)
contain only counts and test metadata. The [earlier IPv4 test](../fixtures/captures/vyos/packet-monitor/trial-1/provenance.json)
counted traffic in both directions for two peers, with six and four packets
respectively on screen and in files.

Replay the [four original](../fixtures/supplements/vyos-monitor-traffic.json)
and [20 additional examples](../fixtures/supplements/vyos-monitor-ethernet.json)
with `python -m tools.replay_snippets --platform vyos --feature 'Packet capture'`.
The tagged Ethernet, TCP, UDP and unfiltered examples have offline tests only.

To repeat the directional test in the [isolated lab](../lab/README.md#parallel-lab-batches),
run `python -m lab.batch --vyos packet-directions`. The guest runs only the
four fixed tests above. It never receives the user's command or configuration.

## Earlier startup checks

In [trial 2](../fixtures/captures/vyos/commit-review/trial-2/observations.json),
the interface had no external peer. VyOS reported listening and then zero
packets on interruption. This establishes CLI acceptance and clean stop only.
A [separate access guest](../fixtures/captures/vyos/commit-review/trial-3/observations.json)
returned the same listener and zero-packet result for 198.51.100.20.
The [first trial](../fixtures/captures/vyos/commit-review/trial-1/observations.json)
lost the console before monitor completion. See the [isolation and replay
notes](../lab/vyos/commit_review/README.md) for the QEMU change.

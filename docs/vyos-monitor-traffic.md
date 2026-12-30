# VyOS monitor traffic operational supplement

This supplement models a narrow subset of the VyOS Linux `monitor traffic`
operational command. It does not describe persistent VyOS configuration and
does not change the primary VyOS inventory. The [rolling monitoring manual](https://docs.vyos.io/en/rolling/troubleshooting/monitoring.html)
documents interface selection, filter and save completions, and Ctrl-C to stop
the foreground capture. The [isolated traffic trial](../fixtures/captures/vyos/packet-monitor/trial-1/provenance.json)
tested both foreground and save commands on the signed VyOS rolling live image
2026.12.24-0014.

The [four fixture cases](../fixtures/supplements/vyos-monitor-traffic.json)
model foreground output and saving to one fixed temporary file. Both forms
select only `eth0` and ICMP involving one of two RFC 5737 documentation peer
addresses. The offline model rejects other interfaces, protocols, peers,
paths, extra commands, shell metacharacters and multiple lines. Its filter is
a small tcpdump-style expression subset and not a general filter parser.

The adapter and YANG module provide strict parse, validate and render round
trips for the fixture. They do not execute commands. A foreground capture can
continue until interrupted, and the manual does not establish a native packet
count or duration limit. Saving does not establish rotation or remote export.
The documentation also does not establish a direction selector. A model of
this procedure cannot prove that a particular image accepts the exact filter
syntax or path.

## Offline CLI examples

Write one allowlisted line to a text file, then parse the file into the
supplemental YANG-shaped model.

```text
monitor traffic interface eth0 filter 'icmp and host 192.0.2.10'
```

```sh
rosetta parse-vyos-monitor-traffic procedure.txt
```

The save form has one fixed path and the same narrow filter.

```text
monitor traffic interface eth0 save /tmp/rosetta-vyos-capture.pcap filter 'icmp and host 192.0.2.10'
```

Save the parser's JSON output as `procedure.json` and pass it to
`rosetta translate-vyos-monitor-traffic procedure.json` to render the
canonical operational command. Both CLI actions only read and print text.
They do not invoke VyOS, tcpdump or a shell command.

## Test with synthetic traffic

From the repository root, run `sh lab/vyos/run.sh packet-monitor` with the
[isolated VyOS lab](../lab/vyos/README.md). Use a disposable guest. The
[probe](../lab/vyos/packet_monitor/probe.py) sends three pings from 192.0.2.10
and two from 198.51.100.20 during each of the four commands. Every ping
receives a reply. Each filter should count only its own requests and replies.

| Filter peer | Foreground count | File count | Kernel drops in either run |
| --- | ---: | ---: | ---: |
| 192.0.2.10 | 6 | 6 | 0 |
| 198.51.100.20 | 4 | 4 | 0 |

The foreground test checks counts only. For the saved files, the guest
also checks both endpoint addresses and the number of packets in each
direction. It deletes each temporary capture before proceeding. Only
[the counts and progress markers](../fixtures/captures/vyos/packet-monitor/trial-1/progress.txt)
leave the capture step. No traffic from a real network was used.
These commands run once and do not create a saved monitoring policy.

## Earlier startup checks

In [trial 2](../fixtures/captures/vyos/commit-review/trial-2/observations.json),
the interface had no external peer. VyOS reported listening and then zero
packets on interruption. This establishes CLI acceptance and clean stop only.
A [separate access guest](../fixtures/captures/vyos/commit-review/trial-3/observations.json)
returned the same listener and zero-packet result for 198.51.100.20.
The [first trial](../fixtures/captures/vyos/commit-review/trial-1/observations.json)
lost the console before monitor completion. See the [isolation and replay
notes](../lab/vyos/commit_review/README.md) for the QEMU change.

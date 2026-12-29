# VyOS Ethernet queue disciplines

The guest is a single live ISO inside Docker with one CPU, four virtual
Ethernet interfaces, two private QEMU hubs, no host uplink and no
external peers. Each policy selects a different interface. The runner
validates the tracked candidate, verifies the ZIP digest in the guest,
and starts with no pre-existing QoS configuration. It commits each
policy in turn. The first two trials compared all QoS commands
cumulatively. The current worker checks each policy and port independently. The guest reports the root or ingress qdisc
family returned by `tc qdisc show` only after a matching readback.

[Trial 1](../../../fixtures/captures/vyos/qos/trial-1/trial.json) did
not establish a matching cumulative readback. The original CAKE RTT
was `100ms` and Fair Queue limit was `1024`. These conflict with the
[pinned CLI ranges](../../../docs/vyos-qos.md). No failure is ascribed
to an individual CLI command. The shared comparison means a missing
statement in one group can affect every following group. The original
configuration and digest remain frozen. The replay test reconstructs
the old ZIP from the same worker, the first candidate and its checksum.

[Trial 2](../../../fixtures/captures/vyos/qos/trial-2/trial.json)
changed the RTT to the integer 75 and the Fair Queue limit to 96.
Eight statements matched and the guest reported the `cake` and `sfq`
root disciplines on eth0 and eth1. The Priority Queue group still used
the lowercase `ef` spelling. Neither this group nor the subsequent
limiter group passed cumulative comparison. These observations cannot
identify a command rejection or establish a limiter failure.

[Trial 3](../../../fixtures/captures/vyos/qos/trial-3/trial.json) used the
uppercase DSCP label `EF` and checked each interface separately. All 15
statements matched. The observed disciplines were `cake`, `sfq`, `prio`
and `ingress` on eth0 through eth3 respectively. The result identifies
the selected disciplines. Rate enforcement, packet classification and
queue performance under load remain unmeasured.

Run `bash lab/vyos/run.sh qos` from the repository root with the verified
image and the lab idle. The guest returns only the expected token quoting
and the discipline names or a failure stage. Replay reconstructs those
statements from the tracked candidate and checks the worker digest.

## Ethernet matches and queue settings

Run `bash lab/vyos/run.sh qos-ethernet` separately with the lab idle.
The original `qos` worker remains available for historical replay.
The [16 commands](ethernet.set) in [trial 4](../../../fixtures/captures/vyos/qos/trial-4/trial.json)
matched the committed configuration on the signed rolling 2026.12.24-0014
image. The guest showed `prio` on eth0 with separate source MAC,
destination MAC, IPv4 EF and IPv6 CS6 selectors. It showed `cake` on
eth1 with flow isolation, NAT awareness, RTT and ACK filtering. The fair
queue on eth2 reported `sfq` with a configured queue limit of 127.
These observations cover configuration and discipline selection. They leave
classification under load, fairness, packet drops and rate accuracy open.

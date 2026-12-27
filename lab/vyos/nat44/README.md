# VyOS NAT44 software forwarding lab

Run `./lab/vyos/run.sh nat44` from the repository root when no other network OS is running. The [shared runner](../README.md) verifies the pinned live ISO and supplies an additional read-only disk with the [fixed probe](probe.py). The guest verifies the probe digest and checks that its virtual NICs and namespaces match the fresh lab. It has no external uplink.

The [candidate](../../../fixtures/captures/vyos/nat44/candidate.set) uses [VyOS NAT44 rules](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html) and [VyOS scripting](https://docs.vyos.io/en/rolling/automation/command-scripting.html). The two virtual Ethernet segments are separate QEMU hubs. The guest moves eth2 into a client namespace on the eth0 LAN and eth3 into a server namespace on the eth1 LAN. The endpoints swap roles for the inbound test. The guest never saves the configuration.

| Case | Client | Requested destination | Expected local server endpoint | Source seen at server |
|---|---|---|---|---|
| Masquerade | 192.0.2.2 | 198.51.100.2 port 33001 | 198.51.100.2 port 33001 | 198.51.100.1 |
| Adjacent unmatched host | 192.0.2.3 | 198.51.100.2 port 33002 | 198.51.100.2 port 33002 | 192.0.2.3 |
| Inbound port translation | 198.51.100.2 | 198.51.100.1 port 8443 | 192.0.2.2 port 2443 | 198.51.100.2 |

Each connection must complete a fixed TCP request and reply. The server checks both addresses and its bound port. The client checks the requested peer endpoint. The report expands only completed checks into their known verified values. It does not include ephemeral source ports, packet contents or raw device output.

All eleven candidate statements must match in the committed configuration. The guest sends only a bitmap of single-quote locations for each exact token match. [The host decoder](report.py) reproduces the matched commands in candidate order with normalized whitespace. Any unexpected setting under the two synthetic NAT rules, a missing statement or a duplicate match fails the check.

Results are private until reviewed under `.lab-cache/vyos-nat44/`. Failure outcomes can retain the confirmed readback or preceding flows. The [tests](../../../tests/opennv/test_vyos_nat_probe.py) exercise both successful and partial simulated consoles. Software tests in this topology do not cover hardware acceleration, concurrent session capacity, exhaustion, failover, policy ordering with other rules or persistence across reboot.

## Observed software forwarding

[Trial 1](../../../fixtures/captures/vyos/nat44/trial-1.json) matched all
[11 committed statements](../../../fixtures/captures/vyos/nat44/running-readback.set)
on the signed 2026.12.24-0014 live ISO. All three clients received a TCP reply.
The outside server saw 198.51.100.1 for the selected source and 192.0.2.3 for
the unmatched client. Port 8443 on the outside reached 192.0.2.2 port 2443
with the original external source. The test used separate namespaces on one
kernel. It did not exercise hardware offload, exhaustion, HA or a reboot.

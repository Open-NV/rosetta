# What happens to an idle UDP translation?

Two customers used the same private IP address and port to reach the same server. On standalone Cisco IOS XE 17.18.5, late replies stopped reaching the idle customer while the active customer kept receiving replies. The idle customer then sent a new request and received a reply on its original VLAN.

The [configuration](../../../../lab/c8000v/vrf-idle.cfg) gives BLUE and GREEN separate routing tables and VLANs on one isolated Catalyst 8000V. Both clients used `192.0.2.21:45000` to reach `198.51.100.10:9500`. The WAN address was `198.51.100.1`. The router returned [all seven explicit timers](trial-3/running-readback.cfg), including a UDP timeout of 60 seconds. The service used ordinary UDP traffic, away from the DNS port.

## Results

| Stage | BLUE on VLAN 10 | GREEN on VLAN 20 |
|---|---|---|
| Open | Received replies through public port 5062, including one after five seconds | Received a reply through port 5063 |
| Leave BLUE idle | No traffic for 180.280 seconds after the early reply | Completed 12 request and reply pairs about 15 seconds apart on 5063 |
| Test old ports twice | Neither probe to 5062 produced a test packet during its three-second observation window | Both replies to 5063 reached the original client immediately after the two windows |
| Reopen BLUE | Sent a new request and received the reply through 5062 | Received another reply on 5063 |

The [peer](../../../../lab/c8000v/vrf_idle_peer.py) recorded 34 forwarded datagrams and two silent probes. It checked the Ethernet endpoints, VLANs, IP addresses, UDP ports, hop count, checksums and unique phase markers. The original public port was available for reuse in this run. A different port is valid for a reopened session if the active customer's port remains distinct.

These measurements bound the behavior seen by the two clients. They do not establish the exact time a translation disappeared from the router's table. Other timers were read back only. This test did not cover a WAN failure, live rule replacement, resource exhaustion, physical hardware or SD-WAN Manager.

## Run history

1. [Trial 1](trial-1/provenance.json) stopped with 35 of 36 selected lines. The closing marker for GREEN was absent. The response was discarded before the traffic test.
2. [Trial 2](trial-2/provenance.json) returned all 36 lines. An unexpected UDP packet interrupted the check after [21 matching datagrams](trial-2/vrf-idle.json). Its origin is unknown. The incomplete report fails replay.
3. [Trial 3](trial-3/provenance.json) discarded a partial read. A fresh query returned the same complete configuration as trial 2. Four other UDP packets had no test marker, client or server address, service port or learned public port. The peer counted those separately without extending any observation window. Both silent probes, the active controls and recovery passed.

All three guests were removed. The saved evidence contains the filtered commands, selected return lines, packet fingerprints and timings. The lab keeps disk images, serial logs and packet contents out of the repository.

## Replay without Docker

From the repository root, run the following command with the project's Python environment.

```sh
trial=fixtures/captures/iosxe/c8000v-vrf-idle/trial-3
python -m lab.c8000v.replay_vrf_idle "$trial/filtered.txt" "$trial/vrf-idle.json"
```

See the [lab procedure](../../../../lab/c8000v/README.md#compare-active-and-idle-udp-translations) to repeat the test with a licensed image. The [NAT guide](../../../../docs/nat44.md#keep-explicit-session-timers) explains the timer model and the Cisco references.

# Four customers using the same IP address and TCP port

All four clients connected to `198.51.100.10:443` from `192.0.2.21:45000` at the same time. The [configuration](../../../../lab/c8000v/vrf-tcp.cfg) places each client in a separate routing table on one standalone Catalyst 8000V running IOS XE 17.18.5. The virtual router returned all 53 selected configuration lines. All 36 forwarded TCP segments matched.

| Customer | VLAN | NAT address source | Public address and port observed | Return destination MAC |
|---|---:|---|---|---|
| BLUE | 10 | GigabitEthernet2 | 198.51.100.1:5062 | 02:00:00:00:00:21 |
| GREEN | 20 | GigabitEthernet2 | 198.51.100.1:5063 | 02:00:00:00:00:22 |
| RED | 30 | Pool P30 | 198.51.100.31:45000 | 02:00:00:00:00:23 |
| YELLOW | 40 | Pool P40 | 198.51.100.41:45000 | 02:00:00:00:00:24 |

The first two connections needed distinct public ports. The other two kept the same port because the addresses differed. These are the port numbers assigned in this run. Future runs learn them from the first outbound packets.

The [lab peer](../../../../lab/c8000v/vrf_tcp_peer.py) sent four SYNs before the server replied. The server answered each phase in reverse VLAN order. Each client used distinct sequence numbers and payloads. The verifier checked addresses, ports, MACs, VLAN tags, TCP flags, sequence and acknowledgement numbers, payloads, TTL and checksums through the last ACK. No additional TCP segment arrived during the following three seconds.

## Replay without Docker

From the repository root, use the saved [filtered commands and output](trial-1/filtered.txt) and [packet observations](trial-1/vrf-tcp.json) together.

```sh
trial=fixtures/captures/iosxe/c8000v-vrf-tcp/trial-1
python -m lab.c8000v.replay_vrf_tcp "$trial/filtered.txt" "$trial/vrf-tcp.json"
```

The [returned settings](trial-1/running-readback.cfg) exclude unrelated defaults. The [run record](trial-1/provenance.json) identifies the image, runner, configuration, resource limits and checksums. The guest ran on two isolated Ethernet links and was removed after the test. See the [lab instructions](../../../../lab/c8000v/README.md#check-overlapping-tcp-sessions-with-interface-and-pool-overload) to repeat it with a licensed image.

This was one connection per customer with synthetic TCP data. It did not test TLS, session expiry, live rule changes, pool exhaustion, failover, general customer isolation or physical equipment. See the [UDP trial](../c8000v-vrf-pat/README.md#third-attempt) for the separate unused-port check.

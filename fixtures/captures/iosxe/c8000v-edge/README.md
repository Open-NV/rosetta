# Cisco Catalyst 8000V edge configuration

On IOS XE 17.18.5 the virtual router returned all 24 selected settings. The [input](../../../../lab/c8000v/edge.cfg), [filtered console result](trial-2/filtered.txt) and [returned configuration](trial-2/running-readback.cfg) are synthetic and contain documentation addresses.

| Setting | What the router returned |
|---|---|
| GigabitEthernet1 | NAT inside, `no snmp trap link-status` |
| GigabitEthernet2 | NAT outside, `no logging event link-status` |
| Outbound NAT | LAN access list and overload using GigabitEthernet2 |
| Incoming TCP 8443 | 192.0.2.10 port 443 |
| Incoming UDP 8443 | 192.0.2.11 port 443 |
| Routing | The default route, two BGP peers, the LAB-IN prefix list and inbound route map with local preference 180 on 198.51.100.2 |

## What happened during collection

[Trial 1](trial-1/provenance.json) discarded the result after unexpected data following the end marker. It used an [earlier configuration](trial-1/input.cfg). The collector then required a command echo and configuration header before accepting output. We silenced console logging inside the disposable lab and added the two static port forwards.

In [trial 2](trial-2/provenance.json) the collector verified all 24 lines and the closing marker. The host check initially failed because it expected the hostname after the console command. The shared boot sequence sets the hostname first. The router also returned the UDP mapping before TCP. We corrected the host check and replayed the unchanged capture. Rosetta still preserves the supplied order on output. For IOS XE comparisons it keeps order within each protocol when all static entries use interface ports.

## NAT traffic on two isolated links

In [trial 3](trial-3/provenance.json) the virtual router returned the same [24 settings](trial-3/filtered.txt) as trial 2. We then added fixed ARP entries for five test hosts and sent traffic through the router. Thirteen routed datagrams matched the expected addresses, ports, Ethernet endpoints, checksums and payloads. The [observations](trial-3/edge-traffic.json) record the ports and the per-packet digests. No full packet capture is required for replay.

| Traffic sent | Observed result |
|---|---|
| 192.0.2.21 and 192.0.2.22 both sent from UDP port 45000 to 198.51.100.10 port 9500 | The router used 198.51.100.1 ports 5062 and 5063. Replies sent in reverse order reached the two original clients on port 45000. |
| TCP to 198.51.100.1 port 8443 | 192.0.2.10 port 443 received the handshake and data. The client received the response from public port 8443. |
| UDP to 198.51.100.1 port 8443 | 192.0.2.11 port 443 received the request. The client received the reply from public port 8443. |
| UDP to unconfigured port 8444 | No matching datagram reached the LAN in three seconds. Another UDP request to 8443 then arrived. |

The allocated ports are observations from this run. Future runs can choose different ports. The test requires separate ports and correct delivery to each host.

Run these checks from the repository root without a router.

```sh
trial=fixtures/captures/iosxe/c8000v-edge/trial-3
python -m lab.c8000v.replay_edge "$trial/filtered.txt" --traffic "$trial/edge-traffic.json"
python -m pytest -q tests/opennv/test_c8000v_edge*.py tests/opennv/test_edge_traffic_replay.py
```

All three disposable guests were removed. The [lab instructions](../../../../lab/c8000v/README.md#check-nat-with-isolated-traffic) describe how to repeat the experiment with a licensed image. Two port enable commands were outside the selected output. These NAT trials did not measure traffic at scale, timeouts, failover, hardware forwarding, BGP route exchange or alert delivery.

## Ethernet alert delivery

The [alert experiment](../../../../lab/c8000v/README.md#check-delivery-of-interface-alerts) changed the carrier on GigabitEthernet1 and sent notifications through GigabitEthernet2 to a receiver on a private Ethernet segment. Each run started with the same [24 selected settings](trial-3/filtered.txt). The receiver counted SNMP link traps and the two IOS XE syslog messages for link and line protocol changes separately. The console verified both directions even when messages were suppressed.

| Trial | Time allowed per change | Observation |
|---|---|---|
| [4](trial-4/provenance.json) | 10 seconds | A late message stopped collection after the initial down and up. No delivery report was saved. |
| [5](trial-5/link-alerts.json) | 15 seconds | All ten receiver probes arrived. Seven messages arrived outside the expected windows or in the wrong direction. One link-up trap arrived in a link-down window after traps had been disabled. Timing was inconclusive. |
| [6](trial-6/link-alerts.json) | 45 seconds | The first link-down trap arrived during the initial link-up window. The subsequent eight changes matched, including restoration. The baseline timing check failed. |
| [7](trial-7/link-alerts.json) | 120 seconds for the first down, then 45 seconds each | The first trap arrived after 57.523 seconds. All ten changes and receiver probes matched. No messages arrived outside the expected windows or in the wrong direction. |

The [results by setting](../../../../docs/interface-logging.md#which-alerts-arrived-on-ios-xe) show which alerts arrived. [Trial 7 provenance](trial-7/provenance.json) lists the image, scripts and configuration checksums. The receiver ran outside the guest on an isolated virtual link. No physical cable, production collector or managed edge was involved. All four alert guests were removed.

Replay the measurements from the repository root. The tests also check that earlier failed trials cannot be reported as passes.

```sh
base=fixtures/captures/iosxe/c8000v-edge
python -m lab.c8000v.replay_edge "$base/trial-3/filtered.txt"
python -m lab.c8000v.alert_peer --verify "$base/trial-7/link-alerts.json" "$base/trial-3/filtered.txt"
python -m pytest -q tests/opennv/test_c8000v_alerts.py tests/opennv/test_c8000v_alert_console.py
```

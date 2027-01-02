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

Run this from the repository root without a router.

```sh
python -m lab.c8000v.replay_edge fixtures/captures/iosxe/c8000v-edge/trial-2/filtered.txt
python -m pytest -q tests/opennv/test_c8000v_edge.py
```

Both guests used an isolated network and were removed. The [lab instructions](../../../../lab/c8000v/README.md) describe how to repeat the experiment with a licensed image. Two port enable commands were outside the selected output. This test did not send packets, establish peering, flap links, receive traps or collect syslog messages.

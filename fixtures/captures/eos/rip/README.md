# RIPv2 over an isolated Ethernet link

The [same configuration plan](../../../../lab/eos/campaign/rip-peer-v1.json) ran on three fresh cEOSarm-lab 4.35.8M guests, one at a time. Each guest returned all 11 selected configuration lines for Ethernet1, Loopback101 and the global IPv4 RIP process. The CLI report covers configuration only.

| Trial | What the lab established |
| --- | --- |
| [1](trial-1.json) | All configuration checks passed. The worker closed its event channel before the runner could validate exchange. The cause is unresolved. |
| [2](trial-2.json) | Configuration matched again. The route query returned uppercase `RIP`. The checker expected lowercase and stopped before validating the next hop and withdrawal. |
| [3](trial-3.json) | [All exchange checks passed](exchange.json). The guest learned 203.0.113.0/24 via 192.0.2.102 on Ethernet1. The peer saw 198.51.100.1/32. Both connected routes remained while the learned route disappeared after metric 16. |

The [runner](../../../../lab/eos/rip/) uses one isolated guest and one simulated partner inside that guest. The exchange report pins the third configuration report by digest. [Replay tests](../../../../tests/opennv/test_eos_rip_peer.py) check the recorded routes and reject wrong origin, interface, next hop, invalid query or missing connected routes. No customer traffic, packet forwarding, remote company, Cisco prefix filtering, authentication, named VRF exchange or RIPng exchange was tested.

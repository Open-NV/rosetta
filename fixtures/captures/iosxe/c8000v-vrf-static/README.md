# Static NAT to two servers with the same private address

A virtual Catalyst 8000V running standalone IOS XE 17.18.5 delivered traffic to the correct server on both VLANs. The same outside client used UDP port 9500 to reach both servers at port 45000. Both servers used `192.0.2.21` in separate routing tables.

| Address the client used | Destination | Requests received | Replies from that public address |
|---|---|---:|---:|
| 198.51.100.21 | BLUE on VLAN 10 | 2 of 2 | 2 of 2 |
| 198.51.100.22 | GREEN on VLAN 20 | 2 of 2 | 2 of 2 |
| 198.51.100.23 | Unassigned | 0 of 1 | 0 |

The [test configuration](../../../../lab/c8000v/vrf-static.cfg) uses one-to-one address translation. Both private networks use the same default next hop in the shared outside routing table. The collector discarded the first response after extra console output. One complete subsequent response contained all [27 selected settings](trial-1/running-readback.cfg). The two explicit `no shutdown` commands were outside that comparison.

The client contacted BLUE and then GREEN before either server replied. GREEN answered first. The client then tried the unassigned address. No UDP delivery appeared on either link for three seconds. The second round reversed the customer order. The [packet report](trial-1/vrf-static.json) records eight verified deliveries. Each checksum binds the expected addresses, ports, Ethernet headers and payload to that delivery. The [run record](trial-1/provenance.json) identifies the image and exact test code.

## Replay without a router

Run from the repository root with Rosetta installed.

```sh
trial=fixtures/captures/iosxe/c8000v-vrf-static/trial-1
python -m lab.c8000v.replay_vrf_static "$trial/filtered.txt" "$trial/vrf-static.json"
```

The [live procedure](../../../../lab/c8000v/README.md#reach-two-servers-with-the-same-private-address) sends directly to the router's Ethernet address. Public address discovery, provider routing, TCP, filtering and physical forwarding still need separate tests. The [mixed static and overload example](../../../../docs/nat44.md#publish-servers-with-overlapping-private-addresses) has offline coverage.

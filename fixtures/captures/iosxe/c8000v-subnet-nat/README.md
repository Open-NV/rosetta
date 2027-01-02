# A partner subnet across two Ethernet links

Catalyst 8000V running standalone IOS XE 17.18.5 forwarded **22 packets** with the expected addresses and ports. This includes two clients outside the translation rule that reached the WAN with their original addresses. Neither source matched the NAT rule. The router still forwarded both.

The [configuration](../../../../lab/c8000v/subnet-nat.cfg) maps `192.0.2.64/26` to `203.0.113.128/26`. The lab router connects the private LAN to a simulated partner at `198.51.100.10`. The partner directs traffic for the translated block to the router's Ethernet address.

| Check | What arrived |
|---|---|
| Two clients sent UDP from the same port | The partner saw `192.0.2.65` as `203.0.113.129` and `192.0.2.126` as `203.0.113.190`. Both replies reached the correct client in reverse order. |
| The partner initiated UDP to both public addresses | Each request reached port 443 on the corresponding inside host. Each reply used that host's public address. |
| TCP initiated in each direction | The partner opened a connection to the first server. The last client opened one to the partner. Both handshakes, data transfers, replies and final acknowledgments matched. |
| Two clients just outside the private block | The partner saw the original source addresses `192.0.2.63` and `192.0.2.128`. |
| Two destinations just outside the public block | No marked request to `203.0.113.127` or `203.0.113.192` appeared on either link during each three-second observation. |

The ten UDP datagrams and twelve TCP segments include both directions. The two silent probes are separate. This configuration has no default route or access list. The silence does not prove a filtering policy. Check upstream routes, firewalls, high availability and session recovery separately before rollout.

## What the router returned

The [selected running configuration](trial-1/running-readback.cfg) contains ten settings, including the subnet rule and both port overrides. Inside, `no snmp trap link-status` suppresses traps. Outside, `no logging event link-status` suppresses link event logging. This run verified placement. See the [separate delivery tests](../../../../docs/interface-logging.md#which-alerts-arrived-on-ios-xe) for what reached a receiver.

The [filtered record](trial-1/filtered.txt) contains synthetic commands and the selected settings. The [packet report](trial-1/subnet-nat.json) records each result and a checksum of that record. The [replay](../../../../lab/c8000v/subnet_nat_peer.py) checks the expected link, Ethernet addresses, IP addresses, routing hop, ports, checksums, TCP fields and test data. The [trial details](trial-1/provenance.json) identify the exact inputs and isolation settings. No raw console log or OS image is included.

## Repeat the checks without booting a router

Run from the repository root with Rosetta installed.

```sh
trial=fixtures/captures/iosxe/c8000v-subnet-nat/trial-1
python -m lab.c8000v.replay_subnet_nat "$trial/filtered.txt" "$trial/subnet-nat.json"
rosetta check-nat iosxe "$trial/running-readback.cfg" --flows examples/iosxe-subnet-nat-flows.json
```

The first check compares the recorded settings and packet observations. The second predicts ten new flow decisions using only the returned configuration. To repeat the live trial, follow the [isolated lab instructions](../../../../lab/c8000v/README.md#subnet-nat-traffic).

# IOS XE NAT during WAN failure and recovery

**New UDP flows used the active provider. Existing flows kept their original public address and port, even when they left over the other link.** A successful new connection alone would have missed that difference.

One isolated Catalyst 8000V running IOS XE 17.18.5 returned all 24 selected [settings](trial-1/running-readback.cfg). The [input](../../../../lab/c8000v/dual-wan.cfg) uses a shared LAN access list, two route maps matching the outgoing interface and two interface overload rules. The backup default has administrative distance 200. The router also kept `no snmp trap link-status` on the primary and `no logging event link-status` on the backup. [Alert delivery](../../../../lab/c8000v/README.md#check-delivery-of-interface-alerts) has a separate test.

## What crossed each link

A client at `192.0.2.21` sent UDP requests to `198.18.0.10:9500`. Client ports distinguish the flows. The peer checked both the actual outgoing Ethernet link and the translated source. Each new flow received a second successful reply in the same phase.

| Primary link | Client port | Request left via | Public address and port | Reply |
|---|---:|---|---|---|
| Up | 45000, new | Primary | 198.51.100.1:5062 | Received via primary |
| Down | 45001, new | Backup | 203.0.113.1:5062 | Received via backup |
| Down | 45000, existing | Backup | 198.51.100.1:5062 | No reply sent. The address belonged to the disconnected link. |
| Restored | 45002, new | Primary | 198.51.100.1:5063 | Received via primary |
| Restored | 45001, existing | Primary | 203.0.113.1:5062 | Received via backup |
| Restored | 45000, existing | Primary | 198.51.100.1:5062 | Received via primary |

The test changed only the primary carrier. Before sending traffic it checked the line protocol and the selected default through `198.51.100.10`, then `203.0.113.10`, then `198.51.100.10` again. Exit 0 in the [report](trial-1/dual-wan.json) is GigabitEthernet1. Exit 2 is GigabitEthernet3. GigabitEthernet2 faces the LAN.

Replies entered through the provider that owned the destination address. The peers allowed requests sourced from the other provider. Check source filtering and return routing with each provider before relying on a surviving flow. The lab did not exercise a provider outage with carrier still up, measure switchover time, or establish TCP session continuity. The exact public ports describe this run.

## Replay without a router

From the repository root with Rosetta installed, run the following commands.

```sh
trial=fixtures/captures/iosxe/c8000v-dual-wan/trial-1
python -m lab.c8000v.replay_dual_wan "$trial/filtered.txt" "$trial/dual-wan.json"
```

[Run another isolated trial](../../../../lab/c8000v/README.md#check-dual-wan-nat) with a licensed image. The [run record](trial-1/provenance.json) identifies the image, runner revision and file hashes. The [regression tests](../../../../tests/opennv/test_dual_wan_readback.py) pin the saved outcome. A fresh run records what happens to existing flows independently of the new-flow checks.

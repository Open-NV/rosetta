# Two customers using the same IP address and UDP port

The [input](../../../../lab/c8000v/vrf-pat.cfg) gives two LANs separate routing tables on one Catalyst 8000V running autonomous IOS XE 17.18.5. Each client uses 192.0.2.21 port 45000 to reach 198.51.100.10 port 9500. Both customers share the same access list and public address on GigabitEthernet2. A correct reply must return to the intended client on the original VLAN.

| Customer | Inside interface | VLAN | Client MAC | LAN gateway |
|---|---|---|---|---|
| BLUE | GigabitEthernet1.10 | 10 | 02:00:00:00:00:21 | 192.0.2.1 |
| GREEN | GigabitEthernet1.20 | 20 | 02:00:00:00:00:22 | 192.0.2.1 |

## First attempt

The [router returned 29 selected settings](trial-1/running-readback.cfg). Both `no shutdown` commands are outside the comparison. With the default virtual adapter settings, the [receiver](trial-1/vrf-pat.json) saw an ARP response on the WAN. It could not confirm the two tagged LAN gateways in 90 attempts. The test stopped before sending the UDP requests. [Trial 1](trial-1/provenance.json) establishes configuration readback only.

A [Cisco Community thread](https://community.cisco.com/t5/routing-and-sd-wan/directly-connected-subinterface-cannot-ping-each-other/m-p/5586260) reports a similar problem with tagged traffic on a Catalyst 8000V. The [QEMU implementation](https://github.com/qemu/qemu/blob/v7.2.0/hw/net/virtio-net.c) exposes a VLAN filter control. The next trial set `ctrl_vlan=off` only on the isolated LAN adapter. That lets IOS XE process the trunk frames. The [receiver](../../../../lab/c8000v/vrf_pat_peer.py) still checks the VLAN ID, client MAC, addresses, ports, checksums and payload independently.

## Second attempt

[Trial 2](trial-2/provenance.json) stopped when the console reader encountered additional output after the end marker. It discarded the full response. No traffic ran. The [console tests](../../../../tests/opennv/test_c8000v_vrf_console.py) now require a complete, separate response after a noisy query. Only this test mode can retry a query, up to twice on the same boot. A missing line, repeated header, wrong parent or command failure still stops the run.

## Third attempt

In [trial 3](trial-3/provenance.json) the router returned the same [29 selected settings](trial-3/running-readback.cfg) as trial 1. All three ARP checks passed. Both UDP requests reached 198.51.100.10 port 9500 before the receiver sent any reply. It then sent the replies in reverse order.

| Client | Public address observed | Reply delivered to |
|---|---|---|
| BLUE | 198.51.100.1 port 5062 | 192.0.2.21 port 45000, VLAN 10, MAC ending in 21 |
| GREEN | 198.51.100.1 port 5063 | 192.0.2.21 port 45000, VLAN 20, MAC ending in 22 |

These public ports are observations from this boot. The [packet report](trial-3/vrf-pat.json) allows replay to check distinct ports and the correct reply for each customer. A separate packet sent to port 65529 produced no marked UDP delivery during three seconds. Both legitimate replies arrived after that check.

This run covers interface overload with two simultaneous UDP translations on an isolated virtual router. It does not establish behavior for address pools, TCP sessions in overlapping VRFs, general isolation between customers, failover or physical hardware. All three guests were removed. A [separate TCP trial](../c8000v-vrf-tcp/README.md) checked four simultaneous connections using both interface and pool overload.

## Replay without Docker

From the project root, run the saved check and the tests for incorrect tags, ports, missing replies and incomplete console output.

```sh
trial=fixtures/captures/iosxe/c8000v-vrf-pat/trial-3
python -m lab.c8000v.replay_vrf_pat "$trial/filtered.txt" "$trial/vrf-pat.json"
python -m pytest -q tests/opennv/test_c8000v_vrf_pat.py tests/opennv/test_c8000v_vrf_console.py tests/opennv/test_vrf_pat_packets.py tests/opennv/test_vrf_pat_exercise.py
```

To repeat with an authorized image, follow the [lab instructions](../../../../lab/c8000v/README.md#check-overlapping-nat-clients-in-two-vrfs).

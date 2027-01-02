# Static NAT and outbound address sharing on the same WAN

**Both packets excluded from NAT reached the simulated WAN with their private source address intact.** The access list in this [IOS XE configuration](../../../../lab/c8000v/vrf-mixed.cfg) selects traffic for translation. In the [follow-up test](../c8000v-vrf-filter/README.md), those packets reached the WAN only while its output filter was removed.

## Observed addresses

A virtual Catalyst 8000V running standalone IOS XE 17.18.5 had one shared WAN and two customer routing tables. Both customers used the same private server and client addresses. Every host used UDP port 45000 with the same outside endpoint, `198.51.100.10:9500`.

| Private endpoint | BLUE on VLAN 10 | GREEN on VLAN 20 |
|---|---|---|
| Server 192.0.2.21 | Published at 198.51.100.21:45000 | Published at 198.51.100.22:45000 |
| Client 192.0.2.128 | Shared WAN address 198.51.100.1:5062 | Shared WAN address 198.51.100.1:5063 |
| Excluded host 192.0.2.127 | Arrived as 192.0.2.127:45000 | Arrived as 192.0.2.127:45000 |

All 14 [UDP deliveries](trial-1/vrf-mixed.json) matched. Two inbound requests and two server replies used the static mappings. Four outbound requests and four replies used the shared WAN address. Each client kept its assigned port after the two excluded probes. The assigned port numbers are specific to this run. No return traffic was sent to the excluded hosts.

The reader discarded a response containing 29 of the 31 selected settings. A second response returned all [31 settings](trial-1/running-readback.cfg) together. The comparison excludes two explicit `no shutdown` commands. The [run record](trial-1/provenance.json) includes the image, exact test revision and checksums.

## Replay without a router

Run these from the repository root with Rosetta installed.

```sh
trial=fixtures/captures/iosxe/c8000v-vrf-mixed/trial-1
python -m lab.c8000v.replay_vrf_mixed "$trial/filtered.txt" "$trial/vrf-mixed.json"
rosetta check-nat iosxe "$trial/running-readback.cfg" --flows examples/iosxe-nat-vrf-mixed-flows.json
```

The first command checks the recorded packets and configuration together. The second evaluates [eight cases](../../../../examples/iosxe-nat-vrf-mixed-flows.json) against the saved rules. The [flow checker](../../../../docs/nat44.md#test-which-address-a-new-connection-would-use) reports `no-match` for the two excluded examples. The packet observations show what actually crossed the link.

The [live procedure](../../../../lab/c8000v/README.md#check-static-servers-and-outbound-clients-together) uses isolated Ethernet links and a routed WAN handoff. It leaves provider behavior, firewall enforcement, mixed TCP traffic, rule changes during active sessions and hardware limits unverified.

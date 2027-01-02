# What reached the WAN when the output filter changed?

**Both excluded hosts reached the simulated WAN with untranslated addresses only when the filter was absent.** The static servers and clients sharing a public address continued exchanging traffic in all three rounds.

One virtual Catalyst 8000V ran standalone IOS XE 17.18.5. BLUE on VLAN 10 and GREEN on VLAN 20 used identical private addresses. The [configuration](../../../../lab/c8000v/vrf-filter.cfg) has two separate access lists. OUTBOUND selects clients for translation. WAN-EGRESS blocks packets still carrying a source in the private test subnet.

| Filter on GigabitEthernet2 | Translated traffic delivered | Excluded probes seen on WAN | Public UDP ports for BLUE and GREEN |
|---|---:|---:|---|
| Attached | 12 of 12 | 0 of 2 | 5062 and 5063 |
| Removed | 12 of 12 | 2 of 2 | 5062 and 5063 |
| Restored | 12 of 12 | 0 of 2 | 5062 and 5063 |

The router returned [35 selected settings](trial-1/running-readback.cfg) from the initial configuration. Two explicit `no shutdown` commands are outside that comparison. The runner checked the live WAN interface, incoming and outgoing ACL names before each round. Only the output binding changed. Each round used separately marked packets and checked replies on both VLANs.

Both untranslated packets had source `192.0.2.127:45000`. For the other four probes the receiver saw no packet within three seconds. It checked again for late traffic at the end of each round. This result covers the observed exchanges on this software release. It leaves TCP continuity during filter changes, the provider path, physical forwarding and larger traffic volumes unverified.

## Replay the saved result

Run these commands from the repository root with Rosetta installed.

```sh
trial=fixtures/captures/iosxe/c8000v-vrf-filter/trial-1
python -m lab.c8000v.replay_vrf_filter "$trial/filtered.txt" "$trial/vrf-filter.json"
rosetta check-nat iosxe "$trial/running-readback.cfg" --flows examples/iosxe-nat-vrf-filter-flows.json
```

The first command checks the [packet records](trial-1/vrf-filter.json) against the [same router capture](trial-1/filtered.txt). The second checks the [eight flow expectations](../../../../examples/iosxe-nat-vrf-filter-flows.json) against the saved configuration. See the [run details](trial-1/provenance.json), [earlier unfiltered test](../c8000v-vrf-mixed/README.md) and [live lab procedure](../../../../lab/c8000v/README.md#remove-and-restore-the-wan-filter).

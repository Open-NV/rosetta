# Which filter stops a connection to a translated server?

On a virtual Cisco Catalyst 8000V running IOS XE 17.18.5, the WAN input filter matched the public address and UDP port 8443. The inside output filter matched the translated private address and port 443. Removing each filter let one additional source reach the server. Restoring both returned traffic to its original pattern.

The [lab configuration](../../../../lab/c8000v/edge-filter.cfg) gave four clients the same source address, `198.51.100.10`, and a different UDP source port each. All sent to `198.51.100.1:8443`. The receiver checked for delivery to `192.0.2.11:443`.

| Source port | Both filters | WAN input removed | Inside output removed, WAN restored | Both restored |
|---|---|---|---|---|
| 46011 | Delivered | Delivered | Delivered | Delivered |
| 46012 | Unseen | Delivered | Unseen | Unseen |
| 46013 | Unseen | Unseen | Delivered | Unseen |
| 46014 | Delivered | Delivered | Delivered | Delivered |

**All 16 outcomes matched.** The observer checked the two control sources in every round. Each packet carried a unique marker. A delivery had to match the expected Ethernet endpoints, IPv4 and UDP fields, checksums and payload. Unseen means no marked packet arrived during five seconds. The observer also checked for late packets for three seconds after each round.

The [saved router configuration](trial-1/running-readback.cfg) contains the 18 selected settings. IOS XE can omit the two `no shutdown` commands. The inside interface kept `no snmp trap link-status` and the outside interface kept `no logging event link-status`. This trial checked those settings only. Before each round the runner confirmed both links were up and checked the input and output list names on both interfaces.

## Replay without booting a router

From the repository root with Rosetta installed, run the following commands.

```sh
trial=fixtures/captures/iosxe/c8000v-edge-filter/trial-1
python -m lab.c8000v.replay_edge_filter "$trial/filtered.txt" "$trial/edge-filter.json"
rosetta check-nat iosxe "$trial/running-readback.cfg" --flows examples/iosxe-nat-edge-filter-flows.json
```

The first command compares the [packet record](trial-1/edge-filter.json) and [filtered readback](trial-1/filtered.txt) across four rounds. The second checks [four flow expectations](../../../../examples/iosxe-nat-edge-filter-flows.json) against the initial settings. The [automated tests](../../../../tests/opennv/test_edge_filter_replay.py) compare the predicted outcomes with all four rounds.

This was a one-way UDP test using one isolated virtual router and two private Ethernet links. It leaves TCP continuity, return traffic through these filters, physical forwarding and other releases open. See [run details](trial-1/provenance.json), [lab instructions](../../../../lab/c8000v/README.md#check-a-port-forward-between-two-filters) and [how to read a NAT check](../../../../docs/nat44.md#check-the-input-filter-before-translation).

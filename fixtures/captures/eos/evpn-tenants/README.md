# Does each VLAN follow the right EVPN route?

**Yes, in two trials on cEOSarm-lab 4.35.8M.** Two VLANs used the same client and server MAC addresses. Removing the server route for VLAN 120 stopped deliveries on that VLAN while VLAN 130 kept working. Advertising the route again through a different tunnel moved the traffic and preserved both network IDs.

Each trial used one isolated switch and one software BGP peer. The peer announced remote MACs over iBGP. It sent no incoming VXLAN data frames for the switch to learn from. There were no static flood lists or multicast membership routes.

## What arrived at the tunnel endpoints

Each round sent three unicast frames from each VLAN. The receiver checked the encapsulated frame, tunnel source, destination, network ID (VNI) and a unique payload. A dash means no marked frame arrived during the two-second observation window. All six frames in each round were accounted for as delivered or unseen.

| Remote MAC routes advertised | VLAN 120, VNI 10120 | VLAN 130, VNI 10130 |
|---|---|---|
| None | — | — |
| Match only the switch’s export targets | — | — |
| Match both import policies | 3 to 192.0.2.102 | 3 to 192.0.2.100 |
| Withdraw VLAN 120 | — | 3 to 192.0.2.100 |
| Advertise VLAN 120 again with a new endpoint | 3 to 192.0.2.100 | 3 to 192.0.2.100 |
| Withdraw both | — | — |
| Send the two additional targets, second trial only | 3 to 192.0.2.102 | — |
| Withdraw the additional routes, second trial only | — | — |

The second switch configuration added an import of `64512:30120` to VLAN 120 and an export of `64512:30130` to VLAN 130. The additional routes carried those targets. Only VLAN 120 accepted the new path.

## What the switch advertised

The peer received a local type 2 MAC route for each VLAN. The [recorded BGP updates](trial-2/exchange.json) contain the same client MAC `02:00:00:00:12:01` and next hop `192.0.2.20` in both routes.

| VLAN | Route distinguisher | First trial export | Second trial export |
|---|---|---|---|
| 120 | 192.0.2.20:120 | 64512:20120 | 64512:20120 |
| 130 | 192.0.2.20:130 | 64512:20130 | 64512:20130 and 64512:30130 |

## Replay without a router

| Trial | Configuration | Saved settings | Observations | Run details |
|---|---|---|---|---|
| 1 | [Distinct directions](../../../../examples/eos-evpn-tenants.cfg) | [38 settings](trial-1/observed.cfg) | [15 delivered, 21 unseen](trial-1/exchange.json) | [Image and checksums](trial-1/provenance.json) |
| 2 | [Additional targets](../../../../examples/eos-evpn-multiple.cfg) | [40 settings](trial-2/observed.cfg) | [18 delivered, 30 unseen](trial-2/exchange.json) | [Image and checksums](trial-2/provenance.json) |

From a development checkout, run the following commands.

```sh
saved=fixtures/captures/eos/evpn-tenants
python -m lab.eos.vxlan.evpn_probe --replay "$saved/trial-1"
python -m lab.eos.vxlan.evpn_probe --replay-multiple "$saved/trial-2"
```

Replay compares the saved configuration, sent BGP message digests, local MAC advertisements and frame records. See the [lab procedure](../../../../lab/eos/vxlan/README.md#learn-and-withdraw-mac-routes-over-bgp) and [route target examples](../../../../docs/eos-vxlan.md#keep-evpn-route-targets-on-the-right-vlan).

The peer used two endpoint addresses on one link. The move followed an explicit withdrawal. These trials leave simultaneous advertisements, MAC mobility sequence handling, route reflectors, replicated broadcasts, accelerated forwarding and physical switch failover unverified.

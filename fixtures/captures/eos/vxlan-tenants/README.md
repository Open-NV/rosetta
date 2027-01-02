# Two VXLAN networks with the same host MAC addresses

One virtual Arista switch kept traffic for VLAN 120 on VNI 10120 and VLAN 130 on VNI 10130. We repeated the test on a fresh switch with a [configuration translated from Nexus](../../../../docs/eos-vxlan.md#move-static-vxlan-between-nexus-and-arista).

| What the test received | [Native EOS](trial-1/exchange.json) | [Nexus translated to EOS](trial-2/exchange.json) |
|---|---:|---:|
| Copies from six broadcasts | 6 | 12 |
| Frames delivered to the intended access port out of six sent | 6 | 6 |
| Frames delivered from six probes for unknown VNI 10140 | 0 | 0 |
| Replies delivered only to the expected remote endpoint out of six sent | 6 | 6 |

The [first trial](trial-1/candidate.cfg) had one remote peer per VLAN. A switch sending replies to every peer would produce the same counts. The [second trial](trial-2/candidate.cfg) added 192.0.2.99 to both broadcast lists. It received six broadcast copies and zero replies. Only 192.0.2.102 for VLAN 120 and 192.0.2.100 for VLAN 130 received replies, consistent with separate MAC learning on each VLAN.

The switch returned the same selected settings before and after traffic in [trial 1](trial-1/observed.cfg) and [trial 2](trial-2/observed.cfg). EOS omitted the explicit `no shutdown` on Vxlan1 in trial 2. Both trials tested forwarding. The [first](trial-1/provenance.json) and [second](trial-2/provenance.json) run records identify the image, code revision and file checksums.

[Repeat the trials](../../../../lab/eos/vxlan/README.md) with cEOSarm-lab 4.35.8M. Both used software forwarding with simulated remote peers on one private Ethernet link. These trials leave live Nexus behavior, dynamic EVPN signaling, physical forwarding and production scale unverified.

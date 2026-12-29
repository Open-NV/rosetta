# BGP FlowSpec and EOS monitoring stations

FlowSpec activation retains one row per family and peer. A global row records an explicitly enabled family. CLI rendering uses the configured local AS and preserves shared BGP, peer and Ethernet sections. A partial peer reference is reported by closed-world checks. Missing BGP parents, duplicate activations, station mode conflicts, unknown children and profile changes fail validation.

| Profile | Modeled configuration | Evidence |
|---|---|---|
| Arista EOS | IPv4 and IPv6 FlowSpec families, neighbor activation and simultaneous IPv4/IPv6 activation on routed Ethernet | cEOS 4.35.8M scoped readbacks |
| Classic IOS 15S | IPv4 and IPv6 activation for explicitly configured same-AS reflector clients | [Cisco role limits and offline tests](ios-flowspec-rr.md) |
| Autonomous IOS XE | FlowSpec family and neighbor activation alongside unicast, with explicit family exits | [IPv4 example](../fixtures/research/iosxe.json) and offline tests |
| IOS XR | Process and nested neighbor families sharing the existing peer, including a two-peer IPv4 case | [XR examples](../fixtures/research/iosxr.json) and offline tests |
| VyOS | IPv4 and IPv6 FlowSpec under separate neighbors | [Signed rolling guest](../fixtures/captures/vyos/transit/provenance.json) and [17-line readback](../fixtures/captures/vyos/transit/running-readback.set) including a multipoint GRE hub |

Neither an enabled family nor an interface setting establishes safe filtering. Verify routing-agent mode, hardware and TCAM capacity, route validation, rule source, policy order, match components and actions before enabling any exchange. No rule was received or installed in the lab. The model does not translate traffic actions.

## cEOS trials

Each trial used a fresh, network-isolated guest. The [manifests](../lab/eos/campaign/) identify the exact commands, assumptions and scoped readback allowlists. Only those lines and structured outcomes leave the guest.

| Trial | Observation |
|---|---|
| [1](../fixtures/captures/eos/flowspec/trial-1.json) | Routed Ethernet matched. Five prompt mismatches left BGP commands inconclusive. |
| [2](../fixtures/captures/eos/flowspec/trial-2.json) | Both peers and Ethernet matched. Both FlowSpec address families rejected the 60-second polling command. Bare `monitoring bgp` was incomplete. |
| [3](../fixtures/captures/eos/flowspec/trial-3.json) | Both unicast family contexts also rejected polling. Explicit `monitoring bgp rib bestpaths` matched. |
| [4](../fixtures/captures/eos/flowspec/trial-4.json) | All eight checks matched, including the passive BMP station address, best-path export and keepalive values 6000, 1800 and 500. |
| [5](../fixtures/captures/eos/flowspec/trial-5.json) | Thirteen of fourteen checks matched. EOS accepted a passive port command under IS-IS but stored it elsewhere. |
| [6](../fixtures/captures/eos/flowspec/trial-6.json) | All sixteen matched, including a second BMP station with active port 5000, received additional paths and the [canonical IS-IS interface setting](nexus-isis.md). |

The [EOS manual](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) describes the counter command. This profile rejects it pending evidence from a compatible target. The BMP model distinguishes a global best-path setting from station-specific export, active TCP port, passive mode, optional VRF and keepalive controls. The numeric bounds in the model are parser limits. Confirm supported values on the intended release. A collector must independently verify sessions, VRF reachability, received paths, queue pressure and reconnect behavior.

Run `python -m pytest tests/opennv/test_flowspec.py tests/opennv/test_eos_bmp.py tests/opennv/test_transit_labs.py` for replay. Follow the [EOS lab instructions](../lab/eos/README.md) and run `bash lab/eos/run.sh campaign-flowspec` for the latest combined experiment. Wait for the guest to stop before running [VyOS transit](nhrp.md).

## Sources

- [Arista EOS BGP manual](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp)
- [Cisco IOS XE BGP Flow Specification Client](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_bgp-flow-specification-client.html)
- [Cisco IOS XR ASR 9000 FlowSpec guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-bgp-flowspec.html)
- [VyOS BGP configuration](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)

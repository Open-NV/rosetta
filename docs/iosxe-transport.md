# Standalone IOS XE routing over Ethernet

The [candidate](../fixtures/devices/iosxe-transport/candidate.cfg) is a parser input assembled from the [49 lab commands](../lab/c8000v/transport.psv). It connects a fictional partner VRF, two VPN families, a BGP monitoring station, two sources of topology data and an Ethernet link in one test. The addresses are for documentation. The router has no live neighbor or collector.

A [separate software check](../lab/c8000v/README.md#check-the-reported-software-levels) on the same image identified autonomous mode but left the active package unknown. Recheck the rejected commands on a router with a confirmed package before drawing conclusions about IOS XE support.

## Reading the results

A CLI prompt means the router returned control. We count a new setting only if it also appears in the right section of two separate reads of the running configuration. For example, seeing a neighbor activated for VPNv4 tells us nothing about VPNv6 on that same neighbor. Existing settings, rejected commands and missing lines stay separate. A missing line can be a default or an incomplete response.

## What Rosetta can check offline

The [expected model](../fixtures/devices/iosxe-transport/model.json) records intent before the experiment. The [tests](../tests/opennv/test_iosxe_transport_device.py) drop every setting or section in turn, apply [27 individual edits](../fixtures/devices/iosxe-transport/changes.json) and swap the direction of the route targets. A lost neighbor, for example, should make the remaining references invalid. A changed export target should produce a difference.

- **VPN routing.** A provider peer needs a matching global neighbor. Rosetta preserves activation and community transmission separately for [VPNv4](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/mpls-virtual-private-networks.html) and [VPNv6](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/ipv6-vpn-over-mpls.html). A single IPv4 session can carry both families. An omitted community command stays omitted. Check the actual route targets received by a peer before trusting either direction.
- **VRF settings.** In a VRF, [IPv4](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-event-vpn-import-0.html) and [IPv6](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irs-ipv6-multi-process-support.pdf#page=3) accept the optional unicast keyword. The renderer uses the short VRF spelling. It preserves the original spelling for BGP VPN families. Device comparisons allow both forms. Import and export values remain specific to each family. Use the [route target comparison](vpn-pair.md) to check the other end.
- **Monitoring.** The [BMP collector](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_bgp_monitoring_protocol.html) has its own address, port, timers and activation. The monitored neighbor is selected separately. Confirm actual updates and reconnections with a collector.
- **Topology.** [OSPF and IS-IS](cisco-link-state.md) each own the instruction to export topology. BGP owns family activation. Check what an independent receiver learns.
- **Labels.** [MPLS forwarding](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-mpls-cisco-rtrs.html) and the [LDP router ID](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-ldp-overview.html) are distinct settings. This test configures the loopback and Ethernet addresses first, then checks the port and the forced router ID. A receiver must still verify exchanged labels and packet forwarding. Keep any change to the router ID under review.

All examples here apply to autonomous IOS XE. Controller-managed XE uses a [separate workflow](iosxe-sdwan-l3vpn.md).

## What the virtual router kept

One [Catalyst 8000V 17.18.05 trial](../fixtures/captures/iosxe/c8000v-transport/trial-1/provenance.json) confirmed 20 new settings across two reads. The existing Ethernet header identifies the port and gets no credit. The [selected configuration](../fixtures/captures/iosxe/c8000v-transport/trial-1/selected.cfg) contains only those changes, the port header and section delimiters. It differs from the candidate.

| Part of the test | What happened |
|---|---|
| Partner routes | Both reads included the VRF, route distinguisher, IPv4 and IPv6 families and all four import and export targets. The router rejected both BGP VPN family commands with explicit `unicast`. We did not test the shorter forms on this guest. |
| Monitoring | BGP retained the router ID and neighbor. The router rejected the BMP refresh timer, server and neighbor monitoring commands. The runner skipped all six commands inside the server section. |
| Topology | The CLI rejected the BGP link-state family, the OSPF instance and timer form and the IS-IS level 1 export. IS-IS level and metric style appeared on the second read only. The earlier [bare OSPF command](iosxe-handoff.md) also failed. |
| Forwarding | Both interface addresses appeared twice. The CLI reported `ip cef` as incomplete. It rejected global and port `mpls ip`, LDP selection and the forced LDP router ID. Neither `no shutdown` line appeared. The interface state was not measured. |

Of the 49 rows, 13 commands were rejected and 11 depended on rejected sections, so the runner skipped them. Two settings were absent and two differed between reads. The [saved results](../fixtures/captures/iosxe/c8000v-transport/trial-1/projection.txt) distinguish all of these cases. The causes remain open. This one software setup cannot establish which commands work on other packages or hardware. No routes or packets crossed a peer connection.

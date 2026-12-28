# IOS and autonomous IOS XE traffic engineering

Rosetta models classic IOS and autonomous IOS XE RSVP-TE global and Ethernet activation, link bandwidth, explicit IPv4 paths, tunnel bandwidth, autoroute announcements and numbered path options. The autonomous XE profile also supports selected SR-MPLS and OSPF statements and dynamic or named SR tunnel options. These statements remain outside the managed SD-WAN profile.

## Paths and ownership

```text
mpls traffic-eng tunnels
ip explicit-path name PARTNER
 next-address loose 198.51.100.1
 next-address strict 198.51.100.2
interface Tunnel34
 tunnel mode mpls traffic-eng
 tunnel destination 198.51.100.2
 tunnel mpls traffic-eng path-option 10 explicit name PARTNER
 tunnel mpls traffic-eng path-option 20 dynamic
```

The IOS [interarea example](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_te_path_setup/configuration/12-4t/mp-te-path-setup-12-4t-book/mp-te-interarea-tun.pdf#page=18) and [XE interarea guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/mpls/mpls/m_mp-te-interarea-tun_xe.html) place the hop type before the address. An omitted qualifier renders as strict. The list preserves the order of hops. A named path must resolve locally, and each path preference must be unique within its tunnel. See the [XE MPLS guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-te-enhance-xe.html) for bandwidth, signaling and tunnel prerequisites.

Only an explicit MPLS traffic-engineering mode assigns a tunnel to this extension. The parser recognizes this ownership even when a destination precedes the mode. It keeps GRE tunnels in the existing IP tunnel model. Ethernet bindings share the port definition. An absent unnumbered source and absent global activation for a selected path type surface in the unresolved reference report.

## Autonomous XE

- The [SR-MPLS guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-17/segrt-xe-17-book/m_intro-seg-routing.html) shows both a qualified command and a shorter context-help form for the label block. The model keeps their spelling distinct within the MPLS SR parent. Treat label ranges as release and hardware specific. A historical unindented example remains outside this grammar.
- [OSPF and SR-TE](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-16-8/segrt-xe-16-8-book.pdf#page=116) describe dynamic and explicit segment-routing path options. The tunnel mode alone does not specify a signaling method. Inspect each option.
- [OSPF remote LFA](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-ipfrr-lfa.html) uses global or area-specific MPLS-LDP repair. The address and decimal forms of an area identifier refer to the same area. The renderer emits one process stanza.

Treat these as partial configurations. Confirm the license, platform capabilities, IGP advertisements, loopbacks, label allocation, path resolution, failure behavior and bandwidth admission in a connected topology. A successful offline round trip cannot establish a working LSP.

## Catalyst 8000V 17.18.05 observations

The [first boot](../fixtures/captures/iosxe/c8000v-te/provenance.json) ended on a repeated enable prompt before any candidate was sent. After tightening factory prompt recognition, the [second run](../fixtures/captures/iosxe/c8000v-te/results.txt) recorded eight exact scoped matches and eleven CLI rejections. The [probe plan](../lab/c8000v/te.psv) gives the command and scope for each ID.

| Scope | Exact matches | Rejected on this image |
|---|---|---|
| Loopback and Ethernet | Two addresses and interface RSVP bandwidth | Interface TE activation |
| Global configuration | None | MPLS TE and SR-MPLS activation |
| OSPF process 120 | Router ID | Local and remote repair statements and SR-MPLS |
| Tunnel120 and Tunnel121 | Both unnumbered sources and destinations | Both TE modes, bandwidth and both dynamic path options |

The [proposed configuration](../fixtures/captures/iosxe/c8000v-te/candidate.cfg) round-trips offline. The [observed lines](../fixtures/captures/iosxe/c8000v-te/readback.cfg) retain both incomplete tunnels as native text. Rosetta models the [four non-tunnel matches](../fixtures/captures/iosxe/c8000v-te/baseline.json) separately and refuses to infer tunnel mode. A later rejection can depend on earlier failed prerequisites. This run cannot identify the cause or establish availability on another image, license or router. See the [isolated procedure](../lab/c8000v/README.md#traffic-engineering-on-autonomous-ios-xe).

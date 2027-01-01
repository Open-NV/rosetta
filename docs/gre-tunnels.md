# GRE tunnels and SONiC NVGRE

For Ethernet frames carried inside a Cisco tunnel, see [IOS XE Ethernet over GRE](iosxe-eogre.md). Both kinds of GRE can appear in the same router configuration.

A point-to-point tunnel carries inner addresses on its interface. The
`ip-tunnel` container stores the outer endpoints, explicit mode and supported
options. A source address and a source-interface reference are mutually
exclusive. A [whole-device check](device-check.md) reports a missing source
interface. A fragment can refer to an external definition. The renderer
keeps the source profile and refuses automatic profile conversion.

| Platform and reference | Native coverage |
|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/configuration/15-sy/ir-15-sy-book/ir-impl-tun.html) and [autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_ir-impl-tun-xe.html) | IPv4 GRE, interface or address source, explicit keepalive period and retries, path MTU discovery |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x.pdf#page=617) | IPv4 GRE service tunnel with a service VRF and explicit outer addresses. Check Manager ownership, underlay and tunnel-use policy separately. |
| [Nexus NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_ip_tunnels_9x.pdf#page=25) | IPv4 GRE with explicit `feature tunnel`. Device model, TCAM allocation and release support require verification. |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/gre-tunnels-overview/gre-tunnels-intro.html) | Encapsulation-only `tunnel-ip` with `tunnel mode gre ipv4 encap` and two IPv4 addresses. Decapsulation requires a different configuration. |
| [Arista EOS](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2149) | GRE with IPv4 transport, address or interface source and selected path MTU discovery. No keepalive mapping. |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) | `gre` and `ip6gre` transport with inner addresses, MTU, VRF, disable and description where present |
| [SONiC](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-nvgre-tunnel.yang) | CONFIG_DB endpoints, per-tunnel map names, VLAN 1–4094 and virtual subnet ID 0–16777214 |

The [IOS tunnel key](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/command/ir-cr-book/ir-t2.html) and
[VyOS GRE key](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/interface/parameters-key.xml.i)
identify a flow with an unsigned 32-bit number. These identifiers provide
no encryption or authentication. This subset supports them on IOS, IOS XE
autonomous and VyOS IPv4 GRE. It refuses a missing mode, malformed numeric
values, mixed outer address families, repeated parameters and ambiguous
NVGRE mappings. Multipoint GRE, DMVPN and tunnel protection are outside this
projection.

The SONiC [captured NVGRE rows](../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-nvgre-vsid.json)
matched the database. The tests replay those exact rows and reject references
to missing tunnel definitions. Check VLAN membership, underlay routes, path
MTU, fragmentation, failover, policy and hardware encapsulation on the target.
The standalone IOS keepalive fragment is still native-only because it omits
the tunnel endpoints and mode.

The [VyOS IPv4 GRE trial](../lab/vyos/gre/#captured-trial-1) matched five
committed statements and delivered three echo replies in each direction.
The Linux peer used a separate network namespace inside the same guest.
Independent implementations, an IPv6 underlay and path MTU behavior
still need separate verification.

## EOS coexistence checks

The [EOS IPv4 guide](https://www.arista.com/en/um-eos/eos-ipv4) lists GRE tunnel interfaces with VXLAN or MLAG as unsupported combinations. Rosetta preserves the input for review and reports each conflict in `check-device`. Validate the restriction against the target EOS release and platform. The check concerns the modeled GRE tunnel interface. It does not classify GRE mirroring, GRETAP or Geneve.

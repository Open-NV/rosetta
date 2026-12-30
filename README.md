# OpenNV Rosetta

Rosetta reads network configuration files, checks which settings it understands, and translates supported settings between network operating systems. For example, you can turn a Cisco IOS XE interface configuration into IOS XR commands.

**Pre-alpha.** Rosetta works offline. It writes configuration text and leaves your devices unchanged. Review the output and test it in a lab before deploying it.

OpenNV Rosetta is a fork of [NTC Rosetta](https://github.com/networktocode/ntc-rosetta) by **Network to Code**. [Credits](NOTICE) · [Apache 2.0 license](LICENSE)

## Try it offline

Install from source with Python 3.11 or newer.

```sh
git clone https://github.com/Open-NV/rosetta.git
cd rosetta
python3 -m venv .venv
.venv/bin/python -m pip install .
```

### Check a configuration

```sh
.venv/bin/rosetta audit eos examples/leaf.cfg
```

The report shows which sections Rosetta understands. All three sections in the [Arista EOS example](examples/leaf.cfg) are recognized.

### Translate an interface

Run this example with `.venv/bin/python` to convert an IOS XE loopback interface to IOS XR.

```python
from opennv_rosetta import parse, translate

config = """interface Loopback10
 description Lab router ID
 ip address 192.0.2.10 255.255.255.255
!
"""
model = parse("iosxe", config)
print(translate("iosxr", model))
```

Rosetta writes the address using IOS XR syntax.

```text
interface Loopback10
 description Lab router ID
 ipv4 address 192.0.2.10 255.255.255.255
!
```

## Supported operating systems

Use the name in the second column with the command line or Python. Cisco IOS XE has separate options for standalone and SD-WAN managed devices.

<!-- BEGIN OS TABLES -->
| Operating system | Rosetta name | Features with examples |
|---|---|---:|
| Cisco IOS | `ios` | 152 |
| Cisco IOS XE (standalone) | `iosxe` | 169 |
| Cisco IOS XE (SD-WAN managed) | `iosxe_sdwan` | 140 |
| Cisco NX-OS | `nxos` | 159 |
| Cisco IOS XR | `iosxr` | 153 |
| Arista EOS | `eos` | 153 |
| SONiC | `sonic` | 120 |
| VyOS | `vyos` | 144 |

## Supported features by operating system

Open a table to see which features Rosetta can read and write. Each has at least one tested configuration example. Some settings work only on their original system. Device testing varies by feature and software version.

<details>
<summary><strong>Cisco IOS</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Boot and upgrade · Configuration transactions · Event automation · Zero-touch provisioning · Licensing |
| API | NETCONF |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · sFlow · SPAN and ERSPAN · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Ethernet pause · Breakout and lanes · PoE · Chassis and stacking · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · VTP and DTP · Private VLAN · Bridging and FDB · STP · STP edge protection · Storm control · CDP · LLDP · Multichassis aggregation · Fabric extenders · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard · IPv6 first-hop security |
| IP | Global IPv4 routing · Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP HSRP · FHRP VRRP · FHRP GLBP · NAT44 · NAT64 and NPTv6 · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · Route reflection · RPKI · BGP monitoring · FlowSpec |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · Ethernet OAM |
| Overlay | GRE and IP tunnels · DMVPN and NHRP · LISP and fabric access |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · Firewall · Threat and content policy · MACsec policy · MACsec forwarding · IPsec and IKE · Remote access · TrustSec |
| Access | BNG and service policies |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED · TCAM and hardware profiles |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Voice and SIP |

[Examples and test results for Cisco IOS](inventory/platforms/ios.md)

</details>

<details>
<summary><strong>Cisco IOS XE (standalone)</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Boot and upgrade · Configuration transactions · Event automation · Zero-touch provisioning · Licensing |
| API | NETCONF · RESTCONF · gNMI and OpenConfig · Vendor APIs · Telemetry |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · SPAN and ERSPAN · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Ethernet pause · Breakout and lanes · PoE · Chassis and stacking · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · VTP and DTP · Private VLAN · Bridging and FDB · STP · STP edge protection · Storm control · CDP · LLDP · Multichassis aggregation · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard · IPv6 first-hop security |
| IP | Global IPv4 routing · Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · PREF64 router advertisements · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP HSRP · FHRP VRRP · FHRP GLBP · Anycast gateway · NAT44 · NAT64 and NPTv6 · Carrier-grade NAT · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · Route reflection · RPKI · BGP monitoring · FlowSpec · Link state |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · SR-MPLS · SRv6 · SR policy and PCEP · Ethernet OAM |
| Overlay | GRE and IP tunnels · DMVPN and NHRP · VXLAN · EVPN · EVPN multihoming · DC interconnect · LISP and fabric access · OTV |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · Firewall · Threat and content policy · MACsec policy · MACsec forwarding · IPsec and IKE · Remote access · TrustSec |
| Access | BNG and service policies |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED · Lossless Ethernet · TCAM and hardware profiles |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Voice and SIP · Application hosting |

[Examples and test results for Cisco IOS XE (standalone)](inventory/platforms/iosxe.md)

</details>

<details>
<summary><strong>Cisco IOS XE (SD-WAN managed)</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Event automation · Licensing |
| API | NETCONF · Telemetry |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · Active probes · Counters and thresholds |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Breakout and lanes · PoE · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · Bridging and FDB · STP · STP edge protection · CDP · LLDP · Port security · 802.1X and MAB |
| IP | Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP HSRP · FHRP VRRP · NAT44 · NAT64 and NPTv6 · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · Redistribution · Prefix sets · Community sets · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection |
| Multicast | IGMP and MLD · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · L2VPN · L3VPN · Ethernet OAM |
| Overlay | GRE and IP tunnels · LISP and fabric access |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · ACL bindings · Control-plane policing · Firewall · Threat and content policy · MACsec policy · MACsec forwarding · IPsec and IKE · Remote access · TrustSec |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED |
| SD-WAN | Mode and onboarding · Controller connections · Transport VPN · Management VPN · Service VPNs · OMP · TLOC extension · Overlay BFD · Application-aware routing · Central control policy · Localized policy · Device and feature templates · Configuration groups · Redundancy and topology · Application optimization · Service insertion · Endpoint tracking · Underlay transport limits · Device identity and location |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Voice and SIP · Application hosting · TLS inspection |

[Examples and test results for Cisco IOS XE (SD-WAN managed)](inventory/platforms/iosxe_sdwan.md)

</details>

<details>
<summary><strong>Cisco NX-OS</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Boot and upgrade · Event automation · Zero-touch provisioning · Licensing |
| API | NETCONF · RESTCONF · gNMI and OpenConfig · Vendor APIs · Telemetry |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · sFlow · SPAN and ERSPAN · Packet capture · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Ethernet pause · Breakout and lanes · PoE · Chassis and stacking · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · VTP and DTP · Private VLAN · Bridging and FDB · STP · STP edge protection · Storm control · CDP · LLDP · Multichassis aggregation · Fabric extenders · TRILL and FabricPath · Storage Ethernet · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard · IPv6 first-hop security |
| IP | IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP relay · DHCPv6 · FHRP HSRP · FHRP VRRP · FHRP GLBP · Anycast gateway · NAT44 · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · Route reflection · RPKI · BGP monitoring · Link state |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · SR-MPLS · SRv6 · SR policy and PCEP · Ethernet OAM |
| Overlay | GRE and IP tunnels · VXLAN · EVPN · EVPN multihoming · DC interconnect · LISP and fabric access · OTV |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · MACsec policy · MACsec forwarding · IPsec and IKE · TrustSec |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED · Lossless Ethernet · TCAM and hardware profiles |
| Platform | NX-OS feature activation |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Application hosting |

[Examples and test results for Cisco NX-OS](inventory/platforms/nxos.md)

</details>

<details>
<summary><strong>Cisco IOS XR</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Event automation · Zero-touch provisioning · Licensing |
| API | NETCONF · gNMI and OpenConfig · Vendor APIs · Telemetry |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · sFlow · SPAN and ERSPAN · Packet capture · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Ethernet pause · Breakout and lanes · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · Bridging and FDB · STP · STP edge protection · Storm control · CDP · LLDP · Multichassis aggregation · Fabric extenders · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard |
| IP | IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · FHRP HSRP · FHRP VRRP · Anycast gateway · NAT44 · NAT64 and NPTv6 · Carrier-grade NAT · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Routing Policy Language |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · Route reflection · RPKI · BGP monitoring · FlowSpec · Link state |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · SR-MPLS · SRv6 · SR policy and PCEP · Ethernet OAM |
| Overlay | GRE and IP tunnels · VXLAN · EVPN · EVPN multihoming · DC interconnect |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · MACsec policy · MACsec forwarding · IPsec and IKE · TrustSec |
| Access | BNG and service policies |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED · Lossless Ethernet · TCAM and hardware profiles |
| Platform | IOS XR hierarchy |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Application hosting |

[Examples and test results for Cisco IOS XR](inventory/platforms/iosxr.md)

</details>

<details>
<summary><strong>Arista EOS</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Boot and upgrade · Event automation |
| API | NETCONF · RESTCONF · gNMI and OpenConfig · Vendor APIs · Telemetry |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · sFlow · SPAN and ERSPAN · Packet capture · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Ethernet pause · Breakout and lanes · PoE · Chassis and stacking · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · Private VLAN · Bridging and FDB · STP · STP edge protection · Storm control · LLDP · Multichassis aggregation · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard · IPv6 first-hop security |
| IP | Global IPv4 routing · Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · PREF64 router advertisements · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP VRRP · Anycast gateway · NAT44 · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · Route reflection · RPKI · BGP monitoring · FlowSpec · Link state |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · SR-MPLS · SRv6 · SR policy and PCEP · Ethernet OAM |
| Overlay | GRE and IP tunnels · VXLAN · EVPN · EVPN multihoming · DC interconnect |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · MACsec policy · MACsec forwarding · IPsec and IKE |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED · Lossless Ethernet · TCAM and hardware profiles |
| Platform | EOS extensions |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Application hosting |

[Examples and test results for Arista EOS](inventory/platforms/eos.md)

</details>

<details>
<summary><strong>SONiC</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · Redundancy · Boot and upgrade · Configuration transactions · Event automation · Zero-touch provisioning |
| API | RESTCONF · gNMI and OpenConfig · Vendor APIs · Telemetry |
| Visibility | Syslog · SNMP · sFlow · SPAN and ERSPAN · Packet capture · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Breakout and lanes · Chassis and stacking · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · Bridging and FDB · STP · STP edge protection · Storm control · LLDP · Multichassis aggregation · Port security · 802.1X and MAB |
| IP | IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · FHRP VRRP · Anycast gateway · NAT44 |
| Routing | Static routes · ECMP and hashing · BFD · OSPFv2 · OSPF areas · OSPF convergence · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · Route reflection · BGP monitoring |
| Multicast | IGMP and MLD · PIM |
| Transport | MPLS forwarding · L3VPN · SRv6 |
| Overlay | GRE and IP tunnels · VXLAN · EVPN · EVPN multihoming |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · MACsec policy · MACsec forwarding |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED · Lossless Ethernet · TCAM and hardware profiles |
| Platform | SONiC persistence · SONiC ASIC namespaces · SONiC counter polling |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Application hosting |

[Examples and test results for SONiC](inventory/platforms/sonic.md)

</details>

<details>
<summary><strong>VyOS</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Boot and upgrade · Configuration transactions · Event automation |
| API | Vendor APIs · Telemetry |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · sFlow · SPAN and ERSPAN · Active probes · Counters and thresholds |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Ethernet pause · NIC offload · Hardware flow offload · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · Private VLAN · Bridging and FDB · STP · STP edge protection · CDP · LLDP · 802.1X and MAB · IPv6 first-hop security |
| IP | Global IPv4 routing · Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · PREF64 router advertisements · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP VRRP · Anycast gateway · NAT44 · NAT64 and NPTv6 · Carrier-grade NAT · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · Route reflection · RPKI · BGP monitoring · FlowSpec · Link state |
| Multicast | IGMP and MLD · Snooping · PIM |
| Transport | MPLS forwarding · LDP · L3VPN · SR-MPLS · SRv6 · SR policy and PCEP |
| Overlay | GRE and IP tunnels · DMVPN and NHRP · VXLAN · EVPN · EVPN multihoming · GENEVE and GRETAP |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · Firewall · Threat and content policy · MACsec policy · MACsec forwarding · IPsec and IKE · Remote access · WireGuard · OpenVPN and SSTP |
| Access | BNG and service policies |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED |
| Platform | VyOS configuration tree · VyOS VPP |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Application hosting |

[Examples and test results for VyOS](inventory/platforms/vyos.md)

</details>
<!-- END OS TABLES -->

## Documentation

[Usage and API guide](docs/project-guide.md) · [Configuration examples](fixtures/devices/) · [Device test results](inventory/qualification.md) · [Lab setup](lab/README.md) · [Contributing](CONTRIBUTING.md)

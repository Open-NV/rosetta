# OpenNV Rosetta

Rosetta checks network configuration files and translates supported settings between operating systems. The commands below work offline and leave your devices unchanged.

**Pre-alpha.** Review the output and test it in a lab before deploying it. See [what we’re testing first](inventory/common.md).

**Help test Rosetta with real production configs.** We developed and tested most features in virtual labs. [Try an authorized copy offline](#help-test-rosetta-on-real-networks) and [contribute a sanitized example](CONTRIBUTING.md#share-a-production-example). Tell us what worked, what changed or what Rosetta missed. Keep the original file private.

OpenNV Rosetta is a fork of [NTC Rosetta](https://github.com/networktocode/ntc-rosetta) by **Network to Code**. [Credits](NOTICE) · [Apache 2.0 license](LICENSE)

## Try it with Python 3.11 or newer

```sh
git clone https://github.com/Open-NV/rosetta.git
cd rosetta
python3 -m venv .venv
.venv/bin/python -m pip install .
```

### 1. Raw configuration → OpenConfig JSON

Start with [two Arista EOS commands](examples/eos-system.cfg).

```text
hostname leaf-01
ip domain-name lab.example
```

```sh
.venv/bin/rosetta parse eos examples/eos-system.cfg --openconfig > system.json
cat system.json
```

```json
{
  "openconfig-system:system": {
    "config": {
      "hostname": "leaf-01",
      "domain-name": "lab.example"
    }
  }
}
```

### 2. OpenConfig JSON → raw configuration

Use the `system.json` from step 1 to recreate the EOS commands.

```sh
.venv/bin/rosetta translate eos system.json --openconfig
```

```text
hostname leaf-01
ip domain-name lab.example
```

### 3. Cisco IOS XE → OpenConfig JSON → Cisco IOS XR

**Before · [IOS XE](examples/iosxe-loopback.cfg)**

```text
interface Loopback10
 description Lab router ID
 ip address 192.0.2.10 255.255.255.255
!
```

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-loopback.cfg --openconfig > loopback.json
cat loopback.json
```

**OpenConfig JSON from IOS XE**

```json
{
  "openconfig-interfaces:interfaces": {
    "interface": [{
      "name": "Loopback10",
      "config": {
        "name": "Loopback10",
        "type": "iana-if-type:softwareLoopback",
        "description": "Lab router ID"
      },
      "subinterfaces": {
        "subinterface": [{
          "index": 0,
          "config": { "index": 0 },
          "openconfig-if-ip:ipv4": {
            "addresses": {
              "address": [{
                "ip": "192.0.2.10",
                "config": { "ip": "192.0.2.10", "prefix-length": 32 }
              }]
            }
          }
        }]
      }
    }]
  }
}
```

```sh
.venv/bin/rosetta translate iosxr loopback.json --openconfig > iosxr.cfg
cat iosxr.cfg
```

**After · IOS XR**

```text
interface Loopback10
 description Lab router ID
 ipv4 address 192.0.2.10 255.255.255.255
!
```

IOS XR uses `ipv4 address` where IOS XE uses `ip address`. To check that the settings stayed the same, parse the result and compare the JSON. A match produces no output.

```sh
.venv/bin/rosetta parse iosxr iosxr.cfg --openconfig > iosxr.json
diff -u loopback.json iosxr.json
```

<details>
<summary>Show the OpenConfig JSON read back from the IOS XR commands</summary>

```json
{
  "openconfig-interfaces:interfaces": {
    "interface": [{
      "name": "Loopback10",
      "config": {
        "name": "Loopback10",
        "type": "iana-if-type:softwareLoopback",
        "description": "Lab router ID"
      },
      "subinterfaces": {
        "subinterface": [{
          "index": 0,
          "config": { "index": 0 },
          "openconfig-if-ip:ipv4": {
            "addresses": {
              "address": [{
                "ip": "192.0.2.10",
                "config": { "ip": "192.0.2.10", "prefix-length": 32 }
              }]
            }
          }
        }]
      }
    }]
  }
}
```

</details>

Try [a BGP neighbor on EOS or VyOS](docs/openconfig-bgp.md), [a tagged IOS XE link on EOS](docs/openconfig.md#move-a-tagged-ethernet-link-from-ios-xe-to-eos) or [an EOS VLAN trunk on SONiC](docs/openconfig.md#move-a-switched-trunk-from-eos-to-sonic). Omit `--openconfig` on both commands to use Rosetta’s broader network model.

## Help test Rosetta on real networks

For <!-- BEGIN LAB COUNTS -->[166 of 212 feature families](inventory/qualification.md), we confirmed that a virtual device kept at least one setting. We checked traffic forwarding for 46.<!-- END LAB COUNTS --> A test on one OS covers only the settings we tried. We especially need examples from Cisco IOS, NX-OS, IOS XR and SD-WAN managed IOS XE. For [MACsec](docs/openconfig-macsec.md#what-happened-without-keys), tell us whether you checked the settings or also verified encryption on the wire.

**Test locally.** Use a copy you have permission to test. Keep the file and report outside the repository. For an Arista EOS file in the parent directory, run the command below. For another OS, replace `eos` with its [Rosetta name](#supported-operating-systems).

```sh
.venv/bin/rosetta audit eos ../leaf.cfg
```

[Review the report](docs/audit.md#what-to-do-if-the-file-is-unsupported) for commands Rosetta missed. A clean report means Rosetta could read and recreate the settings it checked. It cannot tell you whether a device will behave as expected.

**[Share a sanitized example](CONTRIBUTING.md#share-a-production-example).** Use the short template to tell us the device model, OS version, what you expected and what happened. Include only the lines needed to reproduce it. For example, if Rosetta dropped a VLAN from a trunk, show the original and resulting VLAN lists. We can turn your example into an automated test. No coding required.

**Keep full configs, audit reports, secrets and identifying details private.**

## Supported operating systems

Use the Rosetta name as the OS argument in each command. For SONiC, use `sonic` for CONFIG_DB JSON or [read the database and routing files together](docs/sonic-split.md).

<!-- BEGIN OS TABLES -->
| Operating system | Rosetta name | Features with examples |
|---|---|---:|
| Cisco IOS | `ios` | 156 |
| Cisco IOS XE (standalone) | `iosxe` | 173 |
| Cisco IOS XE (SD-WAN managed) | `iosxe_sdwan` | 146 |
| Cisco NX-OS | `nxos` | 160 |
| Cisco IOS XR | `iosxr` | 159 |
| Arista EOS | `eos` | 156 |
| SONiC | `sonic` | 124 |
| VyOS | `vyos` | 144 |

## Supported features by operating system

Open a table to see what Rosetta can read and write for that OS. Each entry has at least one example that passes offline tests. Other options, translation to another OS and behavior on a device may still need testing.

<details>
<summary><strong>Cisco IOS</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Boot and upgrade · Configuration transactions · Event automation · Zero-touch provisioning · Licensing |
| API | NETCONF |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · sFlow · SPAN and ERSPAN · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Ethernet pause · Breakout and lanes · PoE · Chassis and stacking · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · VTP and DTP · Private VLAN · Bridging and FDB · STP · [STP port guards](docs/openconfig-stp.md) · [Cisco REP](docs/cisco-rep.md) · Storm control · [CDP and outgoing filters](docs/cdp-filters.md) · LLDP · Multichassis aggregation · Fabric extenders · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard · IPv6 first-hop security |
| IP | Global IPv4 routing · Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP HSRP · FHRP VRRP · FHRP GLBP · [NAT44 and rule checks](docs/nat44.md#test-which-address-a-new-connection-would-use) · NAT64 and NPTv6 · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · [Route reflection](docs/openconfig-bgp-reflection.md) · RPKI · BGP monitoring · FlowSpec |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · Ethernet OAM |
| Overlay | GRE and IP tunnels · DMVPN and NHRP · [Campus VXLAN border and control plane](docs/ios-campus.md) · [LISP ingress settings](docs/lisp-itr.md) |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · Firewall · Threat and content policy · MACsec policy · MACsec forwarding · IPsec and IKE · Remote access · TrustSec |
| Access | BNG and service policies |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED · [10G link pause](docs/ethernet-pause.md) · TCAM and hardware profiles |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Voice and SIP · [IR800 application hosting](docs/ios-ir800.md) |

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
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · VTP and DTP · Private VLAN · Bridging and FDB · STP · [STP port guards](docs/openconfig-stp.md) · [Cisco REP](docs/cisco-rep.md) · Storm control · [CDP and outgoing filters](docs/cdp-filters.md) · LLDP · Multichassis aggregation · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard · IPv6 first-hop security |
| IP | Global IPv4 routing · Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · PREF64 router advertisements · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP HSRP · FHRP VRRP · FHRP GLBP · Anycast gateway · [NAT44 and rule checks](docs/nat44.md#test-which-address-a-new-connection-would-use) · NAT64 and NPTv6 · Carrier-grade NAT · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · [Route reflection](docs/openconfig-bgp-reflection.md) · RPKI · BGP monitoring · FlowSpec · Link state |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · SR-MPLS · SRv6 · SR policy and PCEP · Ethernet OAM |
| Overlay | [Routed GRE and Ethernet over GRE](docs/iosxe-eogre.md) · DMVPN and NHRP · VXLAN · EVPN · EVPN multihoming · DC interconnect · [LISP ingress settings](docs/lisp-itr.md) · OTV |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · Firewall · Threat and content policy · MACsec policy · MACsec forwarding · IPsec and IKE · Remote access · TrustSec |
| Access | BNG and service policies |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED · [Link pause](docs/ethernet-pause.md) · TCAM and hardware profiles |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Voice and SIP · Application hosting · [TLS proxy (Manager-enrolled SD-Routing only)](docs/xe-sd-routing-scope.md) · [AppNav-XE and WAAS](docs/appnav.md) · [UTD traffic redirection (offline only)](docs/iosxe-utd-service.md) |

[Examples and test results for Cisco IOS XE (standalone)](inventory/platforms/iosxe.md)

</details>

<details>
<summary><strong>Cisco IOS XE (SD-WAN managed)</strong></summary>

| Area | Features |
|---|---|
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Boot and upgrade · Event automation · Zero-touch provisioning · Licensing |
| API | NETCONF · Telemetry |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · Active probes · Counters and thresholds |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · [Gigabit Ethernet pause advertisement](docs/ethernet-controls.md#ethernet-pause) · Breakout and lanes · PoE · [Ethernet link tracking](docs/cisco-link-tracking.md) · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · [Protected switchports on SM-X modules](docs/port-isolation.md) · Bridging and FDB · STP · [STP port guards](docs/openconfig-stp.md) · CDP · LLDP · Port security · 802.1X and MAB |
| IP | Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP HSRP · FHRP VRRP · [NAT44](docs/nat44.md#platform-coverage) · NAT64 and NPTv6 · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · Redistribution · Prefix sets · Community sets · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection |
| Multicast | IGMP and MLD · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · L2VPN · L3VPN · Ethernet OAM |
| Overlay | GRE and IP tunnels · [LISP route advertisement](docs/sdwan-transport.md) |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · ACL bindings · Control-plane policing · Firewall · Threat and content policy · MACsec policy · MACsec forwarding · IPsec and IKE · Remote access · TrustSec |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED |
| SD-WAN | Mode and onboarding · Controller connections · Transport VPN · Management VPN · Service VPNs · OMP · TLOC extension · Overlay BFD · Application-aware routing · Central control policy · Localized policy · Device and feature templates · Configuration groups · Secure internet gateway routes and backup tunnels · Redundancy and topology · AppQoE · [WAAS interception](docs/appnav.md) · Endpoint tracking · Underlay transport limits · Device identity and location |
| Scale | Device resource behavior · Failure and upgrade behavior |
| Services | Voice and SIP · Application hosting · TLS inspection · Service insertion |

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
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · VTP and DTP · Private VLAN · Bridging and FDB · STP · [STP port guards](docs/openconfig-stp.md) · Storm control · CDP · LLDP · Multichassis aggregation · Fabric extenders · TRILL and FabricPath · Storage Ethernet · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard · IPv6 first-hop security |
| IP | IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP relay · DHCPv6 · FHRP HSRP · FHRP VRRP · FHRP GLBP · Anycast gateway · [NAT44](docs/nat44.md#platform-coverage) · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · [Route reflection](docs/openconfig-bgp-reflection.md) · RPKI · BGP monitoring · Link state |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · SR-MPLS · SRv6 · SR policy and PCEP · Ethernet OAM |
| Overlay | GRE and IP tunnels · [VXLAN](docs/eos-vxlan.md#move-static-vxlan-between-nexus-and-arista) · EVPN · EVPN multihoming · DC interconnect · [Nexus 7000 LISP ingress settings](docs/lisp-itr.md) · OTV · GENEVE hardware setting |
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
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Firmware upgrades and line card restart settings · Event automation · Zero-touch provisioning · Licensing |
| API | NETCONF · gNMI and OpenConfig · Vendor APIs · Telemetry |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · sFlow · SPAN and ERSPAN · Packet capture · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Ethernet pause · Breakout and lanes · Chassis power and line cards · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · [Bridge port isolation and E-Tree](docs/xr-etree.md) · Bridging and FDB · STP · STP edge protection · Storm control · CDP · LLDP · Multichassis aggregation · Fabric extenders · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard · IPv6 router advertisement filtering |
| IP | IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · FHRP HSRP · FHRP VRRP · Anycast gateway · [NAT44](docs/nat44.md#platform-coverage) · NAT64 and NPTv6 · Carrier-grade NAT · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · EIGRP · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Routing Policy Language |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · [Route reflection](docs/openconfig-bgp-reflection.md) · RPKI · BGP monitoring · FlowSpec · Link state |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · SR-MPLS · SRv6 · SR policy and PCEP · Ethernet OAM |
| Overlay | GRE and IP tunnels · VXLAN · EVPN · EVPN multihoming · DC interconnect · [ASR 9000 LISP mappings and filters](docs/xr-lisp.md) |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · [ASR 9000 NAT44 TCP sequence checks and return filters](docs/iosxr-cgn-firewall.md) · MACsec policy · MACsec forwarding · IPsec and IKE · TrustSec |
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
| System | Hostname · Domain and resolver · Banners · Clock · NTP · PTP and SyncE · Management VRF · Console and VTY · Local users and RBAC · AAA method lists · RADIUS · TACACS+ · SSH · TLS and trust · File services · Redundancy · Boot and upgrade · Event automation · [MACsec license removal](docs/eos-licensing.md) |
| API | NETCONF · RESTCONF · gNMI and OpenConfig · Vendor APIs · Telemetry |
| Visibility | Syslog · SNMP · NetFlow and IPFIX · sFlow · SPAN and ERSPAN · Packet capture · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Ethernet pause · Breakout and lanes · PoE · Chassis and stacking · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · QinQ and EVC · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · Private VLAN · Bridging and FDB · STP · [STP port guards](docs/openconfig-stp.md) · Storm control · LLDP · Multichassis aggregation · [iSCSI application priorities](docs/eos-dcbx.md) · Port security · 802.1X and MAB · DHCP snooping · ARP inspection and IP source guard · IPv6 first-hop security · DirectFlow |
| IP | Global IPv4 routing · Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · PREF64 router advertisements · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP VRRP · Anycast gateway · [NAT44](docs/nat44.md#platform-coverage) · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · [Route reflection](docs/openconfig-bgp-reflection.md) · RPKI · BGP monitoring · FlowSpec · Link state |
| Multicast | IGMP and MLD · Snooping · PIM · MSDP and anycast RP · VPN multicast |
| Transport | MPLS forwarding · LDP · RSVP-TE · L2VPN · VPLS · L3VPN · SR-MPLS · SRv6 · SR policy and PCEP · Ethernet OAM |
| Overlay | GRE and IP tunnels · [VXLAN](docs/eos-vxlan.md#move-static-vxlan-between-nexus-and-arista) · EVPN · EVPN multihoming · DC interconnect |
| Security | Standard IPv4 ACLs · Extended IPv4 ACLs · IPv6 ACLs · MAC ACLs · ACL bindings · Control-plane policing · MACsec policy · MACsec forwarding · IPsec and IKE |
| QoS | Classification · Marking and trust · Policing · Shaping and scheduling · Buffers and WRED · [DCBX, ETS and priority flow control](docs/eos-dcbx.md) · TCAM and hardware profiles |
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
| API | [Optional NETCONF server startup](docs/sonic-netconf.md) · RESTCONF · gNMI and OpenConfig · Vendor APIs · Telemetry |
| Visibility | Syslog · SNMP · sFlow · SPAN and ERSPAN · Packet capture · Active probes · Counters and thresholds · Environmental alarms |
| Interfaces | Ethernet identity · Administrative state · Frame size · Port speed and duplex · Optics and PHY · Breakout and lanes · Chassis and stacking · Link detection · Loopback · Ethernet WAN · Routed Ethernet · 802.1Q subinterfaces · Port aggregation · LACP |
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · Bridging and FDB · STP · STP edge protection · Storm control · LLDP · Multichassis aggregation · Port security · 802.1X and MAB · [Static IPv6 router advertisement and DHCPv6 filters](lab/sonic/first_hop/README.md) |
| IP | IPv4 addressing · IPv6 addressing · Neighbor discovery · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · FHRP VRRP · Anycast gateway · [NAT44](docs/nat44.md#platform-coverage) · MTU and TTL exception rates |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · OSPFv2 · OSPF areas · OSPF convergence · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · [Route reflection](docs/openconfig-bgp-reflection.md) · BGP monitoring |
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
| Switching | VLAN database · Access VLAN · Trunk VLANs · SVI and IRB · [Bridge port isolation and local proxy ARP](docs/port-isolation.md) · Bridging and FDB · STP · STP edge protection · CDP · LLDP · 802.1X and MAB · IPv6 first-hop security |
| IP | Global IPv4 routing · Global IPv6 unicast routing · IPv4 addressing · IPv6 addressing · Neighbor discovery · PREF64 router advertisements · VRF and route leaking · DHCP server · DHCP relay · DHCPv6 · DNS proxy and forwarding · FHRP VRRP · Anycast gateway · [NAT44](docs/nat44.md#platform-coverage) · NAT64 and NPTv6 · Carrier-grade NAT · Reverse path validation · ICMP and path discovery |
| Routing | Static routes · Policy-based routing · ECMP and hashing · BFD · RIP and RIPng · OSPFv2 · OSPFv3 · OSPF areas · OSPF convergence · IS-IS · IGP fast reroute · Redistribution · Prefix sets · Community sets · BGP large communities · AS path lists · Route maps |
| BGP | Instance and AS · Neighbors · Templates · Address families · Session protection · Timers and restart · Policy attachment · Prefix limits · Origination · Path selection · [Route reflection](docs/openconfig-bgp-reflection.md) · RPKI · BGP monitoring · FlowSpec · Link state |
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

[Python example](docs/project-guide.md#translate-with-python) · [Usage and API guide](docs/project-guide.md) · [Configuration examples](fixtures/devices/) · [Device test results](inventory/qualification.md) · [Lab setup](lab/README.md) · [Contributing](CONTRIBUTING.md)

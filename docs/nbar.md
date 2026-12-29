# IOS NBAR protocol discovery

This bounded per-interface setting records classic IOS and autonomous IOS XE `ip nbar protocol-discovery` enable/disable state on physical Ethernet interfaces. The Cisco IOS command reference documents `ip nbar protocol-discovery` and the explicit `no ip nbar protocol-discovery` form, with traffic discovery disabled by default. Cisco documents the interface command and per-interface protocol statistics in the IOS XE configuration guide. NBAR protocol discovery classifies supported application traffic and gathers statistics; it does not itself filter traffic or implement full AVC, intrusion prevention, or content policy.

The model accepts only the unqualified enable/disable forms. Cisco documents `ipv4` and `ipv6` keywords for older IOS and IOS XE, and the IOS XE 26 guide says those keywords are deprecated starting in Cupertino 17.10.1. NBAR support depends on interface type, image, release, and hardware. The projection is limited to physical Ethernet interface rows and makes no generic hardware capability claim. VLAN configuration context, logical interfaces, subinterfaces, service-policy attachment, custom protocol definitions, protocol packs, and statistics are out of scope.

The existing `ios-nbar-discovery` hardware case remains its own bounded example. IOSv AVC is excluded. This projection does not make an IOSv claim. Running `show ip nbar protocol-discovery interface <Ethernet-interface>` can verify observed protocol statistics after controlled traffic, but a configured flag does not establish traffic classification or counter behavior.

## Candidate review

The optional interface boolean `nbar-protocol-discovery` distinguishes an
explicit disable from an omitted setting. The renderer places the command
inside the corresponding Ethernet stanza. A switchport, subinterface or
non-IOS target requires separate review. On suitable hardware, compare
`show ip nbar protocol-discovery` counters against known application flows,
record the protocol pack and measure CPU utilization with discovery enabled.

## Sources

- [Cisco IOS Quality of Service Solutions Command Reference: `ip nbar protocol-discovery`](https://www.cisco.com/c/en/us/td/docs/ios/qos/command/reference/qos_book/qos_i1.html) documents both command forms, interface mode, disabled default, and example syntax.
- [Cisco IOS XE 26 Quality of Service Configuration Guide: Enabling Protocol Discovery](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/quality-of-service/quality-of-service/m_nbar-protocl-discvry-0.html) documents interface enablement, per-interface statistics and the 17.10.1 keyword deprecation.
- [Cisco IOS XE 3S NBAR guide: Enabling Protocol Discovery](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_nbar/configuration/xe-3s/Enabling_Protocol_Discovery.html) provides protocol-discovery restrictions and interface-scoped examples.

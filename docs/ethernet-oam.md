# Ethernet OAM typed subset

This projection keeps Ethernet Link OAM, IEEE Connectivity Fault Management, and EOS link-fault signaling in separate profile-specific shapes. Configuration acceptance does not establish a compatible peer, supported hardware, operational discovery, or service continuity.

The following examples are covered.

- IOS 15M&T interface Ethernet OAM with explicit active or passive mode.
- IOS XE service-provider CFM with IEEE and global activation, one domain, a VLAN service, and an interval.
- Managed IOS XE 17.4.1a-qualified passive Ethernet OAM on an interface.
- Managed IOS XE Catalyst SD-WAN 17.4.1a-qualified Ethernet CFM on GigabitEthernet, with a down MEP, EVC/VLAN maintenance association, continuity checks, and all-defect alarm reporting.
- NX-OS Nexus 7000 interface OAM mode, active or passive.
- IOS XR CFM domain, down-MEP service, continuity-check, and local interface MEP.
- EOS Link Fault Signaling profile with symbol-error action, frame or seconds period, threshold, recovery time, and interface profile binding.

See [Cisco IOS 15M&T Ethernet OAM](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cether/configuration/15-mt/ce-15-mt-book/ce-oam.html), [Cisco IOS XE CFM](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/application-services/application-services/m_ce-cfm-0.html), [Cisco SD-WAN qualified CFM commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cfm-commands.html), [Cisco Nexus 7000 Ethernet OAM mode](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/interfaces/command/cisco_nexus7000_interfaces_command_ref.pdf#page=156), [Cisco IOS XR 7.9 NCS 5500 Ethernet OAM](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/interfaces/710x/b-interfaces-hardware-component-cg-ncs5500-710x/configuring-ethernet-oam.html), and [Arista EOS Ethernet Ports](https://www.arista.com/en/um-eos/eos-ethernet-ports).

The managed CFM subset follows Cisco's cEdge configuration guide and qualified CLI reference. Cisco lists CFM support on GigabitEthernet interfaces, with down MEPs, and identifies the feature in IOS XE Catalyst SD-WAN 17.4.1a and vManage 20.4.1. The modeled service uses an EVC and VLAN with `direction down`. Interface MEP identifiers are limited to the documented 1–8191 range. The example reports all listed defect alarms. UP MEPs, MIPs, other service forms, and other profiles are outside this adapter. CFM is authored through a Cisco SD-WAN Manager CLI template, and a matching remote endpoint is required for operational validation. See [Cisco cEdge Ethernet CFM](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book/ethernet-cfm-support-cedge.html) and the [qualified CFM command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cfm-commands.html).

The device-level presence container uses uniquely keyed `cfm-domain`, nested `service`, `lfs-profile`, and `oam-port` lists. Render global profile definitions before interface profile references and route `interface_names` plus `interface_lines` through the normal interface renderer.

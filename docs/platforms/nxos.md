# Cisco NX-OS

## Scope and release boundaries

NX-OS examples target Nexus 9000-style configuration. Nexus families and line cards differ. Check command availability, forwarding behavior and licensing against the exact model and NX-OS release.

## Lab constraints

Nexus 9000v supports NX-OS control-plane and configuration exercises. Physical ASIC, optics, line-card, scale and hardware feature behavior need supported hardware. Validate vPC in a supported physical deployment. MACsec requires supported physical hardware and compatible peers. Confirm the platform matrix.

## Documented syntax variations

NX-OS uses feature activation for services such as BGP, OSPF and MACsec. Interface mode and feature support vary across Nexus generations. MKA-based MACsec, port-channel member restrictions and supported line cards depend on platform and release.

## Cisco source references

- [Nexus 9000 NX-OS 10.7 MACsec](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html)
- [Nexus 9000 NX-OS 10.6 MACsec limitations](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x.pdf#page=655)
- [Catalyst 9000 EtherChannel guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/etherchannel/etherchannel-configuration-guide/m_ethernetchannel.html)


## Additional Cisco references

- [NX-OS 10.7 802.1X guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-8021x.html)
- [NX-OS 10.7 DHCP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html)
- [NX-OS 10.7 programmable telemetry](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html)
- [NX-OS 10.7 system management](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-simple_network_management_protocol.html)

## Fixture coverage

The matching `fixtures/research/nxos.json` file contains 30 original, synthetic CLI fragments. Values use documentation/example ranges, key and community fields use explicit lab placeholders. Every record states its scope and dependencies.

## Nexus 9300v Lite 10.7(x)

The [Lite feature table](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/features-supported.html) documents VLANs and trunks, LACP and port channels, RST, LLDP, CDP, SVIs, subinterfaces, HSRP, OSPFv2/v3, IS-IS, BGP and MP-BGP, ECMP, PIM-SM, MPLS, VXLAN EVPN and selected multichassis and multi-site functions. It also lists TACACS+, programmable interfaces and telemetry including NX-API, RESTCONF, NETCONF and gNMI. Check the broadcast limitations on multicast and IS-IS. The table explicitly excludes IPsec. It provides no MACsec forwarding qualification. Treat the [CML 9500v results](https://developer.cisco.com/docs/modeling-labs/nx-os-9000/) as separate evidence.

The [resource table](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/n9300v-and-n9500v-lite-nx-os-image.html) gives a basic boot minimum of 4.5 GB and two vCPUs, with 8 GB recommended. The [KVM workflow](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9000v-deployment/n9000v-deployment-workflow-for-kvm-qemu.html) requires KVM acceleration. A successful trial under software emulation would apply only to those specific observations.

# VyOS

VyOS is a router operating system with a schema-validated hierarchical configuration tree. Native configuration is expressed as `set` commands and committed through the VyOS CLI; the generated fixtures are snippets, not complete bootable configurations. VyOS release branches can change node names, defaults and feature availability, so bind any fixture to the documentation for the target release (rolling docs are not a stable compatibility promise).

## Lab and validation constraints

- VyOS virtual images are well suited to routing, policy and configuration tests. They do not model physical NIC capabilities, switch ASIC behavior, transceiver support, or all offload behavior; use the actual platform for hardware-sensitive validation.
- Features depend on image version, kernel, FRR and available interface drivers. Interface names and link relationships must exist in the lab. Verify `commit` on the exact image and check generated FRR/kernel state.
- The current rolling docs include a native MACsec interface tree. MACsec still requires compatible Linux driver/kernel support and a suitable peer; validate cipher, MKA/static-key behavior and interface binding on the chosen image. The fixture uses deliberately synthetic keys.
- New firewall syntax and older firewall trees differ between releases. The examples use the current firewall tree and label release scope; do not assume a rolling configuration is accepted by an older LTS image.

## Native configuration examples

[`fixtures/research/vyos.json`](../../fixtures/research/vyos.json) contains 30 CLI fragments for Ethernet, VLAN/bridge, bond, VRF, static routes, OSPF/OSPFv3, IS-IS, BFD, BGP and policy, VRRP, firewall/NAT, DHCP relay/server, DNS, NTP, SNMP, LLDP, VXLAN, WireGuard and MACsec. Cryptographic fields use explicit placeholders and need lab values before commit. Every fixture has a direct documentation source and an assumption string describing release and dependencies.

## Sources

- [VyOS CLI](https://docs.vyos.io/en/rolling/cli.html)
- [VyOS Ethernet interfaces](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)
- [VyOS bridges](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html)
- [VyOS interface configuration index](https://docs.vyos.io/en/rolling/configuration/interfaces/)
- [VyOS BGP](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)
- [VyOS firewall](https://docs.vyos.io/en/rolling/configuration/firewall/)
- [VyOS MACsec](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html)
- [VyOS high availability and VRRP](https://docs.vyos.io/en/rolling/configuration/highavailability/index.html)
- [VyOS DHCP relay, including DHCPv6 relay](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html)
- [VyOS VRF](https://docs.vyos.io/en/rolling/configuration/vrf/)

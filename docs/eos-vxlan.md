# EOS VXLAN and EVPN fabric subset

This subset models EOS VXLAN interfaces with a loopback source, optional UDP port, one-to-one VLAN/VNI mappings, and static head-end-replication flood lists. A global virtual-router MAC can be paired with IPv4 virtual gateway addresses on VLAN interfaces. Ethernet segments support a static ESI, ES-import route target, and optional single-active redundancy. BGP VLAN MAC-VRF policies support RD, one `route-target both` value, and `redistribute learned`.

The projection does not own global VLAN definitions, interface headers, ordinary interface IP settings, BGP headers, EVPN address-family settings, or neighbor configuration. A static flood list is the documented VXLAN flood-list mechanism; it does not represent dynamically learned EVPN flood state. BGP VLAN policies must refer to VLANs with a VXLAN VNI mapping. One device-wide virtual-router MAC is used for all modeled VARP addresses.

The syntax follows the Arista EOS 4.37 VXLAN configuration and command guides, the EOS sample configuration MAC-VRF examples, and the VARP command guide.

- [VXLAN configuration and EVPN multihoming](https://www.arista.com/en/um-eos/eos-vxlan-configuration)
- [VXLAN commands](https://www.arista.com/en/um-eos/eos-vxlan-commands)
- [EOS sample configurations](https://www.arista.com/en/um-eos/eos-sample-configurations)
- [VRRP and VARP commands](https://www.arista.com/en/um-eos/eos-vrrp-and-varp)

These examples are documentation-grounded configuration candidates. Hardware support, peer consistency, forwarding, and operational state require target-platform validation.

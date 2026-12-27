# Cisco IOS (classic)

## Scope and release boundaries

Classic IOS spans multiple 15M&T releases. Examples use broadly established IOS 15M&T CLI forms. Verify the exact image, feature set, interface naming and command availability against the target hardware and release.

## Lab constraints

IOSv supports basic routed CLI configuration for features present in its image. Catalyst switching ASIC behavior needs a matching switch platform. VLAN/SVI, EtherChannel, full QoS, crypto/MACsec and other hardware-dependent behavior need a supported physical platform or specifically qualified virtual image. Check Cisco Feature Navigator and the platform release notes.

## Documented syntax variations

Classic IOS commonly uses `router bgp ASN` with IPv4 unicast implicit in older syntax. Later releases support explicit address-family configuration. IOS XE shares much of the CLI and follows separate release documentation. Interface names and feature support vary by model.

## Cisco source references

- [IOS BGP and routing policy](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-mt/irg-15-mt-book.pdf#page=152)
- [IPv4 ACLs on IOS 15.2](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_4_e/configuration_guide/b_1524e_consolidated_2960xr_cg/b_1524e_consolidated_2960xr_cg_chapter_01100000.pdf#page=33)
- [Catalyst 2960 trunks](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_2_e/configuration/guide/b_1522e_2960_2960c_2960s_2960sf_2960p_cg/m_1522e_vlan_trunk_2960s_cg.html)
- [Catalyst 2960-X authentication](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/security/configuration_guide/b_sec_1522e_2960x_cg/b_sec_1522e_2960x_cg_chapter_010000.pdf#page=88)
- [Flexible NetFlow](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/fnf/configuration_guide/b_fnf_1522e_2960x_cg.pdf#page=38)
- [IOS DHCP server examples](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-s/dhcp-15-s-book.pdf#page=66)

## Fixture coverage

The [classic IOS examples](../../fixtures/research/ios.json) use router and switch guides from several IOS trains. Each source describes the relevant command family. Verify optional syntax and dependencies on the selected SKU, train and feature license. An IOSv router cannot establish IOSvL2 access-port behavior.

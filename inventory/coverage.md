# Offline fixture coverage

Each typed vector supplies independent expected YANG data. Each research case carries a reference URL and the author's assumptions. The research column counts curated fragments. The strict column counts how many of those fragments also pass full typed parse and render. Candidate only means the IOS XR session reader separately preserved one plain final commit and round-tripped the candidate. Those sessions are excluded from the strict column. Other examples exercise native syntax inspection and rejection by strict mode. No offline case establishes device acceptance.

The [per-feature matrix](matrix.csv) identifies native cases and test gaps by platform. Each example has one primary objective. A blank cell means no primary fixture of that kind. Incidental commands and tests of a related feature do not qualify the whole family. The lab plan column uses the [inventory legend](README.md). Image references give the source lines in [virtual-evidence.psv](virtual-evidence.psv). Read each image separately. Vendor-published results, documented support, caveats, exclusions and local readbacks have different meanings. Missing evidence leaves the question open.

| Profile | Typed vectors | Research | Strict | Candidate only | Research topics |
|---|---:|---:|---:|---:|---:|
| ios | [59](../fixtures/typed/ios.json) | [30](../fixtures/research/ios.json) | 5 | 0 | 19 |
| iosxe | [63](../fixtures/typed/iosxe.json) | [30](../fixtures/research/iosxe.json) | 6 | 0 | 20 |
| iosxe_sdwan | [36](../fixtures/typed/iosxe_sdwan.json) | [30](../fixtures/research/iosxe_sdwan.json) | 6 | 0 | 13 |
| nxos | [69](../fixtures/typed/nxos.json) | [30](../fixtures/research/nxos.json) | 11 | 0 | 18 |
| iosxr | [34](../fixtures/typed/iosxr.json) | [30](../fixtures/research/iosxr.json) | 0 | 7 | 19 |
| eos | [51](../fixtures/typed/eos.json) | [31](../fixtures/research/eos.json) | 11 | 0 | 31 |
| sonic | [33](../fixtures/typed/sonic.json) | [30](../fixtures/research/sonic.json) | 5 | 0 | 30 |
| vyos | [29](../fixtures/typed/vyos.json) | [30](../fixtures/research/vyos.json) | 5 | 0 | 29 |

## ios

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| ios-static-route | routing-static | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750.pdf#page=1048) |
| ios-named-standard-acl | security-acl | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_4_e/configuration_guide/b_1524e_consolidated_2960xr_cg/b_1524e_consolidated_2960xr_cg_chapter_01100000.pdf#page=33) |
| ios-named-extended-acl | security-acl | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_4_e/configuration_guide/b_1524e_consolidated_2960xr_cg/b_1524e_consolidated_2960xr_cg_chapter_01100000.pdf#page=33) |
| ios-route-map-prefix-match | routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-mt/irg-15-mt-book.pdf#page=152) |
| ios-bgp-peer-af | routing-bgp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/irg-basic-net.pdf#page=57) |
| ios-ospf-area | routing-ospf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_2_e/configuration/guide/b_1522e_consolidated_3750x_3560X_cg.pdf#page=1521) |
| ios-vlan-svi | switching-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_3_e/command_reference/layer2/b-layer2-3-1523e-2960xr-cr.pdf#page=126) |
| ios-access-port | switching-access-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_3_e/command_reference/layer2/b-layer2-3-1523e-2960xr-cr.pdf#page=126) |
| ios-lacp-port-channel | switching-etherchannel | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_3_e/consolidated_guide/b_1523e_2960p_2960c_cg/b_1522e_2960_2960c_2960s_2960sf_2960p_cg_chapter_0100101.html) |
| ios-dhcp-pool | services-dhcp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-s/dhcp-15-s-book.pdf#page=66) |
| ios-ipv4-prefix-list | routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-mt/irg-15-mt-book.pdf#page=152) |
| ios-bgp-default-originate | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html) |
| ios-bgp-route-map-in | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-mt/irg-15-mt-book.pdf#page=152) |
| ios-ospf-passive-interface | routing-ospf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_2_e/configuration/guide/b_1522e_consolidated_3750x_3560X_cg.pdf#page=1521) |
| ios-ipv6-interface | routing-ipv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_2_e/configuration/guide/b_1522e_consolidated_3750x_3560X_cg.pdf#page=1537) |
| ios-ipv6-acl | security-acl | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960x_cg.pdf#page=191) |
| ios-dhcp-relay | services-dhcp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst_digital_building_series_switches/software/15-2_6_e/configuration_guide/b_1526e_consolidated_cdb_cg/m_sec_1525ex_dhcp_cg.html) |
| ios-ntp-server | services-time | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_1_e/configuration/guide/2960_scg/swadmin.html) |
| ios-syslog-host | services-logging | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_2_e/configuration/guide/b_1522e_2960_2960c_2960s_2960sf_2960p_cg/b_1522e_2960_2960c_2960s_2960sf_2960p_cg_chapter_011100.html) |
| ios-snmp-location-contact | services-snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_4_e/configurationguide/b_1524e_consolidated_2960p_2960c_cg/b_1524e_consolidated_2960p_2960c_cg_chapter_0100011.pdf#page=25) |
| ios-aaa-radius-server | security-aaa | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/security/configuration_guide/b_sec_1522e_2960x_cg/b_sec_1522e_2960x_cg_chapter_010000.pdf#page=8) |
| ios-dot1x-authenticator | security-dot1x | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/security/configuration_guide/b_sec_1522e_2960x_cg/b_sec_1522e_2960x_cg_chapter_010000.pdf#page=88) |
| ios-mab-access-port | security-mab | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_4_e/configurationguide/b_1524e_consolidated_2960p_2960c_cg/b_1524e_consolidated_2960p_2960c_cg_chapter_01011.pdf#page=71) |
| ios-netflow-v9-exporter | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_5_e/configuration_guide/b_1525e_consolidated_2960xr_cg/b_1525e_consolidated_2960xr_cg_chapter_0100110.pdf#page=19) |
| ios-netflow-record-monitor | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/fnf/configuration_guide/b_fnf_1522e_2960x_cg.pdf#page=38) |
| ios-netflow-interface-attach | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/fnf/configuration_guide/b_fnf_1522e_2960x_cg.pdf#page=37) |
| ios-dhcp-pool-option | services-dhcp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-s/dhcp-15-s-book.pdf#page=66) |
| ios-archive-config | configuration-management | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_5_e/configuration_guide/b_1525e_consolidated_2960xr_cg/b_1525e_consolidated_2960xr_cg_chapter_01011100.pdf#page=25) |
| ios-interface-logging | services-logging | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_2_e/configuration/guide/b_1522e_2960_2960c_2960s_2960sf_2960p_cg/m_1522e_smlsl_cg.html) |
| ios-ip-sla-icmp | operations-ip-sla | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_2_e/configuration/guide/b_1522e_consolidated_3750x_3560X_cg.pdf#page=1662) |

## iosxe

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| iosxe-vrf-definition | routing-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-3/configuration_guide/rtng/b_173_rtng_9300_cg/configuring_vrf_lite.html) |
| iosxe-vrf-interface | routing-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-2/configuration_guide/rtng/b_172_rtng_9300_cg/configuring_vrf_lite.pdf#page=25) |
| iosxe-ospf-process | routing-ospf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) |
| iosxe-bgp-vrf | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-3/configuration_guide/rtng/b_173_rtng_9300_cg/configuring_vrf_lite.html) |
| iosxe-qos-class-map | qos-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-13/configuration_guide/qos/b_1713_qos_9300_cg.pdf#page=54) |
| iosxe-nat-overload | services-nat | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr3-fwd/nat/nat-configuration-guide/nat.html) |
| iosxe-route-map-pbr | routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iri-pbr-rec-next-hop-support.html) |
| iosxe-switch-vlan | switching-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/vlan/b_1715_vlan_9300_cg.pdf#page=58) |
| iosxe-etherchannel-lacp | switching-etherchannel | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/etherchannel/etherchannel-configuration-guide/m_ethernetchannel.html) |
| iosxe-macsec-policy | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) |
| iosxe-netflow-record | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html) |
| iosxe-netflow-exporter | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html) |
| iosxe-netflow-monitor | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html) |
| iosxe-netflow-interface-attach | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html) |
| iosxe-radius-server | security-aaa | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-dot1x-access-port | security-dot1x | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-mab-fallback | security-mab | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-auth-method-order | security-dot1x | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-dhcp-relay | services-dhcp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services.pdf#page=190) |
| iosxe-dhcp-snooping | security-dhcp-snooping | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/sec-crypto/fhs-sisf/fhs-and-sisf-configuration-guide/dhcp-snooping.html) |
| iosxe-ntp-server | services-time | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services.pdf#page=190) |
| iosxe-snmpv3-user | services-snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/mgmt/management-configuration-guide/snmp-configuration.html) |
| iosxe-syslog-source | services-logging | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services.pdf#page=190) |
| iosxe-ipv6-svi | routing-ipv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/infra/interface-characteristics/interface-characteristics-configuration-guide.html) |
| iosxe-ipv6-acl | security-acl | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/security/acls/acls-configuration-guide/access-control-lists.html) |
| iosxe-vrf-static-route | routing-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-2/configuration_guide/rtng/b_172_rtng_9300_cg/configuring_vrf_lite.pdf#page=25) |
| iosxe-ospf-network-type | routing-ospf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) |
| iosxe-route-map-local-pref | routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/command_reference/b_178_9300_cr/unicast_routing_commands.pdf#page=90) |
| iosxe-macsec-should-secure | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) |
| iosxe-macsec-physical-link | security-macsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) |

## iosxe_sdwan

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| iosxe-sdwan-system-identity | sdwan-system | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html) |
| iosxe-sdwan-transport-interface | sdwan-transport | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-transport-interface-bind | sdwan-transport | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-service-vrf | sdwan-service-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-service-interface | sdwan-service-interface | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-omp-config | sdwan-omp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-service-bgp | sdwan-routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-service-prefix-policy | sdwan-routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-omp-bgp-policy | sdwan-routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=73) |
| iosxe-sdwan-omp-route-advertisement | sdwan-omp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-system-logging | sdwan-system-services | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-cli-template-acl | sdwan-cli-template | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-cli-addon-description | sdwan-cli-template | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-add-on-feature-templates.html) |
| iosxe-sdwan-service-ospf | sdwan-routing-ospf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/ospf-ospfv3-protocol-ref/configure-ospf.html) |
| iosxe-sdwan-static-route-service-vrf | sdwan-service-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.html) |
| iosxe-sdwan-transport-static-route | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-service-dhcp-relay | sdwan-service-interface | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.html) |
| iosxe-sdwan-service-nat | sdwan-service-nat | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/solutions/CVD/SDWAN/cisco-sdwan-zscaler-deploy-guide.html) |
| iosxe-sdwan-service-qos | sdwan-service-qos | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/qos/ios-xe-17/qos-book-xe/forwarding-qos.html) |
| iosxe-sdwan-system-dns | sdwan-system-services | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-transport-tunnel-interface | sdwan-transport | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-sdwan-allow-service | sdwan-transport | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-vrf-interface-svi | sdwan-service-interface | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.html) |
| iosxe-sdwan-service-bgp-network | sdwan-routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-service-bgp-redistribute-omp | sdwan-routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-route-policy-prefix-filter | sdwan-routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=73) |
| iosxe-sdwan-manager-mode-cli-template | sdwan-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/configure-devices1.html) |
| iosxe-sdwan-interface-tunnel-cli | sdwan-transport | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-syslog-manager-template | sdwan-management | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-service-bgp-outbound-policy | sdwan-routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |

## nxos

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| nxos-vlan-svi | switching-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-access-port | switching-access-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_2_interfaces_9x.html) |
| nxos-trunk-port | switching-trunk-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_2_interfaces_9x.html) |
| nxos-lacp-port-channel | switching-etherchannel | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x.html) |
| nxos-vpc-domain | switching-vpc | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x.html) |
| nxos-bgp-feature | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-ospf-feature | routing-ospf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-vlan-acl | security-acl | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ip-acls.html) |
| nxos-macsec-enable | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-macsec-interface | security-macsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-dhcp-snooping | security-dhcp-snooping | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-dhcp-relay | services-dhcp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-dot1x-authenticator | security-dot1x | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-8021x.html) |
| nxos-dot1x-host-mode | security-dot1x | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-8021x.html) |
| nxos-snmp-community | services-snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-simple_network_management_protocol.html) |
| nxos-snmpv3-user | services-snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-simple_network_management_protocol.html) |
| nxos-ntp-server | services-time | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-ntp-10x.html) |
| nxos-syslog-server | services-logging | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x.html) |
| nxos-telemetry-destination | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html) |
| nxos-telemetry-sensor | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html) |
| nxos-telemetry-subscription | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html) |
| nxos-macsec-policy-should-secure | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-macsec-policy-must-secure | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-macsec-port-channel-member | security-macsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-macsec-keychain-rotation | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-vlan-trunk-allowed | switching-trunk-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x.html) |
| nxos-routed-port | switching-routed-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-vlan-interface-feature | switching-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-vrf-definition | routing-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_layer_3_virtualization.html) |
| nxos-bgp-vrf-neighbor | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |

## iosxr

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| iosxr-interface-ipv4 | interfaces | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=90) |
| iosxr-subinterface-dot1q | interfaces-vlan | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=90) |
| iosxr-prefix-set | routing-policy-prefix-set | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-route-policy | routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-bgp-neighbor-policy | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-bgp-cg-77x-ncs540/bgp-overview.html) |
| iosxr-ospf-area-interface | routing-ospf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-routing-cg-77x-ncs540/implementing-ospf.html) |
| iosxr-acl-definition | security-acl | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/710x/b-ip-addresses-cg-ncs5500-710x/implementing-access-lists-and-prefix-lists.html) |
| iosxr-bundle-ether | interfaces-bundle | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=90) |
| iosxr-vrf-bgp | routing-vrf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-bgp-cg-77x-ncs540/bgp-overview.html) |
| iosxr-replace-delimiters | configuration-commit | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-telemetry-destination | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html) |
| iosxr-telemetry-sensor-cpu | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html) |
| iosxr-telemetry-subscription | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html) |
| iosxr-telemetry-event-driven | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html) |
| iosxr-macsec-policy | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=58) |
| iosxr-macsec-psk-interface | security-macsec | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=58) |
| iosxr-macsec-fallback-chain | security-macsec | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=58) |
| iosxr-ntp-server | services-time | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/sysman/24xx/configuration/guide/b-system-management-cg-ncs5500-24xx/configuring-ntp.html) |
| iosxr-logging-host | services-logging | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/system-monitoring/26xx/configuration/guide/b-system-monitoring-cg-ncs5500-26xx/implementing-system-logging.html) |
| iosxr-snmp-server-community | services-snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/sysman/26xx/configuration/guide/b-system-management-cg-ncs5500-26xx/configuring-snmp.html) |
| iosxr-bfd-interface | routing-bfd | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/70x/b-routing-cg-cisco8000-70x.pdf#page=195) |
| iosxr-isis-process | routing-isis | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/710x/configuration/guide/b-routing-cg-ncs5500-710x/implementing-isis.html) |
| iosxr-route-policy-local-pref | routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-ipv6-prefix-set | routing-policy-prefix-set | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-bgp-community-policy | routing-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-bgp-cg-77x-ncs540/bgp-overview.html) |
| iosxr-bgp-max-prefix | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-bgp-cg-77x-ncs540/bgp-overview.html) |
| iosxr-vrf-interface-bind | routing-vrf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-bundle-member | interfaces-bundle | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=90) |
| iosxr-qos-policy-map | qos-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/qos/710x/configuration/guide/b-qos-cg-ncs5500-710x/config-mod-qos-service-packet-classification.html) |
| iosxr-loopback-interface | interfaces-loopback | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=90) |

## eos

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| eos-access-vlan | access-vlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-vlans) |
| eos-trunk-native-vlan | trunk-native-vlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-vlans) |
| eos-svi-ipv4 | svi-ipv4 | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-routed-port | routed-port | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-port-channel-lacp | lacp-port-channel | Typed | [Source](https://www.arista.com/en/um-eos/eos-vlans) |
| eos-mlag-peer-link | mlag-peer-link | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-vlans) |
| eos-bgp-ipv4-neighbor | bgp-ipv4 | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-ipv6-neighbor | bgp-ipv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-prefix-list-route-map | bgp-policy | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-ipv4-acl | ipv4-acl | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-vrf-interface | vrf-interface | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-vxlan-vtep | vxlan-vtep | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-vxlan) |
| eos-macsec-mka-profile | macsec-mka | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-ipv6-svi | ipv6-svi | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-ospf-interface | ospf | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ospf) |
| eos-static-route | static-route | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-vrrp | vrrp | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-bgp-peer-group | bgp-peer-group | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-evpn | bgp-evpn | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-vxlan) |
| eos-ospf-passive-interface | ospf-passive | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ospf) |
| eos-ospf-authentication | ospf-auth | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ospf) |
| eos-ipv6-acl | ipv6-acl | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-port-security | port-security | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-spanning-tree | spanning-tree | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-vlans) |
| eos-lldp | lldp | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-ntp | ntp | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-logging | syslog | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-sflow | sflow | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-qos-trust-dscp | qos-dscp | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-routed-subinterface | routed-subinterface | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-macsec-static-sak-xpn | macsec-static-sak | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |

## sonic

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| sonic-port-basic | port-admin | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/user-manual/SONiC-User-Manual.md) |
| sonic-vlan-members | vlan-members | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-portchannel-lacp | portchannel-lacp | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-vlan-interface-ipv4 | vlan-interface | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-routed-interface-ipv4 | routed-interface | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-loopback-addresses | loopback | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-portchannel-address | portchannel-l3 | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-bgp-neighbor | bgp-neighbor | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_Design_Doc_Unified_FRR_Mgmt_Interface.md) |
| sonic-acl-table-rule | acl-rule | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) |
| sonic-vrf | vrf | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-vlan-subinterface | vlan-subinterface | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-vxlan-tunnel | vxlan-tunnel | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/vxlan/EVPN/EVPN_VXLAN_HLD.md) |
| sonic-macsec-profile | macsec-profile | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md) |
| sonic-static-route | static-route | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-interface-ipv6 | interface-ipv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-vlan-ipv6 | vlan-ipv6 | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-portchannel-l3-v6 | portchannel-ipv6 | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-acl-ipv6 | acl-ipv6 | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) |
| sonic-mirror-session | port-mirroring | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-loopback-v6 | loopback-ipv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-stp-global | spanning-tree | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/user-manual/SONiC-User-Manual.md) |
| sonic-dhcp-relay | dhcpv4-relay | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/yang-models/sonic-dhcpv4-relay.yang) |
| sonic-ntp | ntp | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/user-manual/SONiC-User-Manual.md) |
| sonic-telemetry | telemetry | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/yang-models/sonic-telemetry.yang) |
| sonic-bgp-peer-group | bgp-peer-group | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_Design_Doc_Unified_FRR_Mgmt_Interface.md) |
| sonic-bgp-ipv6-neighbor | bgp-ipv6-neighbor | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_Design_Doc_Unified_FRR_Mgmt_Interface.md) |
| sonic-vxlan-evpn-vlan | vxlan-evpn-vlan | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/vxlan/EVPN/EVPN_VXLAN_HLD.md) |
| sonic-port-breakout-doc-shape | port-breakout | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/dynamic-port-breakout/sonic-dynamic-port-breakout-HLD.md) |
| sonic-qos-queue-map | qos-queue-map | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-macsec-port-binding | macsec-port-binding | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md) |

## vyos

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| vyos-ethernet-ipv4 | ethernet-ipv4 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-vlan-subinterface | vlan-subinterface | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/) |
| vyos-bond-lacp | bond-lacp | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/) |
| vyos-bridge-vlan-aware | bridge-vlan | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/) |
| vyos-vrf-interface | vrf-interface | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/vrf/) |
| vyos-static-route | static-route | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/static.html) |
| vyos-ospf | ospf | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-bgp-ipv4 | bgp-ipv4 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-policy | bgp-policy | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-firewall-input | firewall-input | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/) |
| vyos-source-nat | source-nat | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html) |
| vyos-dhcp-server | dhcp-server | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html) |
| vyos-macsec-mka | macsec-mka | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html) |
| vyos-macsec-static-sak | macsec-static-sak | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html) |
| vyos-ospfv3 | ospfv3 | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/vrf/) |
| vyos-isis | isis | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/isis.html) |
| vyos-bfd | bfd | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bfd.html) |
| vyos-vrrp | vrrp | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/highavailability/index.html) |
| vyos-vxlan | vxlan | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/vxlan.html) |
| vyos-wireguard | wireguard | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-dhcp-relay | dhcp-relay | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html) |
| vyos-dhcpv6-relay | dhcpv6-relay | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html) |
| vyos-dns-forwarding | dns-forwarding | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/service/dns.html) |
| vyos-ntp | ntp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/ntp.html) |
| vyos-snmp | snmp | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/service/snmp.html) |
| vyos-lldp | lldp | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/service/lldp.html) |
| vyos-syslog | syslog | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/system/syslog.html) |
| vyos-policy-route | policy-routing | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/policy/route.html) |
| vyos-bridge-vlan-tagged | bridge-vlan | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-macsec-mka-replay-window | macsec-mka-replay-window | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html) |

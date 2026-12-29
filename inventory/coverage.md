# Offline fixture coverage

Each typed vector supplies independent expected YANG data. Each research case carries a reference URL and the author's assumptions. The research column counts curated fragments. The strict column counts how many of those fragments also pass full typed parse and render. Candidate only means the IOS XR session reader separately preserved one plain final commit and round-tripped the candidate. Those sessions are excluded from the strict column. Other examples exercise native syntax inspection and rejection by strict mode. No offline case establishes device acceptance.

The [per-feature matrix](matrix.csv) identifies native cases and test gaps by platform. Each example has one primary objective. A blank cell means no primary fixture of that kind. Incidental commands and tests of a related feature do not qualify the whole family. The lab plan column uses the [inventory legend](README.md). Image references give the source lines in [virtual-evidence.psv](virtual-evidence.psv). Read each image separately. Vendor-published results, documented support, caveats, exclusions and local readbacks, control-plane checks, mismatches or rejections have different meanings. Missing evidence leaves the question open.

| Profile | Typed vectors | Research | Strict | Candidate only | Research topics |
|---|---:|---:|---:|---:|---:|
| ios | [204](../fixtures/typed/ios.json) | [312](../fixtures/research/ios.json) | 295 | 0 | 144 |
| iosxe | [223](../fixtures/typed/iosxe.json) | [386](../fixtures/research/iosxe.json) | 353 | 0 | 157 |
| iosxe_sdwan | [228](../fixtures/typed/iosxe_sdwan.json) | [215](../fixtures/research/iosxe_sdwan.json) | 201 | 0 | 92 |
| nxos | [187](../fixtures/typed/nxos.json) | [328](../fixtures/research/nxos.json) | 293 | 0 | 143 |
| iosxr | [151](../fixtures/typed/iosxr.json) | [430](../fixtures/research/iosxr.json) | 343 | 51 | 138 |
| eos | [170](../fixtures/typed/eos.json) | [305](../fixtures/research/eos.json) | 274 | 0 | 151 |
| sonic | [123](../fixtures/typed/sonic.json) | [388](../fixtures/research/sonic.json) | 385 | 0 | 172 |
| vyos | [155](../fixtures/typed/vyos.json) | [396](../fixtures/research/vyos.json) | 377 | 0 | 164 |

## ios

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| ios-static-route | routing-static | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750.pdf#page=1048) |
| ios-named-standard-acl | security-acl | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_4_e/configuration_guide/b_1524e_consolidated_2960xr_cg/b_1524e_consolidated_2960xr_cg_chapter_01100000.pdf#page=33) |
| ios-named-extended-acl | security-acl | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_4_e/configuration_guide/b_1524e_consolidated_2960xr_cg/b_1524e_consolidated_2960xr_cg_chapter_01100000.pdf#page=33) |
| ios-route-map-prefix-match | routing-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-mt/irg-15-mt-book.pdf#page=152) |
| ios-bgp-peer-af | routing-bgp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/irg-basic-net.pdf#page=57) |
| ios-ospf-area | routing-ospf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_1_e/configuration/guide/scg3750x/swiprout.pdf#page=31) |
| ios-vlan-svi | switching-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_3_e/command_reference/layer2/b-layer2-3-1523e-2960xr-cr.pdf#page=126) |
| ios-access-port | switching-access-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_3_e/command_reference/layer2/b-layer2-3-1523e-2960xr-cr.pdf#page=126) |
| ios-lacp-port-channel | switching-etherchannel | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_3_e/consolidated_guide/b_1523e_2960p_2960c_cg/b_1522e_2960_2960c_2960s_2960sf_2960p_cg_chapter_0100101.html) |
| ios-dhcp-pool | services-dhcp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-s/dhcp-15-s-book.pdf#page=66) |
| ios-ipv4-prefix-list | routing-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-mt/irg-15-mt-book.pdf#page=152) |
| ios-bgp-default-originate | routing-bgp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html) |
| ios-bgp-route-map-in | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-mt/irg-15-mt-book.pdf#page=152) |
| ios-ospf-passive-interface | routing-ospf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_1_e/configuration/guide/scg3750x/swiprout.pdf#page=31) |
| ios-ipv6-interface | routing-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_2_e/configuration/guide/b_1522e_consolidated_3750x_3560X_cg.pdf#page=1537) |
| ios-ipv6-acl | security-acl | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960x_cg.pdf#page=191) |
| ios-dhcp-relay | services-dhcp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst_digital_building_series_switches/software/15-2_6_e/configuration_guide/b_1526e_consolidated_cdb_cg/m_sec_1525ex_dhcp_cg.html) |
| ios-ntp-server | services-time | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_1_e/configuration/guide/2960_scg/swadmin.html) |
| ios-syslog-host | services-logging | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_2_e/configuration/guide/b_1522e_2960_2960c_2960s_2960sf_2960p_cg/b_1522e_2960_2960c_2960s_2960sf_2960p_cg_chapter_011100.html) |
| ios-snmp-location-contact | services-snmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_4_e/configurationguide/b_1524e_consolidated_2960p_2960c_cg/b_1524e_consolidated_2960p_2960c_cg_chapter_0100011.pdf#page=25) |
| ios-aaa-radius-server | security-aaa | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/security/configuration_guide/b_sec_1522e_2960x_cg/b_sec_1522e_2960x_cg_chapter_010000.pdf#page=8) |
| ios-dot1x-authenticator | security-dot1x | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/security/configuration_guide/b_sec_1522e_2960x_cg/b_sec_1522e_2960x_cg_chapter_010000.pdf#page=88) |
| ios-mab-access-port | security-mab | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_4_e/configurationguide/b_1524e_consolidated_2960p_2960c_cg/b_1524e_consolidated_2960p_2960c_cg_chapter_01011.pdf#page=71) |
| ios-netflow-v9-exporter | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_5_e/configuration_guide/b_1525e_consolidated_2960xr_cg/b_1525e_consolidated_2960xr_cg_chapter_0100110.pdf#page=19) |
| ios-netflow-record-monitor | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/fnf/configuration_guide/b_fnf_1522e_2960x_cg.pdf#page=38) |
| ios-netflow-interface-attach | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/fnf/configuration_guide/b_fnf_1522e_2960x_cg.pdf#page=37) |
| ios-dhcp-pool-option | services-dhcp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-s/dhcp-15-s-book.pdf#page=66) |
| ios-archive-config | configuration-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_5_e/configuration_guide/b_1525e_consolidated_2960xr_cg/b_1525e_consolidated_2960xr_cg_chapter_01011100.pdf#page=25) |
| ios-interface-logging | services-logging | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_2_e/configuration/guide/b_1522e_2960_2960c_2960s_2960sf_2960p_cg/m_1522e_smlsl_cg.html) |
| ios-ip-sla-icmp | operations-ip-sla | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_2_e/configuration/guide/b_1522e_consolidated_3750x_3560X_cg.pdf#page=1662) |
| ios-v4-sequenced-exact-and-default | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_ip___unicast_routing.html) |
| ios-v4-ge-le-range | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_ip___unicast_routing.html) |
| ios-v4-host-route | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_ip___unicast_routing.html) |
| ios-v4-length-bounds | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_ip___unicast_routing.html) |
| ios-v6-exact-and-host | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i4.html) |
| ios-v6-ge-le-range | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i4.html) |
| ios-v4-local-preference | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-c1.html) |
| ios-v6-add-community | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-c1.html) |
| ios-explicit-deny-sequence | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-c1.html) |
| ios-continue-clause | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-c1.html) |
| ios-acl-standard-sequenced-wildcard | acl-standard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/information_about_network_security_with_acls.html) |
| ios-acl-standard-numbered-negative | acl-standard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/information_about_network_security_with_acls.html) |
| ios-acl-extended-tcp-https | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/information_about_network_security_with_acls.html) |
| ios-acl-extended-udp-port-range | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/information_about_network_security_with_acls.html) |
| ios-acl-extended-icmp-echo | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/information_about_network_security_with_acls.html) |
| ios-acl-ipv6-tcp-service | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_08.html) |
| ios-acl-ipv6-prefix-deny | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_08.html) |
| ios-system-domain-resolver | domain-and-resolver | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_3_e/consolidated_guide/b_1523e_consolidated_2960x_cg/m_sm_swadmn_cg.html) |
| ios-system-banner-motd | banners | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_3_e/consolidated_guide/b_1523e_consolidated_2960x_cg/m_sm_swadmn_cg.html) |
| ios-system-clock-ntp | clock | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_3_e/consolidated_guide/b_1523e_consolidated_2960x_cg/m_sm_swadmn_cg.html) |
| ios-system-ssh-v2 | ssh | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_3_e/consolidated_guide/b_1523e_consolidated_2960x_cg/m_sec_sshell_cg.html) |
| ios-system-snmp-metadata | snmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_3_e/consolidated_guide/b_1523e_consolidated_2960x_cg/m_nm_snmp_2960_cg.html) |
| ios-system-lldp-interface | lldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_3_e/consolidated_guide/b_1523e_consolidated_2960x_cg/m_int_lldp_cg.html) |
| ios-system-syslog-buffer | syslog | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_3_e/consolidated_guide/b_1523e_consolidated_2960x_cg/m_sm_log_cg.html) |
| ios-hsrp-v2-preempt-timers | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp_fhrp/configuration/15-mt/fhp-15-mt-book/fhp-hsrp-v2.html) |
| ios-hsrp-v1-interface-track | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp_fhrp/configuration/15-mt/fhp-15-mt-book/fhp-hsrp-gshut.html) |
| ios-vrrp-v2-advertisement | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp_fhrp/configuration/15-mt/fhp-15-mt-book/fhp-vrrp.html) |
| ios-vrrp-route-tracking | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp_fhrp/configuration/15-mt/fhp-15-mt-book/fhp-vrrp.html) |
| ios-glbp-weighted-tracking | fhrp-glbp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp_fhrp/configuration/15-mt/fhp-15-mt-book/Configuring-GLBP.html) |
| ios-vlan-db | vlan-database | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/vlan/configuration_guide/b_vlan_1522e_2960x_cg.pdf#page=80) |
| ios-trunk-allow-list | trunk-vlans | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/vlan/configuration_guide/b_vlan_1522e_2960x_cg.pdf#page=80) |
| ios-vtp-transparent | vtp-and-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/vlan/configuration_guide/b_vlan_1522e_2960x_cg.pdf#page=80) |
| ios-pvlan | private-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960xr_cg/b_1522e_consolidated_2960xr_cg_chapter_0110110.html) |
| ios-stp-root | stp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960xr_cg/b_1522e_consolidated_2960xr_cg_chapter_010001.pdf#page=14) |
| ios-stp-edge-guard | stp-edge-protection | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960xr_cg/b_1522e_consolidated_2960xr_cg_chapter_010001.pdf#page=14) |
| ios-storm-control | storm-control | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750.pdf) |
| ios-port-security | port-security | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/security/configuration_guide/b_sec_1522e_2960xr_cg/b_sec_1522e_2960xr_cg_chapter_010001.pdf#page=20) |
| ios-dhcp-snooping | dhcp-snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960xr_cg/b_1522e_consolidated_2960xr_cg_chapter_0101001.html) |
| ios-dai | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_dynamic_arp_inspection.html) |
| ios-etherchannel-lacp | lacp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_3_e/consolidated_guide/b_1523e_2960p_2960c_cg/b_1522e_2960_2960c_2960s_2960sf_2960p_cg_chapter_0100101.html) |
| ios-port-aggregation | port-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_3_e/consolidated_guide/b_1523e_2960p_2960c_cg/b_1522e_2960_2960c_2960s_2960sf_2960p_cg_chapter_0100101.html) |
| ios-svi | svi-and-irb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750.pdf#page=159) |
| ios-routed-port | routed-ethernet | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750.pdf#page=144) |
| ios-pbr | policy-based-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_pi/configuration/15-s/iri-15-s-book/iri-pbr.pdf#page=3) |
| ios-rip-v2 | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_rip/configuration/15-s/irr-15-s-book/irr-cfg-info-prot.pdf#page=20) |
| ios-eigrp-stub | eigrp | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/iproute_eigrp/configuration/15-1s/config-eigrp.html) |
| ios-ospf-network | ospf-areas | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/iproute_ospf/configuration/15-0s/iro-cfg.html) |
| ios-ospf-nssa | ospf-convergence | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/configuration/15-e/iro-15-e-book/iro-ospfv2-nssa-cfg.html) |
| ios-ospfv3 | ospfv3 | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/ipv6/configuration/15-0sy/ip6-ospf.html) |
| ios-ospf-passive | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_pi/configuration/15-sy/iri-15-sy-book/iri-ip-prot-indep.pdf#page=20) |
| ios-eigrp-variance | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/iproute_eigrp/configuration/15-1s/config-eigrp.html) |
| ios-isis | is-is | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_isis/configuration/15-mt/irs-15-mt-book.pdf) |
| ios-route-redistribution | redistribution | Inspect only | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/iproute_ospf/configuration/15-0s/iro-cfg.html) |
| ios-bfd | bfd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html) |
| ios-bgp-as | instance-and-as | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-bgp-neighbor | neighbors | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-bgp-peer-group | templates | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-bgp-address-family | address-families | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-bgp-ttl-security | session-protection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-bgp-timers | timers-and-restart | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-bgp-policy | policy-attachment | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-bgp-max-prefix | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-bgp-origination | origination | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-bgp-reflector | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-igmp-version | igmp-and-mld | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15_2_6_e/configuration_guide/b_1526e_consolidated_2960xr_cg/m_1522e_mc_config_basic_ip_multicast_routing_cg.html) |
| ios-igmp-snooping | snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15_2_6_e/configuration_guide/b_1526e_consolidated_2960xr_cg/m_1522e_mc_config_basic_ip_multicast_routing_cg.html) |
| ios-pim-rp | pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15_2_6_e/configuration_guide/b_1526e_consolidated_2960xr_cg/m_1522e_mc_config_basic_ip_multicast_routing_cg.html) |
| ios-ssm | igmp-and-mld | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipmulti_pim/configuration/15-s/imc-pim-15-s-book/imc_cfg_ssm.html) |
| ios-msdp | msdp-and-anycast-rp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipmulti_pim/configuration/15-s/imc-pim-15-s-book/imc_msdp_im_pim_sm.html) |
| ios-gre | gre-and-ip-tunnels | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/configuration/15-sy/ir-15-sy-book/ir-impl-tun.html) |
| ios-mpls-forwarding | mpls-forwarding | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_ldp/configuration/15-s/mp-ldp-15-s-book/mp-ldp-overview.html) |
| ios-ldp-router-id | ldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_ldp/configuration/15-s/mp-ldp-15-s-book/mp-ldp-overview.html) |
| ios-nat44 | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.html) |
| ios-gre-keepalive | gre-and-ip-tunnels | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/configuration/15-sy/ir-15-sy-book/ir-impl-tun.html) |
| ios-mac-acl | mac-acls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/configuration/guide/scg2960/swacl.html) |
| ios-acl-bind | acl-bindings | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/configuration/guide/scg2960/swacl.html) |
| ios-copp | control-plane-policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_plcshp/configuration/15-mt/qos-plcshp-15-mt-book/qos-plcshp-cpp.html) |
| ios-ipsec-profile | ipsec-and-ike | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/sec_conn_vpnips/configuration/15-1mt/sec-cfg-vpn-ipsec.html) |
| ios-ipv6-fhs | ipv6-first-hop-security | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960xr_cg/b_1522e_consolidated_2960xr_cg_chapter_0101111.html) |
| ios-rpf | reverse-path-validation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_pi/configuration/15-mt/iri-15-mt-book.pdf) |
| ios-qos-class | classification | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_plcshp/configuration/15-mt/qos-plcshp-15-mt-book/qos-plcshp-trfc-plc.html) |
| ios-qos-mark | marking-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_plcshp/configuration/15-mt/qos-plcshp-15-mt-book/qos-plcshp-trfc-plc.html) |
| ios-qos-police | policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_plcshp/configuration/15-mt/qos-plcshp-15-mt-book/qos-plcshp-trfc-plc.html) |
| ios-qos-shape | shaping-and-scheduling | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_plcshp/configuration/15-mt/qos-plcshp-15-mt-book.pdf#page=56) |
| ios-syslog | syslog | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_3_e/consolidated_guide/b_1523e_consolidated_2960x_cg/m_sm_log_cg.html) |
| ios-snmp-view | snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_3_e/consolidated_guide/b_1523e_consolidated_2960x_cg/m_nm_snmp_2960_cg.html) |
| ios-netflow-export | netflow-and-ipfix | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/fnetflow/configuration/15-mt/fnf-15-mt-book.html) |
| ios-ip-sla-track | active-probes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/dial/configuration/guide/15_0s/dia_15_0s_book/dia_rel_stc_rtg_bckup.pdf#page=13) |
| ios-vrf-lite | vrf-and-route-leaking | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/15-s/mp-l3-vpns-15-s-book/mp-multi-vrf-vrf-lite.html) |
| ios-hsrp | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960xr_cg/b_1522e_consolidated_2960xr_cg_chapter_01010.html) |
| ios-vrrp | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960xr_cg/b_1522e_consolidated_2960xr_cg_chapter_01010.html) |
| ios-bgp-path-selection | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) |
| ios-mpls-l3vpn | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/15-s/mp-l3-vpns-15-s-book/mp-multi-vrf-vrf-lite.html) |
| ios-cdp-suppression | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst_digital_building_series_switches/software/15-2_6_e/configuration_guide/b_1526e_consolidated_cdb_cg/m_1525e_cdp_cg.html) |
| ios-cdp-v1-edge | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst_digital_building_series_switches/software/15-2_6_e/configuration_guide/b_1526e_consolidated_cdb_cg/m_1525e_cdp_cg.html) |
| ios-cdp-v2-edge | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst_digital_building_series_switches/software/15-2_6_e/configuration_guide/b_1526e_consolidated_cdb_cg/m_1525e_cdp_cg.html) |
| ios-loopback-host-route | loopback | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/configuration/15-sy/ir-15-sy-book/ir-cfg-vir-if.pdf#page=7) |
| ios-linksec-explicit-exclusion | macsec-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swmacsec.html) |
| ios-management-vrf-lite | management-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/15-s/mp-l3-vpns-15-s-book/mp-multi-vrf-vrf-lite.html) |
| ios-console-vty-session-limits | console-and-vty | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cfg/configuration/15-s/sec-usr-cfg-15-s-book/sec-cfg-sec-4cli.html) |
| ios-local-operator-privilege | local-users-and-rbac | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cfg/configuration/15-s/sec-usr-cfg-15-s-book/sec-cfg-sec-4cli.html) |
| ios-aaa-named-local-method-list | aaa-method-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_aaa/configuration/15-mt/sec-usr-aaa-15-mt-book/configuring_authentication.html) |
| ios-tacacs-group-no-key | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_tacacs/configuration/15-s/sec-usr-tacacs-15-s-book/sec-cfg-tacacs.html) |
| ios-pki-trustpoint-stub | tls-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_conn_pki/configuration/15-s/sec-pki-15-s-book/sec-cert-enroll-pki.html) |
| ios-eem-syslog-marker | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/eem/configuration/15-s/eem-15-s-book/eem-policy-cli.html) |
| ios-static-bridge-fdb | bridging-and-fdb | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/configuration/guide/scg2960/swadmin.html) |
| ios-cdp-advertisement-timer | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cdp/configuration/15-mt/cdp-15-mt-book/nm-cdp-discover.html) |
| ios-dhcpv6-information-pool | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-mt/dhcp-15-mt-book/ip6-dhcp-stateless.html) |
| ios-dns-proxy-cache-forwarder | dns-proxy-and-forwarding | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dns/configuration/15-mt/dns-15-mt-book/dns-config-dns.html) |
| ios-nat64-stateful-prefix | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-icmp-unreachable-rate-limit | icmp-and-path-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/command/iap-cr-book/iap-i1.html) |
| ios-bgp-community-list-match | community-sets | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-c1.html) |
| ios-bgp-as-path-filter | as-path-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-c1.html) |
| ios-mpls-te-interface-advertisement | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_te_path_setup/configuration/15-s/mp-te-path-setup-15-s-book.pdf) |
| ios-l2vpn-static-ethernet-pseudowire | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/15-s/mp-l2-vpns-15-s-book/mp-vpls.pdf#page=27) |
| ios-mvpn-default-mdt | vpn-multicast | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipmulti_mvpn/configuration/15-mt/imc-mvpn-15-mt-book/imc_cfg_mc_vpn.pdf) |
| ios-dmvpn-nhrp-mgre-base | dmvpn-and-nhrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_conn_dmvpn/configuration/15-mt/sec-conn-dmvpn-15-mt-book/sec-conn-dmvpn-dmvpn.html) |
| ios-zbf-lab-zone-policy | firewall | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/sec_data_zbf/configuration/15-1s/sec-zone-pol-fw.html) |
| ios-management-aaa-session-auth | aaa-method-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_aaa/configuration/15-mt/sec-usr-aaa-15-mt-book/sec-cfg-authentifcn.html) |
| ios-tacacs-command-authorization-policy | tacacs | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_aaa/configuration/15-s/sec-usr-aaa-15-s-book/sec-config-auth.pdf) |
| ios-l2vpn-vpls-vfi-peer | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/15-s/mp-l2-vpns-15-s-book/mp-vpls.pdf) |
| ios-ipv6-dhcp-prefix-delegation | dhcpv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-s/dhcp-15-s-book/ip6-dhcp-prefix.html) |
| ios-netflow-v9-ingress-export | netflow-and-ipfix | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/netflow/configuration/15-mt/nf-15-mt-book/get-start-cfg-nflow.html) |
| ios-bgp-inbound-soft-reconfiguration | policy-attachment | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/irg-soft-config.html) |
| ios-nd-ra-interval-30 | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html) |
| ios-nd-ra-interval-90 | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html) |
| ios-nd-advertisement-window | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html) |
| ios-nd-default-withdrawal | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html) |
| ios-nd-dhcp-flags | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html) |
| ios-nd-reachability-and-retries | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html) |
| ios-secure-file-service | file-services | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_ssh/configuration/15-s/sec-usr-ssh-15-s-book/sec-secure-copy.pdf#page=3) |
| ios-boot-variable-flash | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/access/1900/software/configuration/guide/Software_Configuration/upgrade.pdf#page=19) |
| ios-epc-buffer-and-point | packet-capture | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/configuration/15-1sg/epc-15-1sg-book/nm-packet-capture.pdf#page=8) |
| ios-rmon-delta-sample | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/rmon/configuration/15-sy/rmon-15-sy-book.pdf#page=18) |
| ios-qinq-service-instance | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/15-s/mp-l2-vpns-15-s-book/mp-vpls.pdf#page=16) |
| ios-lisp-map-resolver | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv4-config-cmds.html) |
| ios-sip-target-voip | voice-and-sip | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/voice/cube_fund/configuration/15-mt/cube-fund-15-mt-book.pdf#page=79) |
| ios-eigrp-passive-default | eigrp | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/iproute_eigrp/configuration/15-1s/config-eigrp.html) |
| ios-eigrp-stub-receive | eigrp | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/iproute_eigrp/configuration/15-1s/config-eigrp.html) |
| ios-persistent-autoinstall-network-config | zero-touch-provisioning | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/configuration/guide/TIPs_Conversion/cf_15_1s_book/cf_autoinstall.html) |
| ios-persistent-config-archive | failure-and-upgrade-behavior | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/command/reference/cf_book/cf_c1.html) |
| ios-persistent-vty-ssh-source-filter | console-and-vty | Typed | [Source](https://www.cisco.com/c/en/us/support/docs/security-vpn/secure-shell-ssh/4145-ssh.html) |
| ios-bgp-limit-ebgp-restart-threshold | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html?bookSearch=true) |
| ios-bgp-limit-ebgp-warning-only | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html?bookSearch=true) |
| ios-bgp-rr-ipv4-af-client | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html?bookSearch=true) |
| ios-bgp-peer-af-limits-v4-v6 | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html) |
| ios-bgp-ipv6-ibgp-reflector-client | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html) |
| ios-nat44-pool-pat | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-sy/nat-15-sy-book/iadnat-addr-consv.html) |
| ios-nat44-static-two-ports | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-sy/nat-15-sy-book/iadnat-addr-consv.html) |
| ios-nat44-host-only | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-sy/nat-15-sy-book/iadnat-addr-consv.html) |
| ios-bgp-med-comparison-pair | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp1.html) |
| ios-bgp-missing-med-worst | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp1.html) |
| ios-l2-vlan-scope | dhcp-snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_1_e/configuration/guide/2960_scg/swdhcp82.html) |
| ios-l2-guard-client | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_1_e/configuration/guide/2960_scg/swdhcp82.html) |
| ios-l2-dai-boundary | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_1_e/command/reference/cr_2960.pdf#page=200) |
| ios-relay6-paired | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/12-2sy/dhcp-15-0sy-book.pdf#page=130) |
| ios-relay6-link-local | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/12-2sy/dhcp-15-0sy-book.pdf#page=130) |
| ios-static-fdb-access | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/command/reference/cr2960/cli1.html) |
| ios-static-fdb-trunk | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/command/reference/cr2960/cli1.html) |
| ios-netconf-sshv2-enable | netconf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cns/configuration/15-s/cns-15-s-book/netconf-sshv2.html) |
| ios-netconf-sshv2-acl-session-bounds | netconf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cns/configuration/15-s/cns-15-s-book/netconf-sshv2.html) |
| ios-ospf-lfa-per-prefix-high-priority | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/m_ospf-a1.html) |
| ios-ospf-lfa-per-prefix-area-low-priority | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/m_ospf-a1.html) |
| ios-ospf-lfa-protecting-interface-exclusion | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/m_ospf-i1.html) |
| ios-ospf-remote-lfa-mpls-ldp | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/m_ospf-a1.html) |
| ios-ospf-lfa-roles | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/m_ospf-i1.html) |
| ios-ospf-lfa-area-remote | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/m_ospf-a1.html) |
| ios-netconf-sshv2-minimum | netconf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cns/configuration/15-s/cns-15-s-book/netconf-sshv2.html) |
| ios-c1000-sflow-dual-collector | sflow | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst1000/software/releases/15_2_7_e/configuration_guides/sys_mgmt/b_1527e_sys_mgmt_c1000_cg/m_sm_configuring_sflow.html) |
| ios-c1000-sflow-interface-sampling | sflow | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst1000/software/releases/15_2_7_e/configuration_guides/sys_mgmt/b_1527e_sys_mgmt_c1000_cg/m_sm_configuring_sflow.html) |
| ios-catalyst6500-vss-domain-membership | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/virtual_switching_systems.html) |
| ios-catalyst6500-vss-deferred-activation | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/virtual_switching_systems.html) |
| ios-ethernet-wan-dot1q-routed-handoff | ethernet-wan | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/lanswitch/configuration/15-2s/lsw-vlan-cfg-rtg.html) |
| ios-rip-ethernet-extranet | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html) |
| ios-ipoe-dhcp-isg-subscriber | bng-and-service-policies | Inspect only | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/isg/configuration/15-2s/isg-acess-ip-sess.html) |
| ios-remote-access-flexvpn-ipv4-ethernet | remote-access | Inspect only | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/sec_conn_ike2vpn/configuration/15-mt/sec-cfg-flex-serv.html) |
| ios-rip-partner-key-reference | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_rip/command/reference/irr_book/irr_rip.html) |
| ios-rip-ethernet-metrics | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_rip/command/reference/irr_book/irr_rip.html) |
| ios-rip-ethernet-timers | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_rip/command/reference/irr_book/irr_rip.html) |
| ios-rip-conditional-default | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_rip/command/reference/irr_book/irr_rip.html) |
| ios-mab-global-and-access | security-mab | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_4_e/configurationguide/b_1524e_consolidated_2960p_2960c_cg/b_1524e_consolidated_2960p_2960c_cg_chapter_01011.pdf#page=71) |
| ios-vpn-targets-ipv4-symmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/15-s/mp-l3-vpns-15-s-book/mp-multi-vrf-vrf-lite.html) |
| ios-vpn-targets-ipv4-asymmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/15-s/mp-l3-vpns-15-s-book/mp-multi-vrf-vrf-lite.html) |
| ios-vpn-targets-ipv4-receive | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/15-s/mp-l3-vpns-15-s-book/mp-multi-vrf-vrf-lite.html) |
| ios-dhcpv4-excluded-range-options-20 | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-s/dhcp-15-s-book/config-dhcp-server.html) |
| ios-dhcpv4-voice-option-150-21 | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-s/dhcp-15-s-book/config-dhcp-server.html) |
| ios-partner-ospf-static | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html) |
| ios-partner-ospf-connected | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html) |
| ios-dhcp-vrf-pool-reference | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-cr-book_chapter_01000.html) |
| ios-span-vlan-rx | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/command/reference/cf_book/cf_m1.html) |
| ios-ospf-nssa-abr | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/configuration/15-e/iro-15-e-book/iro-ospfv2-nssa-cfg.html) |
| ios-ikev2-proposal-nonsecret | ipsec-and-ike | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/sec_conn_vpnips/configuration/15-1mt/sec-cfg-vpn-ipsec.html) |
| ios-range-access-ports | ethernet-interface-range | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_4_e/command/reference/cr_2960.pdf#page=155) |
| ios-range-lacp-passive | ethernet-interface-range | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_4_e/command/reference/cr_2960.pdf#page=155) |
| ios-dhcp-snooping-trusted-trunk | dhcp-snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_1_e/configuration/guide/scg3750x/swdhcp82.html) |
| ios-dai-ip-source-guard-access | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_dynamic_arp_inspection.html) |
| ios-dhcpv6-info-one-dns | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-mt/dhcp-15-mt-book/ip6-dhcp-stateless.html) |
| ios-dhcpv6-info-two-dns-domain | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-mt/dhcp-15-mt-book/ip6-dhcp-stateless.html) |
| ios-dhcpv6-info-shared-pool-binding | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-mt/dhcp-15-mt-book/ip6-dhcp-stateless.html) |
| ios-dhcpv6-prefix-default | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book.pdf#page=39) |
| ios-dhcpv6-prefix-infinite | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book.pdf#page=39) |
| ios-dhcpv6-prefix-multiple | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book.pdf#page=39) |
| ios-vpws-tagged-pw-class | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/15-s/mp-l2-vpns-15-s-book/mp-vpls.pdf) |
| ios-vpws-port-mode-mpls | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/15-s/mp-l2-vpns-15-s-book/mp-vpls.pdf) |
| ios-manual-vfi-two-peers | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/15-s/mp-l2-vpns-15-s-book/mp-vpls.pdf) |
| ios-efp-symmetric-102 | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/15-s/mp-l2-vpns-15-s-book/mp-vpls.pdf) |
| ios-qinq-dot1q-tunnel-port | dot1q-tunnel-switchport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_2_e/configuration/guide/b_1522e_consolidated_3750x_3560X_cg/b_1522e_consolidated_3750x_3560X_cg_chapter_010001.html) |
| ios-te-rsvp-global | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_te_path_setup/configuration/12-4t/mp-te-path-setup-12-4t-book/mp-te-interarea-tun.pdf#page=18) |
| ios-te-rsvp-ethernet-link | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_te_path_setup/configuration/12-4t/mp-te-path-setup-12-4t-book/mp-te-interarea-tun.pdf#page=18) |
| ios-te-rsvp-bandwidth-variants | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_te_path_setup/configuration/12-4t/mp-te-path-setup-12-4t-book/mp-te-interarea-tun.pdf#page=18) |
| ios-te-explicit-strict-hop | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_te_path_setup/configuration/12-4t/mp-te-path-setup-12-4t-book/mp-te-interarea-tun.pdf#page=18) |
| ios-te-explicit-loose-hop | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_te_path_setup/configuration/12-4t/mp-te-path-setup-12-4t-book/mp-te-interarea-tun.pdf#page=18) |
| ios-te-explicit-multi-hop | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_te_path_setup/configuration/12-4t/mp-te-path-setup-12-4t-book/mp-te-interarea-tun.pdf#page=18) |
| ios-te-rsvp-tunnel-explicit | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_te_path_setup/configuration/12-4t/mp-te-path-setup-12-4t-book/mp-te-interarea-tun.pdf#page=18) |
| ios-qos-wred-default | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_conavd/configuration/15-mt/qos-conavd-15-mt-book.pdf#page=33) |
| ios-qos-wred-dscp | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_conavd/configuration/15-mt/qos-conavd-15-mt-book.pdf#page=33) |
| ios-qos-wred-precedence | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_conavd/configuration/15-mt/qos-conavd-15-mt-book.pdf#page=33) |
| ios-vtp-transparent-explicit | switching-vtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/vlan/configuration_guide/b_vlan_1522e_2960x_cg.pdf#page=80) |
| ios-vtp-transparent-domain | switching-vtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/vlan/configuration_guide/b_vlan_1522e_2960x_cg.pdf#page=80) |
| ios-vtp-version-one | switching-vtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/vlan/configuration_guide/b_vlan_1522e_2960x_cg.pdf#page=80) |
| ios-dtp-auto | switching-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/consolidated_guide/command_reference/b_consolidated_2960x_1522e_cr/b_consolidated_152ex_2960-X_cr_chapter_01.html) |
| ios-dtp-desirable | switching-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/consolidated_guide/command_reference/b_consolidated_2960x_1522e_cr/b_consolidated_152ex_2960-X_cr_chapter_01.html) |
| ios-dtp-fixed-trunk-suppressed | switching-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/consolidated_guide/command_reference/b_consolidated_2960x_1522e_cr/b_consolidated_152ex_2960-X_cr_chapter_01.html) |
| ios-mst-region-map | switching-mstp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_4_e/configurationguide/b_1524e_consolidated_2960x_cg/b_1524e_consolidated_2960x_cg_chapter_01110.pdf) |
| ios-mst-priority | switching-mstp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_4_e/configurationguide/b_1524e_consolidated_2960x_cg/b_1524e_consolidated_2960x_cg_chapter_01110.pdf) |
| ios-dmvpn-mgre-spoke | dmvpn-and-nhrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-conn-dmvpn-dmvpn-0.html) |
| ios-dmvpn-mgre-hub-ethernet | dmvpn-and-nhrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-conn-dmvpn-dmvpn-0.html) |
| ios-dmvpn-mgre-spoke-static-hub | dmvpn-and-nhrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-conn-dmvpn-dmvpn-0.html) |
| ios-ospfv3-classic-p2p-timers-cost | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_08.html) |
| ios-ospfv3-classic-broadcast-dr-priority | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_08.html) |
| ios-ospfv3-classic-retransmit-transmit-delay | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_08.html) |
| ios-ospfv3-classic-cost-only | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html#wp1049686) |
| ios-ospfv3-classic-process-override | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html) |
| ios-ospfv3-inherited-all-instances | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html) |
| ios-file-services-scp-disable | file-services | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/security/d1/sec-d1-cr-book/sec-cr-i2.html) |
| ios-eem-notice-routed-port | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/eem/configuration/15-s/eem-15-s-book/eem-policy-cli.html) |
| ios-eem-notice-high-watermark | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/eem/configuration/15-s/eem-15-s-book/eem-policy-cli.html) |
| ios-eem-notice-process-change | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/eem/configuration/15-s/eem-15-s-book/eem-policy-cli.html) |
| ios-archive-local-checkpoint-trigger | configuration-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/command/reference/cf_book/cf_m1.html) |
| ios-archive-periodic-local-retention | configuration-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/command/reference/cf_book/cf_m1.html) |
| ios-archive-logger-hidekeys | configuration-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/command/reference/cf_book/cf_l1.html) |
| ios-archive-periodic-write-and-logger | configuration-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/command/reference/cf_book/cf_m1.html) |
| ios-radius-endpoint-default-ports | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_rad/configuration/15-mt/sec-usr-rad-15-mt-book/sec-cfg-radius.html) |
| ios-radius-endpoint-auth-accounting-ports | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_rad/configuration/15-mt/sec-usr-rad-15-mt-book/sec-cfg-radius.html) |
| ios-radius-endpoint-auth-port-only | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_rad/configuration/15-mt/sec-usr-rad-15-mt-book/sec-cfg-radius.html) |
| ios-radius-group-one-named-member | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cts/configuration/15-sy/sec-cts-15-sy-book.pdf#page=120) |
| ios-radius-group-two-named-members-ordered | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cts/configuration/15-sy/sec-cts-15-sy-book.pdf#page=120) |
| ios-tacacs-pair-named-login | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_tacacs/configuration/15-s/sec-usr-tacacs-15-s-book/sec-cfg-tacacs.html) |
| ios-c6500-vss-domain-switch-one | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/virtual_switching_systems.html) |
| ios-c6500-vss-domain-switch-two | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/virtual_switching_systems.html) |
| ios-c6500-vss-switch-priority | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup6T/15_5_sy_swcg_6T.pdf#page=117) |
| ios-boot-variable-local-fallbacks | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/access/1900/software/configuration/guide/Software_Configuration/upgrade.html) |
| ios-15s-rpki-origin-validation-7200 | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-a1.html) |
| ios-15s-ipv6-rpki-server | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-a1.html) |
| ios-15s-two-rpki-servers | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-a1.html) |
| ios-15s-bmp-server-and-client | bgp-monitoring | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/irg-15-s-book_chapter_01000110.pdf) |
| ios-15s-ipv6-bmp-target | bgp-monitoring | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/irg-15-s-book_chapter_01000110.pdf) |
| ios-15s-bmp-two-servers | bgp-monitoring | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/irg-15-s-book_chapter_01000110.pdf) |
| ios-1542t-nat64-dynamic-pat | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-1542t-nat64-dynamic-one-to-one | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-1542t-nat64-static-v6v4 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-nat64-ethernet-translation | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-nat64-synthesis-32 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-nat64-synthesis-40 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-nat64-synthesis-48 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-nat64-synthesis-56 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-nat64-synthesis-64 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-nat64-synthesis-96 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) |
| ios-rmon-absolute-threshold | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/rmon/command/RMON-Sup-Com-Ref.pdf#page=8) |
| ios-151s-zbf-web-inspect-drop-default | firewall | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/sec_data_zbf/configuration/15-1s/sec-zone-pol-fw.html) |
| ios-zbf-ethernet-membership | firewall | Typed | [Source](https://www.cisco.com/en/US/docs/ios-xml/ios/sec_data_zbf/configuration/15-1s/sec-zone-pol-fw.html) |
| ios-lisp-itr-v4-role | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv4-config-cmds.html) |
| ios-lisp-itr-v6-role | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv6-config-cmds.html) |
| ios-lisp-itr-v4-two | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv4-config-cmds.html) |
| ios-lisp-itr-v6-resolver | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv6-config-cmds.html) |
| ios-lisp-itr-v6-over-v4 | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv6-config-cmds.html) |
| ios-lisp-itr-v4-over-v6 | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv4-config-cmds.html) |
| ios-lisp-itr-dual | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv4-config-cmds.html) |
| ios-ethernet-icmp-redirect-off | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/command/iap-cr-book/iap-i1.html) |
| ios-ethernet-icmp-unreachable-on | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/iap-cr-book/iap-i2.html) |
| ios-continue-next-deny | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-c1.html) |
| ios-aging-scope-discard | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/configuration/guide/scg2960/swadmin.html) |

## iosxe

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| iosxe-vrf-definition | routing-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-3/configuration_guide/rtng/b_173_rtng_9300_cg/configuring_vrf_lite.html) |
| iosxe-vrf-interface | routing-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-2/configuration_guide/rtng/b_172_rtng_9300_cg/configuring_vrf_lite.pdf#page=25) |
| iosxe-ospf-process | routing-ospf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) |
| iosxe-bgp-vrf | routing-bgp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-3/configuration_guide/rtng/b_173_rtng_9300_cg/configuring_vrf_lite.html) |
| iosxe-qos-class-map | qos-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-13/configuration_guide/qos/b_1713_qos_9300_cg.pdf#page=54) |
| iosxe-nat-overload | services-nat | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr3-fwd/nat/nat-configuration-guide/nat.html) |
| iosxe-route-map-pbr | routing-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iri-pbr-rec-next-hop-support.html) |
| iosxe-switch-vlan | switching-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/vlan/b_1715_vlan_9300_cg.pdf#page=58) |
| iosxe-etherchannel-lacp | switching-etherchannel | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/etherchannel/etherchannel-configuration-guide/m_ethernetchannel.html) |
| iosxe-macsec-policy | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) |
| iosxe-netflow-record | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html) |
| iosxe-netflow-exporter | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html) |
| iosxe-netflow-monitor | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html) |
| iosxe-netflow-interface-attach | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html) |
| iosxe-radius-server | security-aaa | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-dot1x-access-port | security-dot1x | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-mab-fallback | security-mab | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-auth-method-order | security-dot1x | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-dhcp-relay | services-dhcp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services.pdf#page=190) |
| iosxe-dhcp-snooping | security-dhcp-snooping | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/sec-crypto/fhs-sisf/fhs-and-sisf-configuration-guide/dhcp-snooping.html) |
| iosxe-ntp-server | services-time | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services.pdf#page=190) |
| iosxe-snmpv3-user | services-snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/mgmt/management-configuration-guide/snmp-configuration.html) |
| iosxe-syslog-source | services-logging | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services.pdf#page=190) |
| iosxe-ipv6-svi | routing-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/infra/interface-characteristics/interface-characteristics-configuration-guide.html) |
| iosxe-ipv6-acl | security-acl | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/security/acls/acls-configuration-guide/access-control-lists.html) |
| iosxe-vrf-static-route | routing-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-2/configuration_guide/rtng/b_172_rtng_9300_cg/configuring_vrf_lite.pdf#page=25) |
| iosxe-ospf-network-type | routing-ospf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) |
| iosxe-route-map-local-pref | routing-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/command_reference/b_178_9300_cr/unicast_routing_commands.pdf#page=90) |
| iosxe-macsec-should-secure | security-macsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) |
| iosxe-macsec-physical-link | security-macsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) |
| iosxe-v4-exact-order | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=1565) |
| iosxe-v4-ge-le | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=1565) |
| iosxe-v4-host-exact | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=1565) |
| iosxe-v6-ge-le | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=654) |
| iosxe-v4-local-preference | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-route-map-continue.html) |
| iosxe-v6-add-community | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-route-map-continue.html) |
| iosxe-explicit-deny-sequence | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-route-map-continue.html) |
| iosxe-continue-clause | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-route-map-continue.html) |
| iosxe-acl-standard-sequenced-wildcard | acl-standard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/security_commands.html) |
| iosxe-acl-standard-numbered-negative | acl-standard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/security_commands.html) |
| iosxe-acl-extended-tcp-https | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/security_commands.html) |
| iosxe-acl-extended-udp-port-range | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/security_commands.html) |
| iosxe-acl-extended-icmp-echo | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/security_commands.html) |
| iosxe-acl-ipv6-tcp-service | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sec/b_1718_sec_9300_cg/configuring_ipv6_acls.html) |
| iosxe-acl-ipv6-prefix-deny | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sec/b_1718_sec_9300_cg/configuring_ipv6_acls.html) |
| iosxe-system-domain-resolver | domain-and-resolver | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sys_mgmt/b_1718_sys_mgmt_9300_cg/administering_the_device.html) |
| iosxe-system-banner-motd | banners | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sys_mgmt/b_1718_sys_mgmt_9300_cg/administering_the_device.html) |
| iosxe-system-clock-ntp | clock | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sys_mgmt/b_1718_sys_mgmt_9300_cg/administering_the_device.html) |
| iosxe-system-ssh-v2 | ssh | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/security_commands.html) |
| iosxe-system-snmp-metadata | snmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/nmgmt/b_1718_nmgmt_9300_cg.pdf) |
| iosxe-system-lldp-interface | lldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_lldp__lldp_med__and_wired_location_service.html) |
| iosxe-system-syslog-buffer | syslog | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sys_mgmt/b_1718_sys_mgmt_9300_cg/configuring_system_message_logs.html) |
| iosxe-api-netconf | netconf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/configuration/1718/b-1718-programmability-cg/netconf_protocol.html) |
| iosxe-api-restconf | restconf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/configuration/1718/b-1718-programmability-cg/restconf_protocol.html) |
| iosxe-hsrp-v2-high-group | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services/m_fhp-hsrp-v2.html) |
| iosxe-hsrp-track-routing | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services/m_fhp-hsrp-0.html) |
| iosxe-vrrp-v2-timer-priority | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services/m_fhp-vrrp-0.html) |
| iosxe-vrrpv3-ipv6-preempt | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services/m_fhrp-vrrpv3-xe.html) |
| iosxe-glbp-host-dependent | fhrp-glbp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services/m_fhp-glbp-0.html) |
| iosxe-glbp-weighted-forwarder-track | fhrp-glbp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services/m_fhp-glbp-0.html) |
| iosxe-firewall-zone-pair | firewall | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_zbf/configuration/xe-16-9/sec-data-zbf-xe-16-9-book/sec-data-zbf-xe-16-9-book_chapter_0100100.html) |
| iosxe-firewall-zone-self | firewall | Inspect only | [Source](https://www.cisco.com/c/en/us/support/docs/security/ios-firewall/98628-zone-design-guide.html) |
| iosxe-ipsec-ikev2-profile | ipsec-and-ike | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-ikev2-flex.html) |
| iosxe-tls-trustpoint | tls-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-key-exch-ipsec-0.html) |
| iosxe-event-applet-syslog | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/eem/configuration/xe-17/eem-xe-17-book.html) |
| iosxe-active-probe-icmp | active-probes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iap-eot-xe.html) |
| iosxe-counters-threshold-track | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iap-eot-xe.html) |
| iosxe-packet-capture-epc | packet-capture | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/configuration/xe-17/epc-xe-17-book.html) |
| iosxe-span-local | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/mgmt/management-configuration-guide/span.html) |
| iosxe-erspan-source | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/mgmt/management-configuration-guide/span.html) |
| iosxe-netflow-ipfix | netflow-and-ipfix | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/fnetflow/configuration/xe-17/fnf-xe-17-book.html) |
| iosxe-telemetry-periodic | telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/configuration/1715/b_1715_programmability_cg.html) |
| iosxe-gnmi-openconfig | gnmi-and-openconfig | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/configuration/1715/b_1715_programmability_cg.pdf#page=266) |
| iosxe-vendor-api-restconf-acl | vendor-apis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/configuration/1715/b_1715_programmability_cg.html) |
| iosxe-ip-sla-jitter | active-probes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iap-eot-xe.html) |
| iosxe-vtp-transparent | vtp-and-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/vlan/b_1717_vlan_9500_cg/configuring_vtp.html) |
| iosxe-dtp-disabled-access | vtp-and-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/vlan/b_1717_vlan_9500_cg.html) |
| iosxe-private-vlan-isolated | private-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/vlan/vlan-configuration-guide/configure-private-vlan.html) |
| iosxe-private-vlan-promiscuous | private-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/vlan/vlan-configuration-guide/configure-private-vlan.html) |
| iosxe-storm-control | storm-control | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/flowcontrol-stormcontrol/flow-control-and-storm-control-configuration-guide/m-storm-control.html) |
| iosxe-spanning-tree-mst | stp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/lyr2/b_1717_lyr2_9500_cg/configuring_spanning_tree_protocol.html) |
| iosxe-port-security-sticky | port-security | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/port_security.html) |
| iosxe-dot1x-radius | 802-1x-and-mab | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/configuring_ieee_802_1x_port_based_authentication.html) |
| iosxe-dhcp-snooping-alternate | dhcp-snooping | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg.html) |
| iosxe-arp-inspection-source-guard | arp-inspection-and-ip-source-guard | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/configuring_dynamic_arp_inspection.html) |
| iosxe-ipv6-first-hop-security | ipv6-first-hop-security | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/configuring_ipv6_first_hop_security.html) |
| iosxe-mac-acl | mac-acls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg.html) |
| iosxe-copp-class-police | control-plane-policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-plcshp-ctrl-pln-plc-0.html) |
| iosxe-dhcp-server-pool | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_config-dhcp-server-xe.html) |
| iosxe-dhcp-relay-alternate | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_config-dhcp-server-xe.html) |
| iosxe-dhcpv6-stateful | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing.html) |
| iosxe-dns-forwarding | dns-proxy-and-forwarding | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing.html) |
| iosxe-udld-link-detection | link-detection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/lyr2/b_1717_lyr2_9500_cg.html) |
| iosxe-rpf-check | reverse-path-validation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing.html) |
| iosxe-icmp-rate-limit | icmp-and-path-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing.html) |
| iosxe-nat64-prefix | nat64-and-nptv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-pbr-track | policy-based-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iri-pbr-mult-track-0.html) |
| iosxe-ecmp-max-paths | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) |
| iosxe-bfd-ospf | bfd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) |
| iosxe-ripng | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) |
| iosxe-eigrp-named | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) |
| iosxe-ospfv3 | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) |
| iosxe-isis | is-is | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) |
| iosxe-igp-frr | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) |
| iosxe-route-redistribution | redistribution | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) |
| iosxe-bgp-prefix-limit | prefix-limits | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-bgp-route-reflector | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-rpki-cache | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-origin-as-0.pdf#page=5) |
| iosxe-bgp-flowspec | flowspec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) |
| iosxe-igmp-snooping | snooping | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/ip_multicast_routing.html) |
| iosxe-igmp-version | igmp-and-mld | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-multicast/b-ip-multicast/m_imc_customizing_igmp-0.html) |
| iosxe-pim-rp | pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-multicast/b-ip-multicast/m_imc_basic_cfg-0.html) |
| iosxe-msdp-peer | msdp-and-anycast-rp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-multicast/b-ip-multicast/m_imc_msdp_im_pim_sim.html) |
| iosxe-multicast-vrf | vpn-multicast | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-multicast/b-ip-multicast.html) |
| iosxe-mpls-forwarding | mpls-forwarding | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-mpls-cisco-rtrs.html) |
| iosxe-ldp-router-id | ldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-ldp-overview.html) |
| iosxe-rsvp-te-tunnel | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-te-enhance-xe.html) |
| iosxe-l2vpn-vpws | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-any-transport-xe.html) |
| iosxe-vpls | vpls | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-mp-vpls.html) |
| iosxe-l3vpn-vrf | l3vpn | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/mpls-virtual-private-networks.html) |
| iosxe-sr-mpls-ospf | sr-mpls | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_intro-seg-routing.html) |
| iosxe-sr-te-ospf | sr-policy-and-pcep | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_sr-te-ospf.html) |
| iosxe-srv6-locator | srv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-17/segrt-xe-17-book/m_srv6.html) |
| iosxe-gre-tunnel | gre-and-ip-tunnels | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_config-nhrp-0.html) |
| iosxe-dmvpn-nhrp | dmvpn-and-nhrp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_config-nhrp-0.html) |
| iosxe-vxlan-nve | vxlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/evpn-vxlan-layer-2.html) |
| iosxe-evpn-mpls | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-evpn-over-mpls.html) |
| iosxe-otv-overlay | otv | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-confg.html) |
| iosxe-qos-classification | classification | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-plcshp-oview-0.html) |
| iosxe-qos-marking | marking-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-plcshp-oview-0.html) |
| iosxe-qos-policing | policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-plcshp-oview-0.html) |
| iosxe-qos-shaping | shaping-and-scheduling | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-plcshp-oview-0.html) |
| iosxe-acl-binding | acl-bindings | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing.html) |
| iosxe-remote-access-ssh-vty | console-and-vty | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn.html) |
| iosxe-cdp-suppression | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/nmgmt/b_1715_nmgmt_9300_cg.pdf#page=75) |
| iosxe-cdp-v1-edge | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/nmgmt/b_1715_nmgmt_9300_cg.pdf#page=75) |
| iosxe-cdp-v2-edge | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/nmgmt/b_1715_nmgmt_9300_cg.pdf#page=75) |
| iosxe-loopback-host-route | loopback | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/access/isr4400/software/configuration/xe-17/isr4400-sw-config-xe-17/basic_router_configuration.pdf#page=5) |
| iosxe-numbered-community-pairs | community-sets | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-external-sp-0.html) |
| iosxe-numbered-community-legacy | community-sets | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-external-sp-0.html) |
| iosxe-ordered-as-transit | as-path-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-external-sp-0.html) |
| iosxe-ordered-as-local | as-path-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-external-sp-0.html) |
| iosxe-mgmt-vrf-port | management-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_ethernet_management_port.html) |
| iosxe-console-timeout | console-and-vty | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/16-5/configuration_guide/sec/b_165_sec_9500_cg/configuring_secure_shell__ssh.pdf) |
| iosxe-vty-ssh-only | console-and-vty | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/16-5/configuration_guide/sec/b_165_sec_9500_cg/configuring_secure_shell__ssh.pdf) |
| iosxe-local-user-privilege-stub | local-users-and-rbac | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-authentifcn-0.html) |
| iosxe-aaa-local-login-list | aaa-method-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-authentifcn-0.html) |
| iosxe-aaa-exec-authorization-list | aaa-method-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-authorizatn-0.html) |
| iosxe-tacacs-named-server-group | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-tacacs-0.html) |
| iosxe-tftp-read-only-file-map | file-services | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_ifs-file-trans-0.html) |
| iosxe-asr900-install-boot-path | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ha/configuration/xe-3s/asr903/17-1-1/b-ha-xe-17-1-asr900/m_installing_upgrading_software.html) |
| iosxe-config-archive-log | configuration-transactions | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_cm-config-logger-0.html) |
| iosxe-routed-port | routed-ethernet | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/infra/interface-characteristics/interface-characteristics-configuration-guide.html) |
| iosxe-static-fdb-entry | bridging-and-fdb | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/configuration_guide/sys_mgmt/b_1712_sys_mgmt_9300_cg.pdf) |
| iosxe-ospf-stub-area | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) |
| iosxe-ospf-nssa-area | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) |
| iosxe-ospf-multiple-area-membership | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) |
| iosxe-bgp-local-as-process | instance-and-as | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-bgp-peer-session-template | templates | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-bgp-peer-policy-template | templates | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-bgp-additional-path-selection | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-additional-paths.html) |
| iosxe-bgp-missing-med-preference | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-int-features-0.html) |
| iosxe-bgp-inbound-update-retention | policy-attachment | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-soft-config.html) |
| iosxe-bgp-link-state-export | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_segment-routing-bgp-ls.html) |
| iosxe-evpn-all-active-ethernet-segment | evpn-multihoming | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-ce-evpn-multihoming.html) |
| iosxe-evpn-distributed-anycast-gateway | anycast-gateway | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-evpn-over-mpls.html) |
| iosxe-otv-site-id | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-confg.html) |
| iosxe-otv-overlay-multicast | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-confg.html) |
| iosxe-lisp-ipv4-itr | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irl-cfg-lisp.html) |
| iosxe-endpoint-tracking-policy-stub | ipv6-first-hop-security | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-14/command_reference/b_1714_9300_cr/security_commands.html) |
| iosxe-system-location-contact | snmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/snmp/configuration/xe-17-x/snmp-xe-17-book/nm-snmp-cfg-snmp-support.html) |
| iosxe-nd-ra-interval-30 | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html) |
| iosxe-nd-ra-interval-90 | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html) |
| iosxe-bmp-collector-peer | bgp-monitoring | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_bgp_monitoring_protocol.html) |
| iosxe-bmp-collector-restart | bgp-monitoring | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_bgp_monitoring_protocol.html) |
| iosxe-nd-advertisement-window | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=719) |
| iosxe-nd-default-withdrawal | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=719) |
| iosxe-nd-dhcp-flags | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=719) |
| iosxe-nd-reachability-and-retries | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=719) |
| iosxe-sip-target-voip | voice-and-sip | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/voice/cube/ios-xe/config/ios-xe-book.pdf#page=103) |
| iosxe-host-app-management | application-hosting | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/command/179/b_179_programmability_cr.pdf#page=25) |
| iosxe-ips-protection-security | threat-and-content-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_utd/configuration/xe-17/sec-data-utd-xe-17-book.pdf#page=51) |
| iosxe-autoinstall-tftp-option | zero-touch-provisioning | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/fundamentals/configuration/xe-16-6/fundamentals-xe-16-6-book.pdf#page=59) |
| iosxe-smart-license-offline-transport | licensing | Typed | [Source](https://www.cisco.com/c/en/us/support/docs/ios-nx-os-software/ios-xe-17/217046-configure-smart-licensing-using-policy-o.pdf#page=15) |
| iosxe-stackwise-virtual-domain | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/products/collateral/switches/catalyst-9000/nb-06-cat-9k-stack-wp-cte-en.html) |
| iosxe-c8000v-bundle-boot-variable | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/access-and-use-the-grub-mode/accessing-and-using-the-grub-mode.html) |
| iosxe-pnp-https-profile | zero-touch-provisioning | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/pnp/configuration/xe-16-6/pnp-xe-16-6-book.html) |
| iosxe-pnp-https-backup-ipv6 | zero-touch-provisioning | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/pnp/configuration/xe-16-6/pnp-xe-16-6-book.html) |
| iosxe-eigrp-classic-passive | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_ire-enhanced-igrp.html) |
| iosxe-eigrp-named-interface | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_ire-enhanced-igrp.html) |
| iosxe-eigrp-named-topology | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_ire-enhanced-igrp.html) |
| iosxe-persistent-cns-initial-no-persist | zero-touch-provisioning | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cns/configuration/xe-16-11/cns-xe-16-11-book.pdf#page=18) |
| iosxe-persistent-vty-ssh-source-filter | console-and-vty | Typed | [Source](https://www.cisco.com/c/en/us/support/docs/security-vpn/secure-shell-ssh/4145-ssh.html) |
| iosxe-persistent-config-archive | failure-and-upgrade-behavior | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/config-mgmt/configuration/xe-17/config-mgmt-xe-17-book.pdf#page=76) |
| iosxe-persistent-dual-supervisor-sso | redundancy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/17-18/configuration_guide/ha/b_1718_ha_9400_cg.pdf#page=19) |
| iosxe-bgp-limit-vrf-warning-only | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-bgp-limit-ipv6-restart | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_irg-max-prefix.html) |
| iosxe-bgp-rr-ipv6-client | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=1143) |
| iosxe-prefix-limit-default-af | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-flexvpn-authorization-pool | remote-access | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-flex-serv-0.html) |
| iosxe-bgp-vrf-prefix-limit-restart | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-max-prefix.html) |
| iosxe-bgp-ipv6-af-limit-warning-only | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-max-prefix.html) |
| iosxe-bgp-ipv4-af-ibgp-reflection-policy | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-session-binding-ipv4 | templates | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-policy-inheritance-sequence | templates | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_irg-basic-net-0.html) |
| iosxe-nat44-pool-pat | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html) |
| iosxe-nat44-static-two-ports | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html) |
| iosxe-nat44-host-only | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html) |
| iosxe-bgp-med-comparison-pair | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp1.html) |
| iosxe-bgp-add-paths-all | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-additional-paths.html) |
| iosxe-bgp-add-paths-three | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-additional-paths.html) |
| iosxe-l2-vlan-scope | dhcp-snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/ip/b_1717_ip_9500_cg/configuring_dhcp.html) |
| iosxe-l2-guard-client | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/command_reference/b_1717_9500_cr/security_commands.html) |
| iosxe-l2-dai-boundary | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/configuring_dynamic_arp_inspection.html) |
| iosxe-relay6-paired | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_ip6-dhcp-rel-agent-xe-2.html) |
| iosxe-relay6-link-local | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_ip6-dhcp-rel-agent-xe-2.html) |
| iosxe-static-fdb-access | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/configuration_guide/sys_mgmt/b_1712_sys_mgmt_9300_cg.pdf#page=55) |
| iosxe-static-fdb-trunk | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/configuration_guide/sys_mgmt/b_1712_sys_mgmt_9300_cg.pdf#page=55) |
| iosxe-igmp-snooping-address | snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/ip_multicast_routing.html) |
| iosxe-igmp-snooping-two-vlans | snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/ip_multicast_routing.html) |
| iosxe-igmp-snooping-querier-off | snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/ip_multicast_routing.html) |
| iosxe-otv-multicast-overlay-edge | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/lan-wan/lan-wan/m_wan-otv-confg.html) |
| iosxe-otv-overlay-isis-timers | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/lan-wan/lan-wan/m_wan-otv-confg.html) |
| iosxe-otv-overlay-vlan-service-instance | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/lan-wan/lan-wan/m_wan-otv-confg.html) |
| iosxe-ethernet-wan-qinq-routed-handoff | ethernet-wan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/lan-wan/lan-wan/m_lsw-conf-rout-vlan.html) |
| iosxe-ethernet-wan-evc-qos | ethernet-wan | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-evc.html) |
| iosxe-rip-ethernet-extranet | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html) |
| iosxe-ipoe-dhcp-isg-subscriber | bng-and-service-policies | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m_isg-acess-ip-sess-0.html) |
| iosxe-remote-access-flexvpn-ipv6-ethernet | remote-access | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-flex-serv-0.html) |
| iosxe-rip-partner-key-reference | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irr-cfg-info-prot-0.pdf#page=23) |
| iosxe-rip-ethernet-metrics | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_rip/command/reference/irr_book/irr_rip.html) |
| iosxe-rip-ethernet-timers | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_rip/command/reference/irr_book/irr_rip.html) |
| iosxe-rip-conditional-default | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios/iproute_rip/command/reference/irr_book/irr_rip.html) |
| iosxe-mab-global-and-access | security-mab | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-auth-mab-dot1x-order | security-dot1x | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) |
| iosxe-vpn-targets-ipv4-symmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/mpls-vpn-vrf-cli-for-ipv4-and-ipv6-vpns.html) |
| iosxe-vpn-targets-ipv4-asymmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/mpls-vpn-vrf-cli-for-ipv4-and-ipv6-vpns.html) |
| iosxe-vpn-targets-ipv4-receive | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/mpls-vpn-vrf-cli-for-ipv4-and-ipv6-vpns.html) |
| iosxe-vpn-targets-ipv6-symmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/mpls-vpn-vrf-cli-for-ipv4-and-ipv6-vpns.html) |
| iosxe-vpn-targets-ipv6-asymmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/mpls-vpn-vrf-cli-for-ipv4-and-ipv6-vpns.html) |
| iosxe-vpn-targets-ipv6-receive | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/mpls-vpn-vrf-cli-for-ipv4-and-ipv6-vpns.html) |
| iosxe-evpn-ibgp-source | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-evpn-over-mpls.html) |
| iosxe-vxlan-nve-ingress-vni-39001 | vxlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/application-services/application-services/evpn-vxlan-layer-2.html) |
| iosxe-evpn-esi-all-active-port-channel-101 | evpn-multihoming | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/xe-16-12/mp-l2-vpns-xe-16-12-book/evpn-multihoming.pdf) |
| iosxe-evpn-bdi-dual-stack | anycast-gateway | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-evpn-over-mpls.html) |
| iosxe-evpn-esi-single-active | evpn-multihoming | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-ce-evpn-multihoming.html) |
| iosxe-rpki-nondefault-port | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=1547) |
| iosxe-rpki-ipv6-cache | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=1547) |
| iosxe-dhcpv4-multi-dns-22 | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_config-dhcp-server-xe.html) |
| iosxe-dhcpv4-excluded-and-lease-23 | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_config-dhcp-server-xe.html) |
| iosxe-partner-ospf-static | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=2757) |
| iosxe-partner-ospf-connected | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=2757) |
| iosxe-dhcp-vrf-pool-exclusion | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/configuration/1718/b-1718-programmability-cg/Provisioning.html) |
| iosxe-trustpoint-url-subject-crl | tls-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services.pdf#page=116) |
| iosxe-span-two-ingress-sources | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/mgmt/management-configuration-guide/span.html) |
| iosxe-ospf-stub-and-nssa | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) |
| iosxe-ikev2-policy-independent | ipsec-and-ike | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-ikev2-flex.html) |
| iosxe-range-ten-gig-active | ethernet-interface-range | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-10/configuration_guide/int_hw/b_1710_int_and_hw_9300_cg/configuring_interface_characteristics.html) |
| iosxe-range-stack-uplinks | ethernet-interface-range | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-10/configuration_guide/int_hw/b_1710_int_and_hw_9300_cg/configuring_interface_characteristics.html) |
| iosxe-range-trunk-native | ethernet-interface-range | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-10/configuration_guide/int_hw/b_1710_int_and_hw_9300_cg/configuring_interface_characteristics.html) |
| iosxe-dhcp-snooping-trusted-trunk | security-dhcp-snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/sec-crypto/fhs-sisf/fhs-and-sisf-configuration-guide/dhcp-snooping.html) |
| iosxe-dai-ip-source-guard-access | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/configuring_dynamic_arp_inspection.html) |
| iosxe-dhcpv6-stateful-prefix-dns | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book.pdf#page=39) |
| iosxe-dhcpv6-stateful-prefix-options-only | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book.pdf#page=39) |
| iosxe-dhcpv6-stateless-info | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_ip6-dhcp-stateless-xe.html) |
| iosxe-dhcpv6-prefix-default | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book.pdf#page=39) |
| iosxe-dhcpv6-prefix-infinite | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book.pdf#page=39) |
| iosxe-dhcpv6-prefix-multiple | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book.pdf#page=39) |
| iosxe-dhcpv6-delegate-48 | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_dhcpv6-bb.html) |
| iosxe-dhcpv6-delegate-56 | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_dhcpv6-bb.html) |
| iosxe-dhcpv6-delegate-64 | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_dhcpv6-bb.html) |
| iosxe-vpws-tagged-pw-class | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-any-transport-xe.html) |
| iosxe-vpws-port-mode-mpls | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-any-transport-xe.html) |
| iosxe-manual-vfi-two-peers | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-mp-vpls.html) |
| iosxe-efp-symmetric-102 | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr920/configuration/guide/ce/17-1-1/b-ce-xe-17-1-asr920/b-ce-xe-17-1-asr920_chapter_010.html) |
| iosxe-efp-symmetric-103 | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr920/configuration/guide/ce/17-1-1/b-ce-xe-17-1-asr920/b-ce-xe-17-1-asr920_chapter_010.html) |
| iosxe-manual-vfi-bridge-efp | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-mp-vpls.html) |
| iosxe-qinq-dot1q-tunnel-port | dot1q-tunnel-switchport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/layer2/configuration/xe-16-12/layer2-tunneling-config-book/layer2-config-16-12-book_chapter_00.html) |
| iosxe-qinq-service-instance-bridge-domain | ethernet-service-instance-qinq-bridge | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr920/configuration/guide/ce/17-1-1/b-ce-xe-17-1-asr920/b-ce-xe-17-1-asr920_chapter_010.html) |
| iosxe-te-rsvp-tunnel-dynamic | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-te-enhance-xe.html) |
| iosxe-te-rsvp-backup-option | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-te-enhance-xe.html) |
| iosxe-sr-mpls-global | segment-routing-mpls-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-16-8/segrt-xe-16-8-book.pdf#page=116) |
| iosxe-sr-ospf-process | segment-routing-mpls-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-16-8/segrt-xe-16-8-book.pdf#page=116) |
| iosxe-sr-te-dynamic-path | segment-routing-mpls-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-16-8/segrt-xe-16-8-book.pdf#page=116) |
| iosxe-sr-te-explicit-path | segment-routing-mpls-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-16-8/segrt-xe-16-8-book.pdf#page=116) |
| iosxe-ospf-remote-lfa | ospf-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-ipfrr-lfa.html) |
| iosxe-srgb-short | segment-routing-mpls-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-17/segrt-xe-17-book/m_intro-seg-routing.html) |
| iosxe-srgb-qualified | segment-routing-mpls-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-17/segrt-xe-17-book/m_intro-seg-routing.html) |
| iosxe-ospf-repair-dependency | ospf-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-ipfrr-lfa.html) |
| iosxe-te-ospf-autoroute | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-te-enhance-xe.html) |
| iosxe-te-named-interarea | mpls-rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/mpls/mpls/m_mp-te-interarea-tun_xe.html) |
| iosxe-link-state-implicit | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_segment-routing-bgp-ls.html) |
| iosxe-link-state-two-collectors | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_segment-routing-bgp-ls.html) |
| iosxe-link-state-min-boundary | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_segment-routing-bgp-ls.html) |
| iosxe-link-state-max-boundary | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_segment-routing-bgp-ls.html) |
| iosxe-link-state-two-sources | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_segment-routing-bgp-ls.html) |
| iosxe-qos-wred-dscp-mode | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/qos_commands.html) |
| iosxe-qos-wred-af11-threshold | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/qos_commands.html) |
| iosxe-qos-wred-ef-threshold | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/qos_commands.html) |
| iosxe-qos-dscp-queue-limit | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/qos_commands.html) |
| iosxe-wred-two-dscp-thresholds | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/qos/b_1718_qos_9300_cg/configuring_weighted_random_early_detection.html) |
| iosxe-vtp-transparent-explicit | switching-vtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/vlan/b_1717_vlan_9500_cg/configuring_vtp.html) |
| iosxe-vtp-domain-transparent | switching-vtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/vlan/b_1717_vlan_9500_cg/configuring_vtp.html) |
| iosxe-vtp-version-3 | switching-vtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/vlan/b_1717_vlan_9500_cg/configuring_vtp.html) |
| iosxe-dtp-auto | switching-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/vlan/vlan-configuration-guide/configure-vlan-trunks.html) |
| iosxe-dtp-desirable | switching-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/vlan/vlan-configuration-guide/configure-vlan-trunks.html) |
| iosxe-dtp-suppressed-trunk | switching-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/vlan/vlan-configuration-guide/configure-vlan-trunks.html) |
| iosxe-mst-region-map | switching-mstp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/command_reference/b_1718_9500_cr/layer_2_3_commands.html) |
| iosxe-mst-instance-priority | switching-mstp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/command_reference/b_1718_9500_cr/layer_2_3_commands.html) |
| iosxe-autonomous-dmvpn-mgre-spoke | dmvpn-and-nhrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/security-vpn/security-vpn/m_sec-conn-dmvpn-dmvpn-0.html) |
| iosxe-dmvpn-mgre-hub-ethernet | dmvpn-and-nhrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/security-vpn/security-vpn/m_sec-conn-dmvpn-dmvpn-0.html) |
| iosxe-dmvpn-mgre-spoke-nhs-nbma | dmvpn-and-nhrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/security-vpn/security-vpn/m_sec-conn-dmvpn-dmvpn-0.html) |
| iosxe-flowspec-af-typed | flowspec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_bgp-flow-specification-client.html) |
| iosxe-ospfv3-classic-ethernet-attachment | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html) |
| iosxe-ospfv3-af-p2p-cost-timers | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html) |
| iosxe-ospfv3-af-broadcast-priority | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html) |
| iosxe-ospfv3-af-retransmit-transmit-delay | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html) |
| iosxe-ospfv3-classic-process-override | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html) |
| iosxe-ospfv3-inherited-all-instances | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html) |
| iosxe-ospfv3-ipv6-process-overrides | ospfv3 | Typed | [Source](https://github.com/YangModels/yang/blob/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xe/17151/Cisco-IOS-XE-ospfv3.yang) |
| iosxe-file-services-scp-enable | file-services | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/security-vpn/security-vpn/m_sec-usr-ssh-sec-copy-0.html) |
| iosxe-eem-notice-routed-port | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_eem-policy-cli.html) |
| iosxe-eem-notice-high-watermark | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_eem-policy-cli.html) |
| iosxe-eem-notice-process-change | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_eem-policy-cli.html) |
| iosxe-archive-bootflash-periodic | configuration-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_cm-config-versioning.html) |
| iosxe-archive-flash-write-trigger | configuration-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_cm-config-versioning.html) |
| iosxe-archive-change-log-secure | configuration-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_cm-config-logger-0.html) |
| iosxe-archive-combined-local-policy | configuration-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_cm-config-versioning.html) |
| iosxe-radius-endpoint-default-ports | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sec/b_1718_sec_9300_cg/configuring_radius.html) |
| iosxe-radius-endpoint-auth-accounting-ports | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sec/b_1718_sec_9300_cg/configuring_radius.html) |
| iosxe-radius-endpoint-auth-port-only | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sec/b_1718_sec_9300_cg/configuring_radius.html) |
| iosxe-radius-group-one-named-member | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/sec-crypto/radius/radius-configuration-guide/radius.html) |
| iosxe-radius-group-two-named-members-ordered | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/sec-crypto/radius/radius-configuration-guide/radius.html) |
| iosxe-named-tacacs-server-group | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=2025) |
| iosxe-named-tacacs-ipv6 | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_aaa/configuration/xe-3se/3650/sec-usr-aaa-xe-3se-3650-book/ip6-tacacs.html) |
| iosxe-tacacs-dual-group-order | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=2025) |
| iosxe-ospf-max-paths-1 | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/17-18/configuration_guide/rtng/b_1718_rtng_9200_cg/protocol_independent_features.html) |
| iosxe-ospf-max-paths-2 | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/17-18/configuration_guide/rtng/b_1718_rtng_9200_cg/protocol_independent_features.html) |
| iosxe-ospf-max-paths-4 | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/17-18/configuration_guide/rtng/b_1718_rtng_9200_cg/protocol_independent_features.html) |
| iosxe-ospf-max-paths-16 | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/17-18/configuration_guide/rtng/b_1718_rtng_9200_cg/protocol_independent_features.html) |
| iosxe-asr900-install-boot-local | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ha/configuration/xe-3s/asr903/17-1-1/b-ha-xe-17-1-asr900/m_installing_upgrading_software.html) |
| iosxe-17-nat64-dynamic-pat | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-17-nat64-vrf-aware-pat | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-17-nat64-static-v6v4 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-nat64-ethernet-translation | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-nat64-synthesis-32 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-nat64-synthesis-40 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-nat64-synthesis-48 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-nat64-synthesis-56 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-nat64-synthesis-64 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-nat64-synthesis-96 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-nat64-ethernet-vrf-tagged | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) |
| iosxe-rmon-local-error-log | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs4200/configuration/guide/netmgmt/17-1-1/b-rmon-17-1-1-ncs4200.html) |
| iosxe-rmon-absolute-if-counter | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/rmon/configuration/xe-16-6/rmon-xe-16-6-book/Configuring_RMON_Support.html) |
| iosxe-17-zbf-http-inspect-default-drop | firewall | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-zone-pol-fw-xe.html) |
| iosxe-17-zbf-self-zone-pass | firewall | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-zone-pol-fw-xe.html) |
| iosxe-17-zbf-class-default-pass | firewall | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-zone-pol-fw-xe.html) |
| iosxe-zbf-ethernet-membership | firewall | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_zbf/configuration/xe-16-9/sec-data-zbf-xe-16-9-book/sec-zone-pol-fw.html) |
| iosxe-zbf-tagged-membership | firewall | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_zbf/configuration/xe-16-9/sec-data-zbf-xe-16-9-book/sec-zone-pol-fw.html) |
| iosxe-otv-multicast-overlay-projection | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-confg.html) |
| iosxe-otv-multiple-data-groups | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-confg.html) |
| iosxe-otv-isis-timers | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-confg.html) |
| iosxe-otv-unicast-server-self | otv | Typed | [Source](https://www.cisco.com/c/en/us/support/docs/routers/asr-1000-series-aggregation-services-routers/117158-configure-otv-00.html) |
| iosxe-otv-unicast-client-single | otv | Typed | [Source](https://www.cisco.com/c/en/us/support/docs/routers/asr-1000-series-aggregation-services-routers/117158-configure-otv-00.html) |
| iosxe-otv-unicast-server-primary | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-adj-server.html) |
| iosxe-otv-unicast-server-secondary | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-adj-server.html) |
| iosxe-otv-unicast-client-redundant | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-adj-server.html) |
| iosxe-otv-unicast-client-alternate-site | otv | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-adj-server.html) |
| iosxe-slp-transport-automatic | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sl_using_policy/b-sl-using-policy/task_library.html) |
| iosxe-slp-transport-callhome | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sl_using_policy/b-sl-using-policy/task_library.html) |
| iosxe-slp-transport-cslu | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sl_using_policy/b-sl-using-policy/task_library.html) |
| iosxe-slp-transport-smart | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sl_using_policy/b-sl-using-policy/task_library.html) |
| iosxe-lisp-itr-v4-role | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irl-cfg-lisp.html) |
| iosxe-lisp-itr-v6-role | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv6-config-cmds.html) |
| iosxe-lisp-itr-v4-two | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irl-cfg-lisp.html) |
| iosxe-lisp-itr-v6-resolver | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv6-config-cmds.html) |
| iosxe-lisp-itr-v6-over-v4 | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv6-config-cmds.html) |
| iosxe-lisp-itr-v4-over-v6 | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irl-cfg-lisp.html) |
| iosxe-lisp-itr-dual | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irl-cfg-lisp.html) |
| iosxe-iox-service-enable | application-hosting | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/command/1713/b_1713_programmability_cr/programmability.html) |
| iosxe-ethernet-icmp-redirect-off | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iap-ipserv-xe.html) |
| iosxe-ethernet-icmp-suppress-errors | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iap-ipserv-xe.html) |
| iosxe-srv6-global-usid-locator | srv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-17/segrt-xe-17-book/m_srv6.html) |
| iosxe-cgn-explicit-traditional | carrier-grade-nat | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-16/nat-xe-16-book/iadnat-cgn.html) |
| iosxe-continue-next-deny | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-route-map-continue.html) |
| iosxe-aging-scope-discard | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/cdp-lldp-mac-udld/cdp-lldp-mac-udld-configuration-guide/c-configure-mac.html) |

## iosxe_sdwan

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| iosxe-sdwan-system-identity | sdwan-system | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html) |
| iosxe-sdwan-transport-interface | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html) |
| iosxe-sdwan-transport-interface-bind | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html) |
| iosxe-sdwan-service-vrf | sdwan-service-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-service-interface | sdwan-service-interface | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-omp-config | sdwan-omp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-service-bgp | sdwan-routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-service-prefix-policy | sdwan-routing-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-omp-bgp-policy | sdwan-routing-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=73) |
| iosxe-sdwan-omp-route-advertisement | sdwan-omp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-system-logging | sdwan-system-services | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-cli-template-acl | sdwan-cli-template | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-cli-addon-description | sdwan-cli-template | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-add-on-feature-templates.html) |
| iosxe-sdwan-service-ospf | sdwan-routing-ospf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/ospf-ospfv3-protocol-ref/configure-ospf.html) |
| iosxe-sdwan-static-route-service-vrf | sdwan-service-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.html) |
| iosxe-sdwan-transport-static-route | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-service-dhcp-relay | sdwan-service-interface | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.html) |
| iosxe-sdwan-service-nat | sdwan-service-nat | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/solutions/CVD/SDWAN/cisco-sdwan-zscaler-deploy-guide.html) |
| iosxe-sdwan-service-qos | sdwan-service-qos | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/qos/ios-xe-17/qos-book-xe/forwarding-qos.html) |
| iosxe-sdwan-system-dns | sdwan-system-services | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-transport-tunnel-interface | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html) |
| iosxe-sdwan-sdwan-allow-service | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html) |
| iosxe-sdwan-vrf-interface-svi | sdwan-service-interface | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.html) |
| iosxe-sdwan-service-bgp-network | sdwan-routing-bgp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-service-bgp-redistribute-omp | sdwan-routing-bgp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| iosxe-sdwan-route-policy-prefix-filter | sdwan-routing-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=73) |
| iosxe-sdwan-manager-mode-cli-template | sdwan-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/configure-devices1.html) |
| iosxe-sdwan-interface-tunnel-cli | sdwan-transport | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-syslog-manager-template | sdwan-management | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) |
| iosxe-sdwan-service-bgp-outbound-policy | sdwan-routing-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) |
| cedge-v4-exact-list | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) |
| cedge-v4-length-range | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) |
| cedge-v6-exact-list | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) |
| cedge-data-v4-exact-only | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) |
| cedge-v4-local-preference | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-routemap.html) |
| cedge-v4-add-community | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-routemap.html) |
| cedge-v6-deny-list | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-routemap.html) |
| cedge-set-metric-extension | route-map | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-routemap.html) |
| cedge-acl-standard-sources | acl-standard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html) |
| cedge-acl-standard-negative | acl-standard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html) |
| cedge-acl-extended-tcp-web | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html) |
| cedge-acl-extended-udp-range | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html) |
| cedge-acl-extended-icmp | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html) |
| cedge-acl-ipv6-sequence-port | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html) |
| cedge-acl-ipv6-prefix-deny | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html) |
| iosxe-sdwan-system-domain-resolver | domain-and-resolver | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-system-banner | banners | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-logging-commands.html) |
| iosxe-sdwan-system-clock | clock | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ntp-commands.html) |
| iosxe-sdwan-system-ssh | ssh | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) |
| iosxe-sdwan-system-snmp-metadata | snmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) |
| iosxe-sdwan-system-lldp | lldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) |
| iosxe-sdwan-system-syslog | syslog | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-logging-commands.html) |
| iosxe-sdwan-cedge-vrrp-ipv4 | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-cedge-vrrp-ipv6 | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-cedge-hsrp-group | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-hsrp-commands.html) |
| iosxe-sdwan-cedge-hsrp-v2-timers | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-hsrp-commands.html) |
| iosxe-sdwan-bgp-neighbor-ipv4-basic | bgp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-bgp-service-vrf-address-family | bgp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-bgp-omp-redistribution | bgp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-ospf-service-network-and-router-id | ospf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html) |
| iosxe-sdwan-ospf-area-range | ospf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html) |
| iosxe-sdwan-ospf-max-metric-startup | ospf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html) |
| iosxe-sdwan-eigrp-service-vrf-network | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-eigrp-commands.html) |
| iosxe-sdwan-eigrp-omp-redistribute-metric | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-eigrp-commands.html) |
| iosxe-sdwan-rip-v2-service-network | rip | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html) |
| iosxe-sdwan-rip-v2-interface-policy | rip | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html) |
| iosxe-sdwan-aaa-named-local-login-list | aaa | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) |
| iosxe-sdwan-aaa-radius-fallback-list | aaa | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) |
| iosxe-sdwan-aaa-tacacs-login-and-accounting | aaa | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) |
| iosxe-sdwan-evc-name | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cfm-commands.html#GUID-55D456C5-68D3-468F-84F1-BB913E9F0122__GUID-040DB5A8-F109-4078-BF92-77255941C13C) |
| iosxe-sdwan-cts-manual | trustsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cisco-trustsec.html#GUID-C7074D33-756F-460A-92EB-33D8997D8B88__GUID-D11E61C9-7B72-4CC3-A975-55736BCA90EC) |
| iosxe-sdwan-pki-anchor | tls-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html#GUID-0447E1FC-0851-4A3F-A727-8CAEEFB84A62__GUID-F0D2B53E-88E1-44F5-9BFC-BBB88534F4AD) |
| iosxe-sdwan-ike-policy | ipsec-and-ike | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html#GUID-72D11419-977D-46B3-8C71-DFA5D9961D48__GUID-580D327F-9140-44A3-BFB8-5F994EF280EB) |
| iosxe-sdwan-processor-threshold | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html#ariaid-title11) |
| iosxe-sdwan-lacp-passive | port-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#ariaid-title3) |
| iosxe-sdwan-service-dhcp | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-E89D0701-3F0B-418E-BAD8-B526CA67C103__GUID-690044EC-027E-4751-9604-A2684D2D48AE) |
| iosxe-sdwan-community-allow | community-sets | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#ariaid-title16) |
| iosxe-sdwan-community-deny | community-sets | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#ariaid-title16) |
| iosxe-sdwan-ssm-map-dns | igmp-and-mld | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-E09089F4-4E9C-4AE3-AAF7-A4823D98D3FA__GUID-B8145A74-9697-4458-BAC1-CED2817A5A67) |
| iosxe-sdwan-aspath-filter | as-path-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/private-app-access.html) |
| iosxe-sdwan-sig-action | cloud-and-security-integration | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html#ariaid-title58) |
| iosxe-sdwan-dot1q-cos | marking-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=683) |
| iosxe-sdwan-dot1x-global | 802-1x-and-mab | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html#GUID-E89ABE77-BFD2-4CA6-AA6E-0C39BD4A7E9D__GUID-5496A985-B051-49AA-B7AA-E959827C7589) |
| iosxe-sdwan-port-protection | port-security | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html#GUID-3DA52081-AA0F-4994-9670-9C6976FBF5AB__GUID-7C32FC9E-F37D-40FF-88C3-D9DE673A8AC1) |
| iosxe-sdwan-scp-service | file-services | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html#GUID-813D5C5A-C265-4248-A45F-CE4AC5D086BC__GUID-A1B5A33B-5CB3-4CEC-904B-AABA0F07B5EB) |
| iosxe-sdwan-confirm-5 | failure-and-upgrade-behavior | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html#ariaid-title22) |
| iosxe-sdwan-confirm-20 | failure-and-upgrade-behavior | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html#ariaid-title22) |
| iosxe-sdwan-confirm-60 | failure-and-upgrade-behavior | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html#ariaid-title22) |
| iosxe-sdwan-ips-unified | threat-and-content-policy | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-utd-commands.html#ariaid-title7) |
| iosxe-sdwan-zone-pair-prerequisites | firewall | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-zone-based-firewall-commands.html#GUID-4D174448-FE96-4F77-885D-4173E5244C64__GUID-4EA90724-2FCF-4ADE-B471-B762A87154F0) |
| iosxe-sdwan-switch-trunk | trunk-vlans | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#GUID-BFCCE54B-BC36-40C0-92AB-C3321364A008__GUID-FCCB6F48-5B64-4738-AA01-CFCF2B78B0DF) |
| iosxe-sdwan-service-loopback | loopback | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#GUID-0D6BDFCD-3FBB-4D26-A274-C1221F8592DF__GUID-200AC4FB-35A8-4565-A515-5B532C39CD38) |
| iosxe-sdwan-service-ethernet | routed-ethernet | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#GUID-81BCCDD5-5964-494E-B47C-E0F625125B0E__GUID-E30C5E70-E652-4485-A200-9314A478DC14) |
| iosxe-sdwan-oob-interface | management-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.pdf#page=12) |
| iosxe-sdwan-oob-reachability | management-vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-C113D412-DF30-4450-880E-0E9004C10E13__GUID-3ED9E957-7388-416C-95D9-0D039D1B6C32) |
| iosxe-sdwan-addon-interface | configuration-groups | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/config-groups/configuration-group-guide/m-CLI-profile-config-group.html) |
| iosxe-sdwan-addon-multi-mode | configuration-groups | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/config-groups/configuration-group-guide/m-CLI-profile-config-group.html) |
| iosxe-sdwan-gre-service | gre-and-ip-tunnels | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x.pdf#page=617) |
| iosxe-sdwan-ospfv3-lan | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/ospf-ospfv3-protocol-ref/configure-ospfv3-ipsec-authentication.html) |
| iosxe-sdwan-flow-visibility-dual | netflow-and-ipfix | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html#ariaid-title19) |
| iosxe-sdwan-service-vrf-high | service-vpns | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.pdf#page=12) |
| iosxe-sdwan-cdp-global | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-E006FAC8-417E-4C3F-B732-4D47B0447750__GUID-2AC4FCC6-9952-4639-84BD-995BBAFE96BF) |
| iosxe-sdwan-cdp-port | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-A5074801-1A56-4413-B084-531DA070DBF7__GUID-E011F830-408E-4F98-B7FA-9408C38164C1) |
| iosxe-sdwan-netconf-method-list | netconf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html#ariaid-title15) |
| iosxe-sdwan-peer-group-limit | templates | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-F61DDD66-91DE-4EA1-82A7-6C1F9DC86596__GUID-17C66C4E-F09E-4309-916A-CFD590D5477B) |
| iosxe-sdwan-remote-access-vt | remote-access | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/remote-access/remote-access-configuration-guide/configure-remote-access.html) |
| iosxe-sdwan-remote-access-profile-reference | remote-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/remote-access/remote-access-configuration-guide/configure-remote-access.html) |
| iosxe-sdwan-sip-target | voice-and-sip | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-voice-commands.html#ariaid-title29) |
| iosxe-sdwan-sip-codec-list | voice-and-sip | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-voice-commands.html#voice-class-codec--dial-peer-voice__GUID-AAFC79B2-8D65-4D2C-BC6E-1307CD1635FE) |
| iosxe-sdwan-smart-license-offline-transport | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-smart-licensing.pdf#page=2) |
| iosxe-sdwan-controller-omp-send-path-limit | omp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/OMP-routing-protocol-ref/omp-paths.html) |
| iosxe-sdwan-eigrp-service-interface | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-eigrp-commands.html) |
| iosxe-sdwan-eigrp-service-split-horizon | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-eigrp-commands.html) |
| iosxe-sdwan-eigrp-service-static | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-eigrp-commands.html) |
| iosxe-sdwan-eigrp-service-qualified-unicast | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-eigrp-commands.html) |
| iosxe-sdwan-eigrp-service-omp-unicast | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-eigrp-commands.html) |
| iosxe-sdwan-eigrp-service-dual-stack-tables | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=99) |
| iosxe-sdwan-bgp-limit-vrf-warning | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=72) |
| iosxe-sdwan-bgp-limit-global-af-restart | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-bgp-limit-vrf-ipv6-restart | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-F61DDD66-91DE-4EA1-82A7-6C1F9DC86596) |
| iosxe-sdwan-bgp-service-vpn-limit-and-omp | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-bgp-ipv6-service-vpn-limit | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-bgp-default-ipv4-af-limit-community | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-peer-group-limit-af | templates | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-F61DDD66-91DE-4EA1-82A7-6C1F9DC86596__GUID-17C66C4E-F09E-4309-916A-CFD590D5477B) |
| iosxe-sdwan-local-view-privilege | local-users-and-rbac | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) |
| iosxe-sdwan-bgp-med-comparison-pair | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-bgp-missing-med-worst | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-bgp-relax-and-tie-break | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) |
| iosxe-sdwan-relay6-server-vpn-1 | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/network/network-configuration-guide.pdf#page=98) |
| iosxe-sdwan-relay6-server-vpn-100 | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/network/network-configuration-guide.pdf#page=98) |
| iosxe-sdwan-lisp-omp-advertise-ipv4 | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-lisp-omp-advertise-ipv6 | lisp-and-fabric-access | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-omp-advertise-eigrp-ipv4 | omp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-omp-advertise-eigrp-ipv6 | omp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-omp-advertise-isis-ipv4 | omp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-omp-advertise-isis-ipv6 | omp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-omp-advertise-ospf-external-ipv4 | omp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) |
| iosxe-sdwan-ethernet-wan-cedge-transport | ethernet-wan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html) |
| iosxe-sdwan-telemetry-saas-visibility | telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/cloudonramp/ios-xe-17/cloud-onramp-book-xe/cor-saas.html) |
| iosxe-sdwan-telemetry-cxp-visibility | telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) |
| iosxe-sdwan-service-vpn-dhcp-24 | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/security/security-configuration-guide/cisco-catalyst-sd-wan-dhcp-high-availability.html) |
| iosxe-sdwan-standalone-service-vpn-25 | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/security/security-configuration-guide/cisco-catalyst-sd-wan-dhcp-high-availability.html) |
| iosxe-sdwan-dhcp-service-vpn-option | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-transport-nms | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/snmp/snmp-book/m-snmp.html) |
| iosxe-sdwan-transport-explicit-denials | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/system-interface/ios-xe-17/systems-interfaces-book-xe-sdwan/m-configuring-interfaces.pdf#page=21) |
| iosxe-sdwan-transport-routing-services | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.pdf#page=3) |
| iosxe-sdwan-transport-netconf | sdwan-transport | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/system-interface/ios-xe-17/systems-interfaces-book-xe-sdwan/m-configuring-interfaces.pdf#page=28) |
| iosxe-sdwan-ospf-range-advertise | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html) |
| iosxe-sdwan-ospf-range-suppress | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html) |
| iosxe-sdwan-ospf-range-cost | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html) |
| iosxe-sdwan-urpf-cli-addon-defect-reproducer | reverse-path-validation | Inspect only | [Source](https://www.findbugzero.com/operational-defect-database/vendors/cisco/defects/CSCwj48608) |
| iosxe-sdwan-ikev2-ipsec-nonsecret | ipsec-and-ike | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html) |
| iosxe-sdwan-nat64-service-pool | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html) |
| iosxe-sdwan-nat66-prefix-vrf | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-NAT-commands.html) |
| iosxe-sdwan-msdp-interworking-service-vrf | msdp-and-anycast-rp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/multicast-source-discovery-protocol-ref/configure-msdp-to-interconnect-cisco-sd-wan-and-non-sd-wan-using-a-cli-template.html) |
| iosxe-sdwan-vrf-multicast-replicator | vpn-multicast | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/multicast-overlay/configure-multicast-overlay-routing.html) |
| iosxe-sdwan-csc-mpls-forwarding | mpls-forwarding | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/csc.html) |
| iosxe-sdwan-l3vpn-vrf-route-targets | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-vrf-commands.html) |
| iosxe-sdwan-l3vpn-vrf-multiple-import-targets | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-vrf-commands.html) |
| iosxe-sdwan-l3vpn-vrf-export-only-target | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-vrf-commands.html) |
| iosxe-sdwan-nat64-pool10-service-vrf | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html) |
| iosxe-sdwan-nat66-equal-prefixes-vrf34 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-NAT-commands.html) |
| iosxe-sdwan-nat66-route-vrf34 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-NAT-commands.html) |
| iosxe-sdwan-nat64-named-pool-acl | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html) |
| iosxe-sdwan-capture-filter-v4-source-host | packet-capture | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book.pdf#page=186) |
| iosxe-sdwan-capture-filter-v6-host-bidirectional | packet-capture | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book.pdf#page=187) |
| iosxe-sdwan-capture-filter-v6-ingress | packet-capture | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book.pdf#page=187) |
| iosxe-sdwan-evc-two-names | named-ethernet-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cfm-commands.html) |
| iosxe-sdwan-qos-wred-default | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.pdf#page=13) |
| iosxe-sdwan-qos-wred-class-default | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.pdf#page=13) |
| iosxe-sdwan-qos-wred-precedence | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.pdf#page=13) |
| iosxe-sdwan-lan-ipv6-unicast-routing | lan-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html) |
| iosxe-sdwan-lan-dns-server | lan-dns | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-dns-server-disable | lan-dns | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-dns-proxy | lan-dns | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-dns-proxy-disable | lan-dns | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-pim-rp-candidate | lan-pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-pim-rp-candidate-7 | lan-pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-pim-rp-candidate-8 | lan-pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-pim-rp-candidate-9 | lan-pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-pim-rp-candidate-10 | lan-pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-pim-rp-candidate-11 | lan-pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-pim-rp-candidate-12 | lan-pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-pim-rp-candidate-13 | lan-pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-nd-prefix | lan-ipv6-nd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-nd-prefix-suppress | lan-ipv6-nd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-nd-flags | lan-ipv6-nd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-nd-prefix-and-flags | lan-ipv6-nd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-lan-bfd-state-syslog | bfd-alarms | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bfd-commands.html) |
| iosxe-sdwan-ospfv3-ipv6-interface-timers | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=92) |
| iosxe-sdwan-ospfv3-ipv6-broadcast-priority | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=92) |
| iosxe-sdwan-ospfv3-ipv6-retransmit | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=92) |
| iosxe-sdwan-qualified-tacacs-server-private | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) |
| iosxe-sdwan-tacacs-inline-endpoint | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) |
| iosxe-sdwan-tacacs-private-group-order | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) |
| iosxe-sdwan-tacacs-private-scope | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) |
| iosxe-sdwan-tacacs-submode | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) |
| iosxe-sdwan-ip-hash-src-ip-only | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-ip-hash-src-dst-ip | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-ipv6-hash-ip-and-ports | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-ipv6-hash-src-ip-only | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-ipv6-hash-src-dst-ip | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-transport-hash-ipv4 | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-transport-hash-ipv6 | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-transport-hash-dual | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) |
| iosxe-sdwan-nat64-vpn-4 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html) |
| iosxe-sdwan-nat64-vpn-55 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html) |
| iosxe-sdwan-nat64-vpn-77 | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html) |
| iosxe-sdwan-zbf-zone-vpn-association | firewall | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-zone-based-firewall-commands.html) |
| iosxe-sdwan-low-watermark-0 | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) |
| iosxe-sdwan-low-watermark-70694 | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) |
| iosxe-sdwan-low-watermark-4294967295 | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) |
| iosxe-sdwan-lan-ipv6-unicast-routing-disable | lan-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html) |
| iosxe-sdwan-ethernet-icmp-redirect-off | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |
| iosxe-sdwan-ethernet-icmp-redirect-on | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) |

## nxos

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| nxos-vlan-svi | switching-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-access-port | switching-access-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_2_interfaces_9x.html) |
| nxos-trunk-port | switching-trunk-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_2_interfaces_9x.html) |
| nxos-lacp-port-channel | switching-etherchannel | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x.html) |
| nxos-vpc-domain | switching-vpc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x.html) |
| nxos-bgp-feature | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-ospf-feature | routing-ospf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-vlan-acl | security-acl | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ip-acls.html) |
| nxos-macsec-enable | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-macsec-interface | security-macsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-dhcp-snooping | security-dhcp-snooping | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-dhcp-relay | services-dhcp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-dot1x-authenticator | security-dot1x | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-8021x.html) |
| nxos-dot1x-host-mode | security-dot1x | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-8021x.html) |
| nxos-snmp-community | services-snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-simple_network_management_protocol.html) |
| nxos-snmpv3-user | services-snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-simple_network_management_protocol.html) |
| nxos-ntp-server | services-time | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-ntp-10x.html) |
| nxos-syslog-server | services-logging | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x.html) |
| nxos-telemetry-destination | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html) |
| nxos-telemetry-sensor | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html) |
| nxos-telemetry-subscription | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html) |
| nxos-macsec-policy-should-secure | security-macsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-macsec-policy-must-secure | security-macsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-macsec-port-channel-member | security-macsec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-macsec-keychain-rotation | security-macsec | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) |
| nxos-vlan-trunk-allowed | switching-trunk-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x.html) |
| nxos-routed-port | switching-routed-port | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-vlan-interface-feature | switching-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-vrf-definition | routing-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_layer_3_virtualization.html) |
| nxos-bgp-vrf-neighbor | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-v4-exact-order | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide.pdf#page=566) |
| nxos-v4-ge-le-range | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide.pdf#page=566) |
| nxos-v4-host-route | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide.pdf#page=566) |
| nxos-v6-length-range | prefix-list | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide.pdf#page=566) |
| nxos-v4-local-preference | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_route_policy_manager.html) |
| nxos-v6-add-community | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_route_policy_manager.html) |
| nxos-explicit-deny-sequence | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_route_policy_manager.html) |
| nxos-continue-clause | route-map | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_route_policy_manager.html) |
| nxos-acl-source-only-filter | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) |
| nxos-acl-wildcard-source | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) |
| nxos-acl-tcp-https | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) |
| nxos-acl-udp-range | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) |
| nxos-acl-icmp-subnet | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) |
| nxos-acl-ipv6-tcp-service | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) |
| nxos-acl-ipv6-prefix-deny | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) |
| nxos-system-domain-resolver | domain-and-resolver | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_dns.html) |
| nxos-system-banner | banners | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/fundamentals/cisco-nexus-9000-series-nx-os-fundamentals-configuration-guide-release-105x/m-basic-device-management.html) |
| nxos-system-clock-ntp | clock | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/105x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-105x/m-configuring-ntp-10x.html) |
| nxos-system-snmp-metadata | snmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/105x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-105x/m-configuring-snmp-10x.html) |
| nxos-system-lldp | lldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/105x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-105x/m-configuring-lldp-10x.html) |
| nxos-system-syslog | syslog | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/105x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-105x/m-configuring-system-message-logging-10x.html) |
| nxos-hsrp-v2-svi-priority | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_hsrp.html) |
| nxos-hsrp-v2-ipv6-linklocal | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_hsrp.html) |
| nxos-hsrp-uplink-track | fhrp-hsrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_hsrp.html) |
| nxos-vrrpv3-ipv4-delay | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_vrrp.html) |
| nxos-vrrpv3-tracked-uplink | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_vrrp.html) |
| nxos-vrrpv3-ipv6-virtual-gateway | fhrp-vrrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_vrrp.html) |
| nxos-bgp-instance-as | instance-and-as | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bgp-template | templates | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bgp-address-family | address-families | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bgp-session-protection | session-protection | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bgp-timers-restart | timers-and-restart | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bgp-policy-attachment | policy-attachment | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bgp-prefix-limits | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bgp-origination | origination | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bgp-path-selection | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bgp-route-reflection | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-igmp-vlan | igmp-and-mld | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/multicast-ctwg/cisco-n9000-series-nx-os-multicast-routing-configuration-guide-release-10-7-x/g_configuring-igmp-snooping.html) |
| nxos-igmp-snooping-vlan | snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/multicast-ctwg/cisco-n9000-series-nx-os-multicast-routing-configuration-guide-release-10-7-x/g_configuring-igmp-snooping.html) |
| nxos-pim-sparse-rp | pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/multicast-ctwg/cisco-n9000-series-nx-os-multicast-routing-configuration-guide-release-10-7-x/g_configuring-pim-and-pim6.html) |
| nxos-msdp-peer | msdp-and-anycast-rp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/multicast-ctwg/cisco-n9000-series-nx-os-multicast-routing-configuration-guide-release-10-7-x/g_configuring-msdp.html) |
| nxos-mvpn-enable | vpn-multicast | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-105x/m-configuring-mvpns.pdf#page=7) |
| nxos-mpls-forwarding | mpls-forwarding | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/static-mpls-configuration-and-limitations/static-mpls-configurations.html) |
| nxos-ldp-router-id | ldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/mvpn-configuration-and-operation/mvpn-configurations.html) |
| nxos-l3vpn-vrf | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/mpls-layer-3-vpn-configuration-and-operation/prerequisites-for-mpls-layer-3-vpns.html) |
| nxos-sr-mpls-feature | sr-mpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/layer-3-evpn-and-vpn-interworking/configure-the-features-to-enable-layer-3-evpn-and-layer-3-vpn.html) |
| nxos-vxlan-nve | vxlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_vxlan_93x.html) |
| nxos-evpn-bgp-af | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_vxlan_93x.html) |
| nxos-evpn-esi-multihoming | evpn-multihoming | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_vpc_multihoming.html) |
| nxos-evpn-multisite-bgw | dc-interconnect | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_multisite_93x.html) |
| nxos-netconf-agent | netconf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/m-netconf-agent.pdf) |
| nxos-restconf-agent | restconf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-2.html) |
| nxos-gnmi-openconfig | gnmi-and-openconfig | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/m-gnmi.html) |
| nxos-nxapi-https | vendor-apis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/m-nx-api-rest.html) |
| nxos-telemetry-subscription-alternate | telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/m-gnmi.html) |
| nxos-ipv4-standard-acl | standard-ipv4-acls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ip-acls.html) |
| nxos-mac-acl | mac-acls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-mac-acls.html) |
| nxos-copp-class | control-plane-policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-copp.html) |
| nxos-dhcp-snooping-alternate | dhcp-snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-dai-ipsg | arp-inspection-and-ip-source-guard | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dai.html) |
| nxos-ra-guard | ipv6-first-hop-security | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ipv6-first-hop-security.html) |
| nxos-pacl-bind | acl-bindings | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ip-acls.html) |
| nxos-port-security | port-security | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-port-security.html) |
| nxos-qos-classification | classification | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-marking/marking-configurations.html) |
| nxos-qos-marking | marking-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-marking/marking-configurations.html) |
| nxos-qos-policing | policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-policing/policing-configurations.html) |
| nxos-qos-shaping-scheduling | shaping-and-scheduling | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/configuration-examples-for-queuing-and-scheduling.html) |
| nxos-qos-lossless | lossless-ethernet | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-network-qos/network-qos-policy-configurations.html) |
| nxos-qos-wred | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/congestion-avoidance-configurations.html) |
| nxos-management-mgmt0-vrf | management-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-103x/m-configuring-segment-routing.pdf#page=13) |
| nxos-console-line-timeout | console-and-vty | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/fundamentals/cisco-nexus-9000-nx-os-fundamentals-configuration-guide-102x/m-configuring-terninal-settings.html) |
| nxos-rbac-bgp-reader | local-users-and-rbac | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-92x/b-cisco-nexus-9000-nx-os-security-configuration-guide-92x_chapter_01000.html) |
| nxos-aaa-login-local-fallback | aaa-method-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-aaa.html) |
| nxos-radius-server-address | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-radius.html) |
| nxos-tacacs-group-aaa | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m-configuring-tacacs.html) |
| nxos-ssh-source-management | ssh | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ssh-and-telnet.html) |
| nxos-scp-server-state | file-services | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ssh-and-telnet.html) |
| nxos-eem-safe-notify | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-eem.html) |
| nxos-netflow-v9-exporter | netflow-and-ipfix | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-netflow-104x.html) |
| nxos-netflow-ipv4-record | netflow-and-ipfix | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-netflow-104x.html) |
| nxos-sflow-collector-interface | sflow | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-sflow-10x.html) |
| nxos-span-local-rx | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-switched-port-analyzer.html) |
| nxos-erspan-source-session | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-erspan-10x.html) |
| nxos-sla-icmp-echo | active-probes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/ip-sla/cisco-nexus-9000-series-nx-os-ip-slas-configuration-guide/m-configuring-icmp-echo-operations.html) |
| nxos-sla-dns-operation | active-probes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/IP-SLAs/b-nexus-9000-series-nx-os-ip-slas-configuration-guide-102x/m-configuring-dns-operations.html) |
| nxos-udld-aggressive-interface | link-detection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_basic_interface_parameters_93x.html) |
| nxos-qinq-dot1q-tunnel | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_q-in-q_vlan_tunnels_9x.html) |
| nxos-vtp-transparent-domain | vtp-and-dtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-vtp.html) |
| nxos-pvlan-isolated-and-promiscuous | private-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-private-vlans.html) |
| nxos-static-mac-entry | bridging-and-fdb | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-layer-2-switching.html) |
| nxos-storm-control-broadcast | storm-control | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_q-in-q_vlan_tunnels_9x.html) |
| nxos-global-ipv4-routing | static-routes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_static_routing.html) |
| nxos-global-ipv6-routing | ipv6-addressing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-dhcpv6-relay-global | dhcpv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-nat-static-inside-outside | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_static_and_dynamic_nat_translation_9x.html) |
| nxos-nat-dynamic-pool | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_static_and_dynamic_nat_translation_9x.html) |
| nxos-pbr-ipv4-next-hop | policy-based-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_policy-based_routing_101x.html) |
| nxos-pbr-ipv6-next-hop | policy-based-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_policy-based_routing_101x.html) |
| nxos-ecmp-bgp-maxpaths | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bfd-interface-profile | bfd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_bidirectional_forwarding_detection_93x.html) |
| nxos-rip-ipv4-process | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) |
| nxos-rip-redistribution-filter | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) |
| nxos-eigrp-process-id | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-eigrp-93x.html) |
| nxos-eigrp-interface-enable | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-eigrp-93x.html) |
| nxos-ospfv3-ipv6-interface | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ospfv3-93x.html) |
| nxos-ospfv3-stub-area | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ospfv3-93x.html) |
| nxos-ospfv2-interface-timers | ospf-convergence | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-ospfv2-area-filter-list | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-isis-level-instance | is-is | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) |
| nxos-isis-interface-attach | is-is | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) |
| nxos-isis-ecmp-path-limit | ecmp-and-hashing | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) |
| nxos-ospf-redistribute-static | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-rip-passive-interface | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) |
| nxos-eigrp-passive-interface | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-eigrp-93x.html) |
| nxos-bfd-short-interface | bfd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-105x.pdf#page=181) |
| nxos-ipv6-dhcp-relay-source | dhcpv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-dns-name-server-management-vrf | domain-and-resolver | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_layer_3_virtualization.html) |
| nxos-syslog-server-management-vrf | syslog | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/troubleshooting/cisco-n9000-series-nx-os-troubleshooting-guide-release-10-7-x/troubleshooting-fundamentals-and-methodology/symptoms.html) |
| nxos-ip-route-management-vrf | management-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-103x/m-configuring-segment-routing.pdf#page=13) |
| nxos-nat-static-map | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_static_and_dynamic_nat_translation_9x.html) |
| nxos-ospf-maximum-paths | ecmp-and-hashing | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-ip-verify-rpf | reverse-path-validation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-unicast-rpf.html) |
| nxos-ospfv3-router-area-range | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ospfv3-93x.html) |
| nxos-isis-overload-bit | is-is | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_the_underlay.html) |
| nxos-span-vlan-source | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-switched-port-analyzer.html) |
| nxos-route-map-redistribute-eigrp | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-eigrp-93x.html) |
| nxos-rip-maximum-paths | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) |
| nxos-eigrp-maximum-paths | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-eigrp-93x.html) |
| nxos-ospfv3-interface-cost | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ospfv3-93x.html) |
| nxos-isis-interface-metric | is-is | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) |
| nxos-netflow-monitor-attach | netflow-and-ipfix | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x/m-configuring-netflow-104x.html) |
| nxos-ospfv2-passive-default | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-ipv4-rip-redistribute-connected | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) |
| nxos-sla-icmp-schedule | active-probes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/ip-sla/cisco-nexus-9000-series-nx-os-ip-slas-configuration-guide.pdf#page=56) |
| nxos-ipv4-static-blackhole | static-routes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_static_routing.html) |
| nxos-ipv6-static-route | static-routes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_static_routing.html) |
| nxos-ospfv3-redistribute-static | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ospfv3-93x.html) |
| nxos-qinq-vlan-mapping | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_q-in-q_vlan_tunnels_9x.html) |
| nxos-cdp-suppression | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/configuration/system-management/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-103x/m-configuring-cdp.html) |
| nxos-cdp-v1-edge | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/configuration/system-management/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-103x/m-configuring-cdp.html) |
| nxos-cdp-v2-edge | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/configuration/system-management/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-103x/m-configuring-cdp.html) |
| nxos-loopback-host-route | loopback | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-105x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-rapid-pvst-priority | stp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-105x.pdf#page=140) |
| nxos-mst-mode | stp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-105x/m-configuring-mst.html) |
| nxos-bgp-community-explicit | community-sets | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-advanced-bgp-102x.html) |
| nxos-bgp-community-block | community-sets | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m_configuring_route_policy_manager.html) |
| nxos-bgp-as-path-anchored | as-path-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m_configuring_route_policy_manager.html) |
| nxos-bgp-as-path-ordered | as-path-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m_configuring_route_policy_manager.html) |
| nxos-nd-advertisement-window | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/7-x/command_references/configuration_commands/b_Using_N9K_Config_Commands/b_N9K_Bookmap_chapter_010101.html) |
| nxos-nd-default-withdrawal | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/7-x/command_references/configuration_commands/b_Using_N9K_Config_Commands/b_N9K_Bookmap_chapter_010101.html) |
| nxos-nd-dhcp-flags | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/7-x/command_references/configuration_commands/b_Using_N9K_Config_Commands/b_N9K_Bookmap_chapter_010101.html) |
| nxos-nd-reachability-and-retries | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/7-x/command_references/configuration_commands/b_Using_N9K_Config_Commands/b_N9K_Bookmap_chapter_010101.html) |
| nxos-tls-nxapi-sudi-policy | tls-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-106x/m-nx-api-cli.html) |
| nxos-boot-secondary-supervisor-variable | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/high-availability/cisco-nexus-9000-series-nx-os-high-availability-and-redundancy-guide-106x/m-system-level-ha.html) |
| nxos-checkpoint-create | configuration-transactions | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x/m-configuring-rollback-10x.html) |
| nxos-rmon-interface-counter-alarm | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x.pdf#page=326) |
| nxos-glbp-ipv4-gateway | fhrp-glbp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/unicast/config/cisco_nexus7000_unicast_routing_config_guide_8x/configuring_glbp.html) |
| nxos-evpn-anycast-gateway | anycast-gateway | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-106x/m_configuring_vxlan_bgp_evpn.html) |
| nxos-rpki-inbound-invalid-policy | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-bmp-peer-monitoring | bgp-monitoring | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-advanced-bgp-102x.html) |
| nxos-bgp-link-state-peer-af | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/segment-routing-with-bgp-egress-peer-engineering/configure-the-bgp-link-state-address-family.html) |
| nxos-gre-tunnel-interface | gre-and-ip-tunnels | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/interfaces/configuration/guide/b-Cisco-Nexus-7000-Series-NX-OS-Interfaces-Configuration-Guide-Book/configuring-ip-unnels.html) |
| nxos-otv-basic-overlay | otv | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/OTV/config_guide/b_Cisco_Nexus_7000_Series_NX-OS_OTV_Configuration_Guide-RI/basic-otv.html) |
| nxos-l2vpn-vpws-access-circuit | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/command/reference/mpls_cr/mpls_cmds_m.html) |
| nxos-ipv4-tcp-path-mtu-discovery | icmp-and-path-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ipv4-93x.html) |
| nxos-srv6-locator | srv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/srv6/cisco-nexus-9000-series-nx-os-srv6-configuration-guide-106x.pdf) |
| nxos-ospfv3-ipsec-keychain-reference | ipsec-and-ike | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x.pdf#page=3734) |
| nxos-bmp-server-timers | bgp-monitoring | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-advanced-bgp-102x.html) |
| nxos-glbp-weighted | fhrp-glbp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/unicast/config/cisco_nexus7000_unicast_routing_config_guide_8x/configuring_glbp.html) |
| nxos-glbp-host-dependent | fhrp-glbp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/unicast/config/cisco_nexus7000_unicast_routing_config_guide_8x/configuring_glbp.html) |
| nxos-glbp-round-robin | fhrp-glbp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/unicast/config/cisco_nexus7000_unicast_routing_config_guide_8x/configuring_glbp.html) |
| nxos-smart-license-offline-transport | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/licensing/guide/cisco-nexus-nx-os-smart-licensing-using-policy-user-guide/m-configuring-slp.html) |
| nxos-app-hosting-declaration | application-hosting | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/m-application-hosting.html) |
| nxos-eigrp-ipv6-link | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-eigrp-93x.html) |
| nxos-poap-perpetual | zero-touch-provisioning | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/fundamentals/cisco-nexus-9000-series-nx-os-fundamentals-configuration-guide-release-105x/m-using-poap.html) |
| nxos-dhcp-local-guest-relay | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m-configuring-dhcp.html) |
| nxos-srte-dynamic-pcep | sr-policy-and-pcep | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/label-switching/b-cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-93x.pdf#page=137) |
| nxos-bgp-limit-ipv4-warning-only | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/Unicast-routing/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-102x/m-n9k-configuring-advanced-bgp-102x.html) |
| nxos-bgp-limit-ipv6-restart | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/Unicast-routing/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-102x/m-n9k-configuring-advanced-bgp-102x.html) |
| nxos-bgp-rr-ipv4-client | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/Unicast-routing/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-102x/m-n9k-configuring-advanced-bgp-102x.html) |
| nxos-bgp-graceful-restart-issu | failure-and-upgrade-behavior | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m-n9k-configuring-advanced-bgp-102x.pdf#page=95) |
| nxos-capture-cpu-physical-rx | packet-capture | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x.pdf#page=418) |
| nxos-capture-cpu-filtered-rx | packet-capture | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x.pdf#page=418) |
| nxos-rbac-feature-group-order | local-users-and-rbac | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-92x/b-cisco-nexus-9000-nx-os-security-configuration-guide-92x_chapter_01000.html) |
| nxos-dhcp-local-vrf | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-dhcp-shared-local-vrf | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-dhcp-same-local-vrf | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-bgp-ibgp-and-ebgp-max | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-l2-vlan-scope | dhcp-snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-l2-guard-client | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ipsg.html) |
| nxos-l2-dai-boundary | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dai.html) |
| nxos-relay6-vrf | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-relay6-egress | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-static-fdb-access | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-layer-2-switching.html) |
| nxos-static-fdb-trunk | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-layer-2-switching.html) |
| nxos-static-fdb-aggregate | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-layer-2-switching.html) |
| nxos-ripng-interface-multipath | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-configuring-ripng.html) |
| nxos-wan-routed-physical-31 | ethernet-wan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-104x/m_configuring_layer_3_interfaces_9x.pdf) |
| nxos-wan-dot1q-subinterface-31 | ethernet-wan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-104x/m_configuring_layer_3_interfaces_9x.pdf) |
| nxos-dot1x-feature-multi-auth | security-dot1x | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-8021x.html) |
| nxos-vpn-targets-ipv4-symmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-106x.pdf#page=336) |
| nxos-vpn-targets-ipv4-asymmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-106x.pdf#page=336) |
| nxos-vpn-targets-ipv4-receive | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-106x.pdf#page=336) |
| nxos-vpn-targets-ipv6-symmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-106x.pdf#page=336) |
| nxos-vpn-targets-ipv6-asymmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-106x.pdf#page=336) |
| nxos-vpn-targets-ipv6-receive | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-106x.pdf#page=336) |
| nxos-evpn-rr-ibgp | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-106x/m_configuring_vxlan_bgp_evpn.html) |
| nxos-evpn-anycast-gateway-feature-complete | anycast-gateway | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-105x/m_configuring_vxlan_bgp_evpn.html) |
| nxos-evpn-esi-port-channel-11 | evpn-multihoming | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-106x/configuring-esi-tx.html) |
| nxos-rpki-local-cache-intervals | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-rpki-ipv6-default-port | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| nxos-partner-ospf-static | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-partner-ospf-connected | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-tls12-and-tls13-without-sudi | tls-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-106x/m-n9k-nx-api-cli-101x.pdf#page=11) |
| nxos-span-multiple-sources-shut | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-switched-port-analyzer.html) |
| nxos-telemetry-dme-51 | telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html) |
| nxos-telemetry-dme-52 | telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html) |
| nxos-ospf-area-filter-both | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| nxos-restconf-explicit-https | restconf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-2.html) |
| nxos-dhcp-snooping-trusted-trunk | security-dhcp-snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |
| nxos-dai-ipsg-access | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dai.html) |
| nxos-qinq-tunnel-range | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_q-in-q_vlan_tunnels_9x.html) |
| nxos-qinq-selective-trunk | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_q-in-q_vlan_tunnels_9x.html) |
| nxos-n7k-vpws-tagged-ac-named-pseudowire | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_atom.html) |
| nxos-n7k-vpws-port-inline-pseudowire | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_evc.html) |
| nxos-n7k-vpws-tagged-vlan-internetworking | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_atom.html) |
| nxos-n7k-vpws-shared-parent-two-circuits | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_atom.html) |
| nxos-n7k-vpls-vfi-vlan-two-core-peers | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_vpls.html) |
| nxos-n7k-vpls-vlan-named-pseudowires | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_vpls.html) |
| nxos-n7k-vpls-vfi-bridge-domain-efps | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_vpls.html) |
| nxos-n7k-vpls-efp-shared-port-two-domains | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_vpls.html) |
| nxos-srgb | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/segment-routing-configuration/segment-routing-configurations.html) |
| nxos-srgb-alt | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/segment-routing-configuration/segment-routing-configurations.html) |
| nxos-srv6-locator-a | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/srv6/cisco-nexus-9000-series-nx-os-srv6-configuration-guide-105x.pdf) |
| nxos-srv6-locator-b | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/srv6/cisco-nexus-9000-series-nx-os-srv6-configuration-guide-105x.pdf) |
| nxos-srte-pcc | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) |
| nxos-srte-pce-primary | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) |
| nxos-srte-pce-backup | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) |
| nxos-srte-policy-one | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) |
| nxos-srte-policy-two | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) |
| nxos-srte-policy-three | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) |
| nxos-srte-pce-policy | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) |
| nxos-srgb-srte-policy | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) |
| nxos-srte-pcep-ondemand | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) |
| nxos-bgp-link-state-peer | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/segment-routing-with-bgp-egress-peer-engineering/configure-the-bgp-link-state-address-family.html) |
| nxos-queue-wred-256 | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/congestion-avoidance-configurations.html) |
| nxos-queue-wred-512 | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/congestion-avoidance-configurations.html) |
| nxos-queue-wred-64 | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/congestion-avoidance-configurations.html) |
| nxos-queue-wred-768 | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/congestion-avoidance-configurations.html) |
| nxos-queue-wred-1024 | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/congestion-avoidance-configurations.html) |
| nxos-queue-wred-pair | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/congestion-avoidance-configurations.html) |
| nxos-vtp-version-one | switching-vtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-vtp.html) |
| nxos-vtp-version-two | switching-vtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-vtp.html) |
| nxos-vtp-named-version-two | switching-vtp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-vtp.html) |
| nxos-mst-region-map | switching-mstp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-106x/m-configuring-mst.pdf) |
| nxos-mst-region-second-map | switching-mstp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-106x/m-configuring-mst.pdf) |
| nxos-mst-instance-priority | switching-mstp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-106x/m-configuring-mst.pdf) |
| nxos-fixed-access | access-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-106x/m_configuring_layer_2_interfaces_9x.html) |
| nxos-fixed-trunk | trunk-vlans | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-106x/m_configuring_layer_2_interfaces_9x.html) |
| nxos-isis-ipv4-interface | routing-isis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) |
| nxos-isis-ipv6-family | routing-isis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) |
| nxos-isis-dual-stack-overload | routing-isis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) |
| nxos-ospfv3-broadcast-baseline | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m-n9k-configuring-ospfv3-93x.html) |
| nxos-ospfv3-point-to-point-fast-timers | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_o_cmds.html) |
| nxos-ospfv3-point-to-point-command-reference-form | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_o_cmds.html) |
| nxos-ospfv3-broadcast-priority | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m-n9k-configuring-ospfv3-93x.html) |
| nxos-ospfv3-point-to-point-boundary-values | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_o_cmds.html) |
| nxos-eem-notice-routed-port | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-eem.html) |
| nxos-eem-notice-high-watermark | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-eem.html) |
| nxos-eem-notice-process-change | event-automation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-eem.html) |
| nxos-ssh-client-mgmt-vrf | ssh | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_i_cmds.html) |
| nxos-ssh-client-loopback-vrf | ssh | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_i_cmds.html) |
| nxos-ssh-client-routed | ssh | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_i_cmds.html) |
| nxos-rip-v4-prefix-pair | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html) |
| nxos-rip-v6-prefix-pair | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html) |
| nxos-rip-v4-map-pair | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html) |
| nxos-rip-v6-map-pair | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html) |
| nxos-rip-dual-stack-filter-kinds | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html) |
| nxos-rip-dual-stack-map-import | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html) |
| nxos-tacacs-feature-hosts | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m-configuring-tacacs.html) |
| nxos-tacacs-group-order-vrf | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m-configuring-tacacs.html) |
| nxos-tacacs-per-server-controls | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m-configuring-tacacs.html) |
| nxos-tacacs-v6-endpoint | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m-configuring-tacacs.html) |
| nxos-rip-ethernet-extranet-left | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) |
| nxos-rip-ethernet-extranet-right | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) |
| nxos-boot-variable-supervisor-one | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_b_cmds.html) |
| nxos-boot-unqualified | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_b_cmds.html) |
| nxos-boot-both-sups | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_b_cmds.html) |
| nxos-boot-individual-sups | boot-and-upgrade | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_b_cmds.html) |
| nxos-rmon-local-error-log | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x/m-configuring-rmon-10x.html) |
| nxos-rip-ethernet-extranet-tagged-left | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-rip-ethernet-extranet-tagged-right | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html) |
| nxos-slp-transport-callhome | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/licensing/guide/cisco-nexus-nx-os-smart-licensing-using-policy-user-guide/m-tasks-slp.html) |
| nxos-slp-transport-cslu | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/licensing/guide/cisco-nexus-nx-os-smart-licensing-using-policy-user-guide/m-tasks-slp.html) |
| nxos-slp-transport-smart | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/licensing/guide/cisco-nexus-nx-os-smart-licensing-using-policy-user-guide/m-tasks-slp.html) |
| nxos-ethernet-icmp-redirect-off | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/support/docs/ios-nx-os-software/nx-os-software/213841-understanding-icmp-redirect-messages.html) |
| nxos-ethernet-icmp-unreachable-on | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html) |
| nxos-aging-scope-discard | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/configuration/layer-2-switching/cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-103x/m-configuring-layer-2-switching.html) |

## iosxr

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| iosxr-interface-ipv4 | interfaces | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=90) |
| iosxr-subinterface-dot1q | interfaces-vlan | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=100) |
| iosxr-prefix-set | routing-policy-prefix-set | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-route-policy | routing-policy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-bgp-neighbor-policy | routing-bgp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-bgp-cg-77x-ncs540/bgp-overview.html) |
| iosxr-ospf-area-interface | routing-ospf | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-routing-cg-77x-ncs540/implementing-ospf.html) |
| iosxr-acl-definition | security-acl | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/710x/b-ip-addresses-cg-ncs5500-710x/implementing-access-lists-and-prefix-lists.html) |
| iosxr-bundle-ether | interfaces-bundle | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=90) |
| iosxr-vrf-bgp | routing-vrf | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-bgp-cg-77x-ncs540/bgp-overview.html) |
| iosxr-replace-delimiters | configuration-commit | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-telemetry-destination | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html) |
| iosxr-telemetry-sensor-cpu | flow-telemetry | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html) |
| iosxr-telemetry-subscription | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html) |
| iosxr-telemetry-event-driven | flow-telemetry | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html) |
| iosxr-macsec-policy | security-macsec | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=58) |
| iosxr-macsec-psk-interface | security-macsec | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=58) |
| iosxr-macsec-fallback-chain | security-macsec | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=58) |
| iosxr-ntp-server | services-time | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/sysman/24xx/configuration/guide/b-system-management-cg-ncs5500-24xx/configuring-ntp.html) |
| iosxr-logging-host | services-logging | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/system-monitoring/26xx/configuration/guide/b-system-monitoring-cg-ncs5500-26xx/implementing-system-logging.html) |
| iosxr-snmp-server-community | services-snmp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/sysman/26xx/configuration/guide/b-system-management-cg-ncs5500-26xx/configuring-snmp.html) |
| iosxr-bfd-interface | routing-bfd | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/70x/b-routing-cg-cisco8000-70x.pdf#page=195) |
| iosxr-isis-process | routing-isis | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/710x/configuration/guide/b-routing-cg-ncs5500-710x/implementing-isis.html) |
| iosxr-route-policy-local-pref | routing-policy | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-ipv6-prefix-set | routing-policy-prefix-set | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-bgp-community-policy | routing-policy | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-bgp-cg-77x-ncs540/bgp-overview.html) |
| iosxr-bgp-max-prefix | routing-bgp | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-bgp-cg-77x-ncs540/bgp-overview.html) |
| iosxr-vrf-interface-bind | routing-vrf | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177) |
| iosxr-bundle-member | interfaces-bundle | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=90) |
| iosxr-qos-policy-map | qos-policy | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/qos/710x/configuration/guide/b-qos-cg-ncs5500-710x/config-mod-qos-service-packet-classification.html) |
| iosxr-loopback-interface | interfaces-loopback | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=90) |
| iosxr-v4-exact-set | prefix-set | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/routing/711x/configuration/guide/b-routing-cg-ncs5000-711x.pdf#page=154) |
| iosxr-v4-ge-le-set | prefix-set | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/routing/711x/configuration/guide/b-routing-cg-ncs5000-711x.pdf#page=154) |
| iosxr-v6-exact-set | prefix-set | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/routing/711x/configuration/guide/b-routing-cg-ncs5000-711x.pdf#page=155) |
| iosxr-v6-ge-le-set | prefix-set | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/routing/711x/configuration/guide/b-routing-cg-ncs5000-711x.pdf#page=155) |
| iosxr-v4-destination-local-preference | routing-policy-language | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/routing/711x/configuration/guide/b-routing-cg-ncs5000-711x.pdf#page=154) |
| iosxr-v6-destination-community | routing-policy-language | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/routing/711x/configuration/guide/b-routing-cg-ncs5000-711x.pdf#page=154) |
| iosxr-unconditional-local-preference | routing-policy-language | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/routing/711x/configuration/guide/b-routing-cg-ncs5000-711x.pdf#page=154) |
| iosxr-destination-set-med-extension | routing-policy-language | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/routing/711x/configuration/guide/b-routing-cg-ncs5000-711x.pdf#page=154) |
| iosxr-acl-standard-source-wildcard | acl-standard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-711x/Implementing-access-lists-and-prefix-lists.html) |
| iosxr-acl-standard-numbered-order | acl-standard | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-711x/Implementing-access-lists-and-prefix-lists.html) |
| iosxr-acl-extended-tcp-port | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-711x/Implementing-access-lists-and-prefix-lists.html) |
| iosxr-acl-extended-udp-range | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-711x/Implementing-access-lists-and-prefix-lists.html) |
| iosxr-acl-extended-icmp-dscp | acl-extended | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-711x/Implementing-access-lists-and-prefix-lists.html) |
| iosxr-acl-ipv6-tcp-service | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-711x/Implementing-access-lists-and-prefix-lists.html) |
| iosxr-acl-ipv6-prefix-deny | acl-ipv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-711x/Implementing-access-lists-and-prefix-lists.html) |
| iosxr-system-domain-resolver | domain-and-resolver | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/ipaddress/711x/b-ip-addresses-cg-711x-ncs560.pdf) |
| iosxr-system-banner | banners | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/command/b-general-administration-command-ios-xr-asr9000/m-terminal-services-commands.html) |
| iosxr-system-clock-ntp | clock | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/system-management/configuration/guide/b-system-management-cg-asr9000-711x/configuring-ntp.html) |
| iosxr-system-ssh-v2 | ssh | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/system-security/configuration/guide/b-system-security-cg-asr9000-711x/implementing-secure-shell.html) |
| iosxr-system-snmp-metadata | snmp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/system-management/711x/b-system-management-cg-711x-ncs560/implementing-snmp.html) |
| iosxr-system-lldp | lldp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-711x/configuring-ethernet-interfaces.html) |
| iosxr-system-syslog | syslog | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/system-security/configuration/guide/b-system-security-cg-asr9000-711x/implementing-secure-logging.html) |
| iosxr-hsrp-v2-track-preempt | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-79x/implementing-hsrp.html) |
| iosxr-hsrp-ipv6-linklocal-global | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-79x/implementing-hsrp.html) |
| iosxr-vrrpv3-ipv4-track | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-79x/implementing-vrrp.html) |
| iosxr-vrrp-ipv6-autoconfig | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-79x/implementing-vrrp.html) |
| iosxr-mpls-ldp-router-id | ldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/25xx/configuration/guide/b-mpls-cg-cisco8000-25xx/implementing-mpls-ldp.html) |
| iosxr-mpls-ldp-link-interface | ldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/25xx/configuration/guide/b-mpls-cg-cisco8000-25xx/implementing-mpls-ldp.html) |
| iosxr-mpls-ldp-targeted-hello-accept | ldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/25xx/configuration/guide/b-mpls-cg-cisco8000-25xx/implementing-mpls-ldp.html) |
| iosxr-mpls-ldp-vrf-router-id | ldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/25xx/configuration/guide/b-mpls-cg-cisco8000-25xx/implementing-mpls-ldp.html) |
| iosxr-mpls-ldp-interface-transport-address | ldp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/25xx/configuration/guide/b-mpls-cg-cisco8000-25xx/implementing-mpls-ldp.html) |
| iosxr-mpls-te-router-id | mpls-forwarding | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/mpls/configuration/guide/b-mpls-cg-asr9000-26xx/implementing-mpls-te.html) |
| iosxr-mpls-te-interface | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/mpls/configuration/guide/b-mpls-cg-asr9000-26xx/implementing-mpls-te.html) |
| iosxr-mpls-rsvp-interface-bandwidth | rsvp-te | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/mpls/configuration/guide/b-mpls-cg-asr9000-26xx/implementing-mpls-te.html) |
| iosxr-mpls-te-numbered-tunnel-dynamic | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/mpls/configuration/guide/b-mpls-cg-asr9000-26xx/implementing-mpls-te.html) |
| iosxr-mpls-te-named-tunnel-explicit | rsvp-te | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/command/reference/b-mpls-cr-8k/b-mpls-te-commands.html) |
| iosxr-mpls-te-link-bandwidth | rsvp-te | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/mpls/configuration/guide/b-mpls-cg-asr9000-26xx/implementing-mpls-te.html) |
| iosxr-l2vpn-pseudowire-xconnect | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/configure-point-to-point-layer-2-services.html) |
| iosxr-l2vpn-xconnect-backup-pseudowire | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/configure-point-to-point-layer-2-services.html) |
| iosxr-l2vpn-bridge-domain-access-vfi | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/implementing-multipoint-layer-2-services.html) |
| iosxr-l2vpn-vfi-split-horizon | vpls | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/split-horizon-groups.html) |
| iosxr-l3vpn-vrf-rd-route-targets | l3vpn | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=28) |
| iosxr-l3vpn-vrf-interface-and-ce-bgp | l3vpn | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/l3vpn-config-cisco8000/mpls-l3vpn-fundamentals-and-core-deployment-w/mpls-layer-3-vpn-services.html) |
| iosxr-l3vpn-vrf-ipv6-route-target | l3vpn | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=28) |
| iosxr-l3vpn-bgp-vpnv4-neighbor-af | l3vpn | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.html) |
| iosxr-sr-mpls-isis-enable | sr-mpls | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-segment-routing-for-is-is-protocol.html) |
| iosxr-sr-mpls-isis-prefix-sid | sr-mpls | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-segment-routing-for-is-is-protocol.html) |
| iosxr-sr-mpls-isis-adjacency-sid | sr-mpls | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-segment-routing-for-is-is-protocol.html) |
| iosxr-sr-policy-explicit-segment-list | sr-policy-and-pcep | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/79x/b-segment-routing-cg-cisco8000-79x.pdf#page=127) |
| iosxr-sr-policy-dynamic-pcep | sr-policy-and-pcep | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/79x/b-segment-routing-cg-cisco8000-79x.pdf#page=127) |
| iosxr-sr-policy-binding-sid | sr-policy-and-pcep | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/79x/b-segment-routing-cg-cisco8000-79x.pdf#page=155) |
| iosxr-sr-mapping-server-prefix-sid | sr-mpls | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/segment-routing/70x/b-segment-routing-cg-70x-ncs540.pdf#page=175) |
| iosxr-srv6-global-locator | srv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/26xx/configuration/guide/b-segment-routing-cg-cisco8000-26xx/configuring-segment-routing-over-ipv6-srv6-full-length-sids.html) |
| iosxr-srv6-isis-locator-advertisement | srv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/26xx/configuration/guide/b-segment-routing-cg-cisco8000-26xx/configuring-segment-routing-over-ipv6-srv6-full-length-sids.html) |
| iosxr-srv6-te-explicit-policy | sr-policy-and-pcep | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/26xx/configuration/guide/b-segment-routing-cg-cisco8000-26xx/configuring-segment-routing-over-ipv6-srv6-full-length-sids.html) |
| iosxr-srv6-l3vpn-vrf-allocation | srv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/26xx/configuration/guide/b-segment-routing-cg-cisco8000-26xx/configuring-segment-routing-over-ipv6-srv6-full-length-sids.html) |
| iosxr-evpn-bridge-domain-evi | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-evi-route-targets | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-bgp-control-plane | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-advertise-mac | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-multihoming-single-active | evpn-multihoming | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-multihoming-bundle-lacp | evpn-multihoming | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-vxlan-vni-bridge-association | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-pim-rp-address-and-interface | pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-pim-rp-bsr-candidate | pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-pim-interface-dr-priority | pim | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-multicast-routing-ssm-range | igmp-and-mld | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-igmp-static-group-membership | igmp-and-mld | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-igmp-group-cap | igmp-and-mld | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-mld-interface-group-cap | igmp-and-mld | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-msdp-peer-default-peer | msdp-and-anycast-rp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-msdp-peer-originator-id | msdp-and-anycast-rp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-vpn-multicast-pim-vrf | vpn-multicast | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-vpn-multicast-mdt-default | vpn-multicast | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-vpn-multicast-mdt-data | vpn-multicast | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html) |
| iosxr-bgp-vpnv6-address-family | address-families | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.html) |
| iosxr-bgp-add-paths-ebgp | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.html) |
| iosxr-bgp-graceful-restart-neighbor | timers-and-restart | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.html) |
| iosxr-bgp-route-reflector-client | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.html) |
| iosxr-qos-egress-shape-policy-map | shaping-and-scheduling | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/qos/25xx/configuration/b-qos-cg-8k-25xx.pdf#page=200) |
| iosxr-netflow-exporter-sampler | netflow-and-ipfix | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/netflow/configuration/guide/b-netflow-cg-asr9k-25xx/configuring-netflow.html) |
| iosxr-bgp-flowspec-af | flowspec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-flowspec/c-bgp-flowspec.html) |
| iosxr-mgmt-vrf-interface | management-vrf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-stack-ipv4-and-ipv6-addressing/how-to-implement-network-stack-ipv4-and-ipv6.html) |
| iosxr-console-vty-aaa-local | console-and-vty | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-terminal-services-commands.html) |
| iosxr-local-user-taskgroup | local-users-and-rbac | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/authentication-authorization-and-accounting-commands.html) |
| iosxr-aaa-method-list-radius-fallback | aaa-method-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/authentication-authorization-and-accounting-commands.html) |
| iosxr-radius-server-group | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/authentication-authorization-and-accounting-commands.html) |
| iosxr-tacacs-server-group | tacacs | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/authentication-authorization-and-accounting-commands.html) |
| iosxr-tls-trustpoint-skeleton | tls-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/secure-shell-and-secure-sockets-layer-commands.html) |
| iosxr-netconf-ssh-agent | netconf | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/75x/b-system-management-cg-8k-75x/implementing_the_network_configuration_protocol.html) |
| iosxr-gnmi-grpc-agent | gnmi-and-openconfig | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/programmability/b-programmability-configuration-guide-cisco8000/m-grpc-fundamentals-and-authentication_2.html) |
| iosxr-sflow-sampler | sflow | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/netflow/configuration-guide/netflow-configuration-ios-xr-8000/sflow-configuration-for-traffic-monitoring-and-analysis/configure-sflow.html) |
| iosxr-erspan-gre-tunnel | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/interfaces/25xx/b-interfaces-hardware-component-cg-25xx-ncs540/config-traffic-mirroring.html) |
| iosxr-ipsla-icmp-operation | active-probes | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/711x/configuration/guide/b-system-monitoring-cg-cisco8k-711x/implementing-ip-service-level-agreements.html) |
| iosxr-ipsla-threshold-reaction | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/711x/configuration/guide/b-system-monitoring-cg-cisco8k-711x/implementing-ip-service-level-agreements.html) |
| iosxr-routed-ethernet-loopback | routed-ethernet | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/configure-integrated-routing-and-bridging-overview/irb-configuration-examples.html) |
| iosxr-qinq-efp-subinterface | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/carrier-ethernet-model.html) |
| iosxr-lacp-bundle-policy | lacp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-25xx/configuring-link-bundling.html) |
| iosxr-access-vlan-bridge-port | access-vlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-24xx/carrier-ethernet-model.html) |
| iosxr-trunk-vlan-bridge-efp | trunk-vlans | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-24xx/carrier-ethernet-model.html) |
| iosxr-bvi-irb-bridge-domain | svi-and-irb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/configure-integrated-routing-and-bridging-overview/irb-configuration-examples.html) |
| iosxr-bridge-domain-mac-learning | bridging-and-fdb | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/layer-2-bridging-services.html) |
| iosxr-stp-bridge-domain-protection | stp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/78x/b-l2vpn-cg-cisco8000-78x/m-multiple-spanning-tree-protocol.html) |
| iosxr-storm-control-broadcast | storm-control | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/traffic-storm-control.html) |
| iosxr-cdp-interface-enable | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/configuration-guide/system-management-configuration-guide-for-cisco-8000-series-routers-cisco-ios-xr-releases/cisco-discovery-protocol/enabling-cdp-sf.html) |
| iosxr-iccp-multichassis-bundle | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) |
| iosxr-dhcp-snooping-bridge-domain | dhcp-snooping | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-dhcp-overview/dhcp-snooping.html) |
| iosxr-ipv6-neighbor-discovery-ra | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-stack-ipv4-and-ipv6-addressing/how-to-implement-network-stack-ipv4-and-ipv6.html) |
| iosxr-dhcpv4-server-profile | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-26xx/implementing-the-dynamic-host-configuration-protocol.html) |
| iosxr-dhcpv4-relay-profile | dhcp-relay | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-dhcp-overview/configure-and-enable-the-dhcp-relay-agent.html) |
| iosxr-dhcpv6-relay-profile | dhcpv6 | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-dhcp-overview/configure-dhcpv6-stateless-relay-agent.html) |
| iosxr-bvi-anycast-gateway-address | anycast-gateway | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/configure-integrated-routing-and-bridging-overview/irb-configuration-examples.html) |
| iosxr-urpf-loose-interface | reverse-path-validation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/m-urpf-commands-8k.html) |
| iosxr-icmp-rate-limit | icmp-and-path-discovery | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.pdf#page=8) |
| iosxr-pbr-interface-route-policy | policy-based-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/policy-based-routing.html) |
| iosxr-ecmp-static-next-hops | ecmp-and-hashing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000.pdf) |
| iosxr-rip-v2-interface | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/implementing-rip/configure-rip.html) |
| iosxr-ospfv3-area-interface | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=193) |
| iosxr-ospf-spf-throttle | ospf-convergence | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=193) |
| iosxr-ospf-fast-reroute-lfa | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ospf-cg/ospf-config-guide-cisco8000/ospf-optimization-scale-and-fast-reroute-w/configuring-ip-fast-reroute-loop-free-alternate.html) |
| iosxr-ospf-redistribute-connected | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/applying-and-managing-routing-policies-wrapper/attaching-a-routing-policy.html) |
| iosxr-community-set-standard | community-sets | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/routing-policy-language-wrapper/routing-policy-language-structure.html) |
| iosxr-as-path-set-private-asn | as-path-lists | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/routing-policy-language-wrapper/routing-policy-language-structure.html) |
| iosxr-bgp-session-group-template | templates | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/cumulative/command/reference/b-bgp-cr-cisco8000/m-bgp-commands-8k.html) |
| iosxr-bgp-rpki-cache | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-session-security-mechanisms/c-bgp-prefix-origin-validation-mechanisms.html) |
| iosxr-bgp-bmp-server | bgp-monitoring | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/cumulative/command/reference/b-bgp-cr-cisco8000/m-bgp-commands-8k.html) |
| iosxr-bgp-link-state-af | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-link-state-mechanisms-and-update-groups/bgp-link-state.html) |
| iosxr-igmp-snooping-profile | snooping | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/multicast/25xx/configuration/guide/b-multicast-cg-cisco8k-r25xx/m-implementing-layer-2-multicast.html) |
| iosxr-gre-ipv4-encap | gre-and-ip-tunnels | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/gre-tunnels-overview/gre-tunnels-intro.html) |
| iosxr-vxlan-l2-gateway | vxlan | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-24xx/implementing-VxLAN.html) |
| iosxr-mac-acl-interface | mac-acls | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html) |
| iosxr-lpts-control-plane-flow | control-plane-policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/local-packet-transport-services/lpts-policers.html) |
| iosxr-ikev2-profile-outline | ipsec-and-ike | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/ipsec-commands.html) |
| iosxr-bng-ipoe-dual-stack | bng-and-service-policies | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/bng/configuration/guide/b-bng-cg-asr9000-26xx.pdf#page=570) |
| iosxr-qos-marking-class-policy | marking-and-trust | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/modular-qos/modular-qos-config-cisco8000/wrapper-qos-classify-packets/configure-packet-classification-and-specify-qos-actions.html) |
| iosxr-qos-police-policy | policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/modular-qos/modular-qos-config-cisco8000/wrapper-qos-mqc-overview/mqc-overview.html) |
| iosxr-span-to-file-capture | packet-capture | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/span-to-file-overview/span-to-file-8k.html) |
| iosxr-nd-advertisement-window | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.html) |
| iosxr-nd-default-withdrawal | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.html) |
| iosxr-nd-dhcp-flags | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.html) |
| iosxr-nd-reachability-and-retries | neighbor-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.html) |
| iosxr-bmp-ipv6-server | bgp-monitoring | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/cumulative/command/reference/b-bgp-cr-cisco8000/m-bgp-commands-8k.html) |
| iosxr-bgp-router-id-standalone | instance-and-as | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/25xx/b-bgp-cg-25xx-ncs540.pdf#page=16) |
| iosxr-asr-group-inheritance | ios-xr-hierarchy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/configuration/b-general-administration-configuration-ios-xr-asr9000/m-configuration-groups.html) |
| iosxr-bg-vlan-attachment | vlan-database | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/l2vpn/71x/b-l2vpn-cg-71x-ncs540/b-l2vpn-cg-71x-ncs540_chapter_0110.pdf#page=44) |
| iosxr-file-source-if | file-services | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/host-services-and-applications-commands.pdf#page=56) |
| iosxr-licensing-disconnected | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/licensing/article/ios-xr-smart-licensing-using-policy.html) |
| iosxr-eigrp-global-v4 | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-eigrp.html) |
| iosxr-eigrp-vrf-v4 | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-eigrp.html) |
| iosxr-nat44-cgn-pool-map | nat44 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/cgnat/configuration/guide/b-cgnat-cg-asr9k-711x/cgipv6-over-vsm.html) |
| iosxr-nat64-stateful-pools | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/cgnat/configuration/guide/b-cgnat-cg-asr9k-711x/cgipv6-over-vsm.html) |
| iosxr-vendor-api-grpc-mtls | vendor-apis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/programmability/711x/configuration/guide/b-programmability-cg-ncs5500-711x/use-grpc-protocol-to-define-network-operations-with-data-models.html) |
| iosxr-nsr-process-failure-switchover | failure-and-upgrade-behavior | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/711x/configuration/guide/b-ip-addresses-cg-ncs5500-711x/configuring-transports.pdf#page=2) |
| iosxr-appmgr-peer-addresses | application-hosting | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/app-hosting/b-application-hosting-configuration-guide-ncs5500.pdf#page=72) |
| iosxr-eem-policy-registration | event-automation | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/system-monitoring/25xx/b-system-monitoring-cg-25xx-ncs560.pdf#page=68) |
| iosxr-eigrp-vrf-passive | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-eigrp.html) |
| iosxr-eigrp-link-timers | eigrp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-eigrp.html) |
| iosxr-bgp-limit-ipv6-restart | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) |
| iosxr-bgp-limit-ipv4-warning-only | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) |
| iosxr-bgp-rr-ipv4-client | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/26xx/configuration/guide/b-bgp-cg-ncs5500-26xx/implementing-bgp.html) |
| iosxr-dci-evpn-stitching-rt | dc-interconnect | Inspect only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l3vpn-cg-ncs5500-26xx/implementing-dci-vxlan-l3gw.html) |
| iosxr-bgp-ipv6-neighbor-limit-restart | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) |
| iosxr-bgp-ipv4-neighbor-limit-warning-only | prefix-limits | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) |
| iosxr-bgp-ipv4-ibgp-reflector-client-policy | route-reflection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.html) |
| iosxr-neighbor-group-two-members | templates | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/cumulative/command/reference/b-bgp-cr-cisco8000/m-bgp-commands-8k.html) |
| iosxr-rbac-task-pair | local-users-and-rbac | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/authentication-authorization-and-accounting-commands.html) |
| iosxr-bgp-add-paths-both | path-selection | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/cumulative/command/reference/b-bgp-cr-cisco8000/m-bgp-commands-8k.html) |
| iosxr-relay6-single | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-dhcp-overview/configure-dhcpv6-stateless-relay-agent.html) |
| iosxr-relay6-shared | dhcpv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-dhcp-overview/configure-dhcpv6-stateless-relay-agent.html) |
| iosxr-ethernet-wan-dot1q-dual-stack-routed | ethernet-wan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/interfaces/72x/configuration/guide/b-interfaces-hardware-component-cg-ncs5000-72x/b-interfaces-hardware-component-cg-ncs5000-71x_chapter_01000.html) |
| iosxr-ethernet-wan-efp-pseudowire | ethernet-wan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/m-implement-point-to-point-layer-2-services.html) |
| iosxr-ethernet-services-ipv4-ethertype | mac-acls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html) |
| iosxr-ethernet-services-ingress | mac-acls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html) |
| iosxr-efp-zero-index | qinq-and-evc | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-4/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-74x/b-interfaces-hardware-component-cg-asr9000-71x_chapter_0110.html) |
| iosxr-icmp-interval-general | icmp-and-path-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.pdf#page=8) |
| iosxr-icmp-interval-df | icmp-and-path-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.pdf#page=8) |
| iosxr-icmp-interval-paired | icmp-and-path-discovery | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.pdf#page=8) |
| iosxr-vpn-targets-ipv4-symmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=28) |
| iosxr-vpn-targets-ipv4-asymmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=28) |
| iosxr-vpn-targets-ipv4-receive | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=28) |
| iosxr-vpn-targets-ipv6-symmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=28) |
| iosxr-vpn-targets-ipv6-asymmetric | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=28) |
| iosxr-vpn-targets-ipv6-receive | l3vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=28) |
| iosxr-evpn-evi-rt-advertise | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-esi-single-active | evpn-multihoming | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-bridge-member-vni | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-ibgp-source | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-evpn-bridge-domain-evi-complete-ac | evpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html) |
| iosxr-vxlan-l2-gateway-complete | vxlan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-24xx/implementing-VxLAN.html) |
| iosxr-evpn-bvi-short-mac | anycast-gateway | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-711x/configure-evpn-irb.html) |
| iosxr-rpki-bind-source | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-bgp.html) |
| iosxr-rpki-two-caches | rpki | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-session-security-mechanisms/c-bgp-prefix-origin-validation-mechanisms.html) |
| iosxr-dhcpv4-daps-service-profile-26 | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/24xx/b-ip-addresses-cg-24xx-ncs540/implementing-dhcp-relay.html) |
| iosxr-dhcpv4-multi-daps-vrf-27 | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/24xx/b-ip-addresses-cg-24xx-ncs540/implementing-dhcp-relay.html) |
| iosxr-partner-ospf-static | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l3vpn/configuration/guide/b-l3vpn-cg-asr9000-24xx.pdf#page=54) |
| iosxr-partner-ospf-connected | redistribution | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l3vpn/configuration/guide/b-l3vpn-cg-asr9000-24xx.pdf#page=54) |
| iosxr-dhcp-daps-default-router-exclusion | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/710x/b-ip-addresses-cg-710x-ncs540.pdf#page=197) |
| iosxr-dhcp-server-profile-lease | dhcp-server | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/ip-addresses/command/reference/b-ip-addresses-cr-asr9000/b-ipaddr-cr-asr9k_chapter_0100.pdf#page=40) |
| iosxr-erspan-gre-ipv6-bundle | span-and-erspan | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/erspan-overview/erspan-over-gre-ipv6-8k.html) |
| iosxr-xrlag-min-active-two-lacp-members | lacp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/link-bundling-commands.html) |
| iosxr-xrlag-static-member-mode-on | lacp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/link-bundling-commands.html) |
| iosxr-xrlag-hot-standby-single-active | lacp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/link-bundling-commands.html) |
| iosxr-xrlag-maximum-active-two | lacp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/link-bundling-commands.html) |
| iosxr-xrlag-twentyfivegig-member | lacp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-25xx/configuring-link-bundling.html) |
| iosxr-xrlag-lacp-non-revertive | lacp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-25xx/configuring-link-bundling.html) |
| iosxr-bgp-af-policy-in-out-and-prefix-limit | routing-bgp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-core-bgp-configurations/r-neighbor-submode.html) |
| iosxr-bgp-af-ipv4-max-prefix-warning | routing-bgp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) |
| iosxr-bgp-af-ipv6-max-prefix-restart | routing-bgp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) |
| iosxr-bgp-process-graceful-restart | routing-bgp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/cumulative/command/reference/b-bgp-cr-cisco8000/m-bgp-commands-8k.html) |
| iosxr-bgp-af-ipv6-outbound-policy | routing-bgp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-core-bgp-configurations/r-neighbor-submode.html) |
| iosxr-ethernet-wan-l3-qinq-mtu-dual-stack | ethernet-wan-l3-qinq | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/interfaces/72x/configuration/guide/b-interfaces-hardware-component-cg-ncs5000-72x/b-interfaces-hardware-component-cg-ncs5000-71x_chapter_01000.html) |
| iosxr-ethernet-wan-l3-qinq-dot1ad-bundle | ethernet-wan-l3-qinq | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/interfaces/72x/configuration/guide/b-interfaces-hardware-component-cg-ncs5000-72x/b-interfaces-hardware-component-cg-ncs5000-71x_chapter_01000.html) |
| iosxr-ethernet-wan-l3-qinq-inner-range | ethernet-wan-l3-qinq | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/interfaces/72x/configuration/guide/b-interfaces-hardware-component-cg-ncs5000-72x/b-interfaces-hardware-component-cg-ncs5000-71x_chapter_01000.html) |
| iosxr-ethernet-wan-l3-qinq-shared-outer | ethernet-wan-l3-qinq | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/interfaces/72x/configuration/guide/b-interfaces-hardware-component-cg-ncs5000-72x/b-interfaces-hardware-component-cg-ncs5000-71x_chapter_01000.html) |
| iosxr-vpws-efp-mpls-pw-class | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/configure-point-to-point-layer-2-services.html) |
| iosxr-vpws-qinq-redundant-pw-distinct-id | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/configure-point-to-point-layer-2-services.html) |
| iosxr-vpws-two-p2p-one-group | l2vpn | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/configure-point-to-point-layer-2-services.html) |
| iosxr-vpls-vfi-core-pw-mesh | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/implementing-multipoint-layer-2-services.html) |
| iosxr-vpls-access-pw-split-horizon | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/split-horizon-groups.html) |
| iosxr-vpls-vfi-dual-attachment-split-horizon | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/configure-point-to-point-layer-2-services.html) |
| iosxr-vpls-access-pw-redundancy | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/configure-point-to-point-layer-2-services.html) |
| iosxr-vpls-vfi-admin-shutdown | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/implementing-multipoint-layer-2-services.html) |
| iosxr-vpls-vfi-multiple-bridge-domains | vpls | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/implementing-multipoint-layer-2-services.html) |
| iosxr-loopback-dual-stack-secondary | interfaces-loopback | Typed | [Source](https://netascode.cisco.com/docs/data_models/iosxr/interface/loopback/) |
| iosxr-loopback-vrf-dual-stack | interfaces-loopback | Typed | [Source](https://netascode.cisco.com/docs/data_models/iosxr/interface/loopback/) |
| iosxr-bundle-static-default-mode | interfaces-bundle | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/m-link-bundling-commands-8k.html) |
| iosxr-bundle-lacp-minimum-bandwidth-wait | interfaces-bundle | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/m-link-bundling-commands-8k.html) |
| iosxr-bundle-lacp-member-priority-period | interfaces-bundle | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/m-link-bundling-commands-8k.html) |
| iosxr-bvi-irb-full-port | svi-and-irb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/configure-integrated-routing-and-bridging-overview/irb-configuration-examples.html) |
| iosxr-bvi-irb-exact-tag-secondary | svi-and-irb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/configure-integrated-routing-and-bridging-overview/irb-configuration-examples.html) |
| iosxr-bvi-irb-bundle-ether | svi-and-irb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/configure-integrated-routing-and-bridging-overview/irb-configuration-examples.html) |
| iosxr-bridge-mac-learning-disable-aging | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/layer-2-bridging-services.html) |
| iosxr-bridge-unknown-unicast-flood-disable | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/flooding-disable.html) |
| iosxr-bridge-all-flood-disable | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/flooding-disable.html) |
| iosxr-bridge-static-fdb-attachment-and-drop | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/lxvpn/command/reference/b-lxvpn-cr-asr9000/multipoint-layer-2-services-commands.html) |
| iosxr-bridge-static-fdb-pseudowire | bridging-and-fdb | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/lxvpn/command/reference/b-lxvpn-cr-asr9000/multipoint-layer-2-services-commands.html) |
| iosxr-sr-global-block-default | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-sr-global-block-and-sr-local-block.html) |
| iosxr-sr-global-block-high-range | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-sr-global-block-and-sr-local-block.html) |
| iosxr-sr-isis-ipv4 | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-segment-routing-for-is-is-protocol.html) |
| iosxr-sr-isis-ipv6 | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-segment-routing-for-is-is-protocol.html) |
| iosxr-sr-isis-dual-stack | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-segment-routing-for-is-is-protocol.html) |
| iosxr-srv6-locator-core | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/SRv6/srv6-config-guide-cisco8000/enable-traffic-steering-with-srv6-locators/configure-srv6-locators.html) |
| iosxr-srv6-locator-edge | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/SRv6/srv6-config-guide-cisco8000/enable-traffic-steering-with-srv6-locators/configure-srv6-locators.html) |
| iosxr-srte-explicit-two-segment | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/711x/configuration/guide/b-segment-routing-cg-cisco8000-711x.pdf#page=139) |
| iosxr-srte-explicit-v6-endpoint | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/segment-routing/26xx/b-segment-routing-cg-26xx-ncs560/configure-sr-te-policies.html) |
| iosxr-srte-dynamic-primary | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/segment-routing/26xx/b-segment-routing-cg-26xx-ncs560/configure-sr-te-policies.html) |
| iosxr-srte-dynamic-backup-policy | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/711x/configuration/guide/b-segment-routing-cg-cisco8000-711x.pdf#page=139) |
| iosxr-srte-ipv6-endpoint-mpls-explicit | segment-routing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/segment-routing/26xx/b-segment-routing-cg-26xx-ncs560/configure-sr-te-policies.html) |
| iosxr-srte-binding-sid-explicit-path | sr-policy-and-pcep | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/79x/b-segment-routing-cg-cisco8000-79x.pdf#page=155) |
| iosxr-srte-binding-sid-dynamic-pcep | sr-policy-and-pcep | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/79x/b-segment-routing-cg-cisco8000-79x.pdf#page=155) |
| iosxr-srte-binding-sid-stitch-label | sr-policy-and-pcep | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/79x/b-segment-routing-cg-cisco8000-79x.pdf#page=155) |
| iosxr-link-state-two-collectors | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-link-state-mechanisms-and-update-groups/bgp-link-state.html) |
| iosxr-link-state-internal | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-link-state-mechanisms-and-update-groups/bgp-link-state.html) |
| iosxr-link-state-unicast-mixed | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-link-state-mechanisms-and-update-groups/bgp-link-state.html) |
| iosxr-link-state-four-byte-as | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-link-state-mechanisms-and-update-groups/bgp-link-state.html) |
| iosxr-link-state-unrelated-peer | link-state | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-link-state-mechanisms-and-update-groups/bgp-link-state.html) |
| iosxr-rsvp-core-a | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/26xx/configuration/mpls/b-mpls-cg-cisco8000-26xx/implementing-RSVP-MPLS-TE.pdf) |
| iosxr-rsvp-core-b | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/26xx/configuration/mpls/b-mpls-cg-cisco8000-26xx/implementing-RSVP-MPLS-TE.pdf) |
| iosxr-rsvp-edge-a | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/26xx/configuration/mpls/b-mpls-cg-cisco8000-26xx/implementing-RSVP-MPLS-TE.pdf) |
| iosxr-mpls-te-link-enable | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/mpls/configuration/guide/b-mpls-cg-asr9000-25xx/implementing-mpls-te.html) |
| iosxr-mpls-te-numbered-tunnel-dynamic-source | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/mpls/configuration/guide/b-mpls-cg-asr9000-25xx/implementing-mpls-te.html) |
| iosxr-rsvp-numbered-fallback | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/mpls/configuration/guide/b-mpls-cg-asr9000-25xx/implementing-mpls-te.html) |
| iosxr-rsvp-named-dynamic | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/mpls/configuration/guide/b-mpls-cg-asr9000-25xx/implementing-mpls-te.html) |
| iosxr-rsvp-named-backup-dynamic | rsvp-te | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/mpls/configuration/guide/b-mpls-cg-asr9000-25xx/implementing-mpls-te.html) |
| iosxr-ospf-lfa-area0-router-id | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/78x/b-routing-cg-cisco8000-78x.pdf#page=196) |
| iosxr-ospf-lfa-area10-b | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/78x/b-routing-cg-cisco8000-78x.pdf#page=196) |
| iosxr-ospf-lfa-multiple-links | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/78x/b-routing-cg-cisco8000-78x.pdf#page=196) |
| iosxr-ospf-lfa-second-process | igp-fast-reroute | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/78x/b-routing-cg-cisco8000-78x.pdf#page=196) |
| iosxr-wred-dscp-default | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-dscp-af11 | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-dscp-ef | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-dscp-byte-thresholds | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-dscp-high-mark | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-default-units | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-three-dscp-values | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-microseconds | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-milliseconds | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-kilobytes | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-megabytes | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-wred-gigabytes | buffers-and-wred | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) |
| iosxr-hsrp-v1-default-group | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-hsrp-v2-group-255 | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-hsrp-v2-group-256 | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-hsrp-preempt-delay-zero | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-hsrp-priority-200 | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-hsrp-track-one | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-hsrp-track-two | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-hsrp-ipv6-autoconfig | fhrp-hsrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-vrrp-ipv4-min-priority | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/25xx/b-ip-addresses-cg-25xx-ncs540.pdf#page=172) |
| iosxr-vrrp-ipv4-max-priority | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/25xx/b-ip-addresses-cg-25xx-ncs540.pdf#page=172) |
| iosxr-vrrpv3-explicit-version | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/25xx/b-ip-addresses-cg-25xx-ncs540.pdf#page=172) |
| iosxr-vrrp-advertisement-one | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/25xx/b-ip-addresses-cg-25xx-ncs540.pdf#page=172) |
| iosxr-vrrp-advertisement-10 | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/25xx/b-ip-addresses-cg-25xx-ncs540.pdf#page=172) |
| iosxr-vrrp-preempt-delay | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/25xx/b-ip-addresses-cg-25xx-ncs540.pdf#page=172) |
| iosxr-vrrp-track-interface | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/25xx/b-ip-addresses-cg-25xx-ncs540.pdf#page=172) |
| iosxr-vrrp-ipv6-linklocal | fhrp-vrrp | Candidate only | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/25xx/b-ip-addresses-cg-25xx-ncs540.pdf#page=172) |
| iosxr-dhcpv4-relay-vrf-helper | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/25xx/configuration/guide/b-ip-addresses-cg-8k-25xx/implementing-dhcp.pdf#page=4) |
| iosxr-dhcpv4-relay-giaddr | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/25xx/configuration/guide/b-ip-addresses-cg-8k-25xx/implementing-dhcp.pdf#page=4) |
| iosxr-dhcpv4-relay-multiple-helpers | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/25xx/configuration/guide/b-ip-addresses-cg-8k-25xx/implementing-dhcp.pdf#page=4) |
| iosxr-dhcpv4-relay-profile-shared-binding | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/25xx/configuration/guide/b-ip-addresses-cg-8k-25xx/implementing-dhcp.pdf#page=4) |
| iosxr-dhcpv4-relay-mixed-vrfs | dhcp-relay | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/25xx/configuration/guide/b-ip-addresses-cg-8k-25xx/implementing-dhcp.pdf#page=4) |
| iosxr-flowspec-af-typed | flowspec | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-bgp-flowspec.html) |
| iosxr-ospfv3-p2p-interface-tuning | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/ospfv3-commands.html) |
| iosxr-ospfv3-broadcast-priority | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/ospfv3-commands.html) |
| iosxr-ospfv3-retransmit-delay | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/ospfv3-commands.html) |
| iosxr-ospfv3-interface-cost-only | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/ospfv3-commands.html) |
| iosxr-ospfv3-inherited-timers | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/ospfv3-commands.html) |
| iosxr-ospfv3-per-link-override | ospfv3 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/ospfv3-commands.html) |
| iosxr-file-services-tftp-loopback-source | file-services | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/host-services-and-applications-commands.html) |
| iosxr-clock-cst-half-hour-ipv6-ntp | clock | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/optical/ncs1014/configuration/guide/b-ncs1014-system-setup-guide-711x.pdf#page=32) |
| iosxr-syslog-ipv6-mgmt-vrf | syslog | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/system-monitoring/b-ncs5500-system-monitoring-cli-reference.pdf#page=108) |
| iosxr-ospf-nonbackbone-p2p-area | ospf-areas | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/routing/configuration/guide/b-routing-cg-asr9000-711x/implementing-ospf.html) |
| iosxr-bfd-bundle-ether-ipv4-ietf | routing-bfd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/26xx/b-routing-cg-26xx-ncs540/bfd-over-bundle.pdf#page=20) |
| iosxr-bfd-bundle-ether-ipv6-ietf | routing-bfd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/26xx/b-routing-cg-26xx-ncs540/bfd-over-bundle.pdf#page=20) |
| iosxr-cdp-hundredgig | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/configuration-guide/system-management-configuration-guide-for-cisco-8000-series-routers-cisco-ios-xr-releases/cisco-discovery-protocol/enabling-cdp-sf.html) |
| iosxr-cdp-port-selection | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-cdp-commands.html) |
| iosxr-cdp-globally-off | cdp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-cdp-commands.html) |
| iosxr-bfd-dual-stack-bundle-peer-1 | routing-bfd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/26xx/b-routing-cg-26xx-ncs540/bfd-over-bundle.pdf#page=9) |
| iosxr-bfd-dual-stack-bundle-peer-2 | routing-bfd | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/26xx/b-routing-cg-26xx-ncs540/bfd-over-bundle.pdf#page=9) |
| iosxr-rip-process-directional-policy | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/m-rip-commands-fretta.html) |
| iosxr-rip-ethernet-policy-override | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/m-rip-commands-fretta.html) |
| iosxr-rip-passive-policy-guard | rip-and-ripng | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/m-rip-commands-fretta.html) |
| iosxr-radius-shared-global-two-groups | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/system-security/configuration/guide/b-system-security-cg-asr9000-24xx/configuring-aaa-services.html) |
| iosxr-radius-same-ip-two-global-pairs | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/system-security/configuration/guide/b-system-security-cg-asr9000-711x/configuring-aaa-services.html) |
| iosxr-radius-private-vrf-overlap | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/system-security/configuration/guide/b-system-security-cg-asr9000-24xx/configuring-aaa-services.html) |
| iosxr-radius-private-v6-and-v4 | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/system-security/configuration/guide/b-system-security-cg-asr9000-24xx/configuring-aaa-services.html) |
| iosxr-radius-accounting-disabled | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/security/command/reference/b-system-security-cr-asr9k/b-system-security-cr-71x-asr9k_chapter_01.html) |
| iosxr-radius-authentication-disabled | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/security/command/reference/b-system-security-cr-asr9k/b-system-security-cr-71x-asr9k_chapter_01.html) |
| iosxr-radius-private-and-global-order | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/security/command/reference/b-system-security-cr-asr9k/b-system-security-cr-71x-asr9k_chapter_01.html) |
| iosxr-radius-global-default-ports | radius | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/security/command/reference/b-system-security-cr-asr9k/b-system-security-cr-71x-asr9k_chapter_01.html) |
| iosxr-iccp-group-neighbor | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) |
| iosxr-iccp-isolation-recovery-delay | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) |
| iosxr-mlacp-system-mac | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) |
| iosxr-mlacp-system-priority-node | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) |
| iosxr-mlacp-bundle-binding | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) |
| iosxr-mlacp-bundle-timers | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) |
| iosxr-ethernet-bundle-member-active | interfaces-bundle | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) |
| iosxr-iccp-backbone-ethernet-monitor | multichassis-aggregation | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) |
| iosxr-bgp-nsr-disabled | routing-bgp-redundancy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-bgp.html) |
| iosxr-bgp-nsr-enabled-explicit | routing-bgp-redundancy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-bgp.html) |
| iosxr-gw-candidate-hsrp-physical-a | iosxr-hsrp-ethernet-physical-peer-candidate | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-gw-candidate-hsrp-physical-b | iosxr-hsrp-ethernet-physical-peer-candidate | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-gw-candidate-hsrp-bundle-a | iosxr-hsrp-ethernet-bundle-peer-candidate | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-gw-candidate-hsrp-bundle-b | iosxr-hsrp-ethernet-bundle-peer-candidate | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-hsrp-overview/hsrp-over-physical-and-bundle-interfaces.html) |
| iosxr-gw-candidate-vrrp-physical-a | iosxr-vrrp-ethernet-physical-peer-candidate | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-vrrp-overview/vrrp-over-physical-and-bundle-interfaces.html) |
| iosxr-gw-candidate-vrrp-physical-b | iosxr-vrrp-ethernet-physical-peer-candidate | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-vrrp-overview/vrrp-over-physical-and-bundle-interfaces.html) |
| iosxr-gw-candidate-vrrp-bundle-a | iosxr-vrrp-ethernet-bundle-peer-candidate | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-vrrp-overview/vrrp-over-physical-and-bundle-interfaces.html) |
| iosxr-gw-candidate-vrrp-bundle-b | iosxr-vrrp-ethernet-bundle-peer-candidate | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-vrrp-overview/vrrp-over-physical-and-bundle-interfaces.html) |
| iosxr-span-file-receive-linear | packet-capture | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/span-to-file-overview/span-to-file-8k.html) |
| iosxr-span-file-transit-tx | packet-capture | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/span-to-file-overview/span-to-file-8k.html) |
| iosxr-span-file-explicit-circular | packet-capture | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/span-to-file-overview/span-to-file-8k.html) |
| iosxr-span-file-two-interfaces | packet-capture | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/span-to-file-overview/span-to-file-8k.html) |
| iosxr-span-file-mixed-directions | packet-capture | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/span-to-file-overview/span-to-file-8k.html) |
| iosxr-grpc-certificate-port-zero | vendor-apis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/programmability/711x/configuration/guide/b-programmability-cg-ncs5500-711x/use-grpc-protocol-to-define-network-operations-with-data-models.html) |
| iosxr-grpc-certificate-dedicated-port | vendor-apis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/programmability/711x/configuration/guide/b-programmability-cg-ncs5500-711x/use-grpc-protocol-to-define-network-operations-with-data-models.html) |
| iosxr-grpc-explicit-version-control | vendor-apis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/programmability/711x/configuration/guide/b-programmability-cg-ncs5500-711x/use-grpc-protocol-to-define-network-operations-with-data-models.html) |
| iosxr-grpc-mutual-dedicated-port | vendor-apis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/programmability/711x/configuration/guide/b-programmability-cg-ncs5500-711x/use-grpc-protocol-to-define-network-operations-with-data-models.html) |
| iosxr-pure-isis-ipv4-l2-ptp | routing-isis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=95) |
| iosxr-pure-isis-dual-stack-bundle | routing-isis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=95) |
| iosxr-pure-isis-ipv6-level12 | routing-isis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=95) |
| iosxr-pure-isis-two-ethernet-links | routing-isis | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=95) |
| iosxr-pure-bgp-af-ipv4-ebgp | address-families | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-enabling-and-setting-up-bgp/t-enable-bgp-routing.html) |
| iosxr-pure-bgp-af-ipv6-ebgp | address-families | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-enabling-and-setting-up-bgp/t-enable-bgp-routing.html) |
| iosxr-pure-bgp-af-dual-stack-peers | address-families | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-enabling-and-setting-up-bgp/t-enable-bgp-routing.html) |
| iosxr-pure-bgp-af-ipv4-ibgp | address-families | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-enabling-and-setting-up-bgp/t-enable-bgp-routing.html) |
| iosxr-pure-policy-bgp-ipv4-in-out | policy-attachment | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/applying-and-managing-routing-policies-wrapper/attaching-a-routing-policy.html) |
| iosxr-pure-policy-bgp-ipv6-in | policy-attachment | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/applying-and-managing-routing-policies-wrapper/attaching-a-routing-policy.html) |
| iosxr-pure-policy-bgp-ipv6-out-community | policy-attachment | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/applying-and-managing-routing-policies-wrapper/attaching-a-routing-policy.html) |
| iosxr-pure-policy-bgp-ipv4-in-community | policy-attachment | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/applying-and-managing-routing-policies-wrapper/attaching-a-routing-policy.html) |
| iosxr-group-gige-mtu-description | ios-xr-hierarchy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/configuration/b-general-administration-configuration-ios-xr-asr9000/m-configuration-groups.html) |
| iosxr-group-hundredgige-description | ios-xr-hierarchy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/configuration/b-general-administration-configuration-ios-xr-asr9000/m-configuration-groups.html) |
| iosxr-group-multiple-literal-targets | ios-xr-hierarchy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/configuration/b-general-administration-configuration-ios-xr-asr9000/m-configuration-groups.html) |
| iosxr-group-ordered-multiple-applications | ios-xr-hierarchy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/command/b-general-administration-command-ios-xr-asr9000/m_yr_conf.html) |
| iosxr-group-bundle-description | ios-xr-hierarchy | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/configuration/b-general-administration-configuration-ios-xr-asr9000/m-configuration-groups.html) |
| iosxr-cisco8000-bootz-server | zero-touch-provisioning | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-ztp-commands.html) |
| iosxr-cisco8000-bootz-vrf-interface | zero-touch-provisioning | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-ztp-commands.html) |
| iosxr-bootz-ipv6 | zero-touch-provisioning | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-ztp-commands.html) |
| iosxr-bootz-hostname | zero-touch-provisioning | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-ztp-commands.html) |
| iosxr-bootz-server-inert-readback | zero-touch-provisioning | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-ztp-commands.html) |
| iosxr-bootz-management-vrf-and-server | zero-touch-provisioning | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-ztp-commands.html) |
| iosxr-nat64-stateful-serviceapps | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx/cgipv6-over-vsm.html) |
| iosxr-nat64-stateful-multiple-pools | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/cgnat/command/reference/b-cgnat-cr-asr9000/b-cgnat-cr-asr9000_chapter_01.html) |
| iosxr-nat64-stateful-default-prefix | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/cgnat/command/reference/b-cgnat-cr-asr9000/b-cgnat-cr-asr9000_chapter_01.html) |
| iosxr-nat64-eight-pools | nat64-and-nptv6 | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/cgnat/command/reference/b-cgnat-cr-asr9000/b-cgnat-cr-asr9000_chapter_01.html) |
| iosxr-ipsla-threshold-reaction-hierarchical | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/711x/configuration/guide/b-system-monitoring-cg-cisco8k-711x/implementing-ip-service-level-agreements.html) |
| iosxr-ipsla-jitter-average-threshold | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/b-system-monitoring-cr-cisco8k/m-ip-service-level-agreement-commands-Cisco8000.html) |
| iosxr-ipsla-reaction-consecutive | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/711x/configuration/guide/b-system-monitoring-cg-cisco8k-711x/implementing-ip-service-level-agreements.html) |
| iosxr-ipsla-reaction-trigger-target | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/711x/configuration/guide/b-system-monitoring-cg-cisco8k-711x/implementing-ip-service-level-agreements.html) |
| iosxr-ipsla-two-operation-timeout-trigger | counters-and-thresholds | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/711x/configuration/guide/b-system-monitoring-cg-cisco8k-711x/implementing-ip-service-level-agreements.html) |
| iosxr-slp-transport-cslu | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/licensing/article/ios-xr-smart-licensing-using-policy.html) |
| iosxr-slp-transport-smart | licensing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/licensing/article/ios-xr-smart-licensing-using-policy.html) |
| iosxr-lpts-bgp | control-plane-policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/local-packet-transport-services/lpts-policers.html) |
| iosxr-lpts-node | control-plane-policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/local-packet-transport-services/lpts-policers.html) |
| iosxr-lpts-override | control-plane-policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/local-packet-transport-services/lpts-policers.html) |
| iosxr-lpts-combined | control-plane-policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/local-packet-transport-services/lpts-policers.html) |
| iosxr-ethernet-icmp-redirect-on | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.html) |
| iosxr-ethernet-icmp-allow-errors | ethernet-icmp | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.html) |
| iosxr-qos-dscp-marking | classification | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/qos/710x/configuration/guide/b-qos-cg-ncs5500-710x.pdf#page=69) |
| iosxr-qos-egress-percent-shaping | shaping-and-scheduling | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/qos/710x/configuration/guide/b-qos-cg-ncs5500-710x.pdf#page=113) |
| iosxr-qos-ingress-policing | policing | Typed | [Source](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/qos/710x/configuration/guide/b-qos-cg-ncs5500-710x.pdf#page=176) |

## eos

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| eos-access-vlan | access-vlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-vlans) |
| eos-trunk-native-vlan | trunk-native-vlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-vlans) |
| eos-svi-ipv4 | svi-ipv4 | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-routed-port | routed-port | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-port-channel-lacp | lacp-port-channel | Typed | [Source](https://www.arista.com/en/um-eos/eos-vlans) |
| eos-mlag-peer-link | mlag-peer-link | Typed | [Source](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation) |
| eos-bgp-ipv4-neighbor | bgp-ipv4 | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-ipv6-neighbor | bgp-ipv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-prefix-list-route-map | bgp-policy | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-ipv4-acl | ipv4-acl | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-vrf-interface | vrf-interface | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-vxlan-vtep | vxlan-vtep | Typed | [Source](https://www.arista.com/en/um-eos/eos-vxlan) |
| eos-macsec-mka-profile | macsec-mka | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-ipv6-svi | ipv6-svi | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-ospf-interface | ospf | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-2) |
| eos-static-route | static-route | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-vrrp | vrrp | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-bgp-peer-group | bgp-peer-group | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-evpn | bgp-evpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-vxlan) |
| eos-ospf-passive-interface | ospf-passive | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-2) |
| eos-ospf-authentication | ospf-auth | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ospf) |
| eos-ipv6-acl | ipv6-acl | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-port-security | port-security | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-spanning-tree | spanning-tree | Typed | [Source](https://www.arista.com/en/um-eos/eos-spanning-tree-protocol) |
| eos-lldp | lldp | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-ntp | ntp | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-logging | syslog | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-sflow | sflow | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-and-forwarding) |
| eos-qos-trust-dscp | qos-dscp | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-routed-subinterface | routed-subinterface | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-macsec-static-sak-xpn | macsec-static-sak | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-v4-exact-order | prefix-list | Typed | [Source](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2512) |
| eos-v4-ge-le-range | prefix-list | Typed | [Source](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2512) |
| eos-v4-host-exact | prefix-list | Typed | [Source](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2512) |
| eos-v6-ge-le-range | prefix-list | Typed | [Source](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2535) |
| eos-v4-local-preference | route-map | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-v6-add-community | route-map | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-explicit-deny-sequence | route-map | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-continue-clause | route-map | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-acl-standard-subnet-host | acl-standard | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-acl-standard-resequence-remark | acl-standard | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-acl-extended-tcp-range | acl-extended | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-acl-extended-icmp-dscp | acl-extended | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-acl-ipv6-prefix-icmpv6 | acl-ipv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-acl-ipv6-destination-tcp | acl-ipv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-system-domain-resolver | domain-and-resolver | Typed | [Source](https://www.arista.com/en/um-eos/eos-managing-the-switch-name) |
| eos-system-clock-ntp | clock | Typed | [Source](https://www.arista.com/en/um-eos/eos-system-clock-and-time-protocols) |
| eos-system-syslog | syslog | Typed | [Source](https://www.arista.com/en/um-eos/eos-system-event-logging) |
| eos-system-banner | banners | Typed | [Source](https://www.arista.com/en/um-eos/eos-managing-display-attributes) |
| eos-system-lldp-interface | lldp | Typed | [Source](https://www.arista.com/en/um-eos/eos-link-layer-discovery-protocol) |
| eos-system-snmp-metadata | snmp | Typed | [Source](https://www.arista.com/en/um-eos/eos-snmp) |
| eos-vrrp-v3-ipv6-priority | fhrp-vrrp | Typed | [Source](https://www.arista.com/en/um-eos/eos-vrrp-and-varp) |
| eos-vrrp-tracked-object-decrement | fhrp-vrrp | Typed | [Source](https://www.arista.com/en/um-eos/eos-vrrp-and-varp) |
| eos-bgp-instance-as | instance-and-as | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-peer-template | templates | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-ipv6-family | address-families | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-gtsm | session-protection | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-peer-timers | timers-and-restart | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-policy-attachment | policy-attachment | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-prefix-limit | prefix-limits | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-origination | origination | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-path-weight | path-selection | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-route-reflector | route-reflection | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-igmp-interface | igmp-and-mld | Typed | [Source](https://www.arista.com/en/um-eos/eos-igmp-and-igmp-snooping) |
| eos-igmp-snooping | snooping | Typed | [Source](https://www.arista.com/en/um-eos/eos-igmp-and-igmp-snooping) |
| eos-pim-sparse-rp | pim | Typed | [Source](https://www.arista.com/en/um-eos/eos-protocol-independent-multicast) |
| eos-msdp-peer | msdp-and-anycast-rp | Typed | [Source](https://www.arista.com/en/um-eos/eos-multicast-source-discovery-protocol-msdp) |
| eos-mpls-forwarding | mpls-forwarding | Typed | [Source](https://www.arista.com/en/um-eos/eos-mpls) |
| eos-ldp-targeted-peer | ldp | Typed | [Source](https://www.arista.com/en/um-eos/eos-mpls-commands) |
| eos-rsvp-enable | rsvp-te | Typed | [Source](https://www.arista.com/en/um-eos/eos-rsvp-te-overview) |
| eos-ldp-pseudowire | l2vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-ldp-pseudowire) |
| eos-bgp-mpls-vrf | l3vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) |
| eos-isis-sr-mpls | sr-mpls | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-evpn-address-family | evpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-vxlan-configuration) |
| eos-evpn-multihoming-esi | evpn-multihoming | Typed | [Source](https://www.arista.com/en/um-eos/eos-vxlan-configuration) |
| eos-vxlan-dci | dc-interconnect | Typed | [Source](https://www.arista.com/en/um-eos/eos-vxlan-configuration) |
| eos-gre-tunnel | gre-and-ip-tunnels | Typed | [Source](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2149) |
| eos-eapi-https | vendor-apis | Typed | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-gnmi-enable | gnmi-and-openconfig | Typed | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-gnmi-telemetry | telemetry | Typed | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-mac-acl | mac-acls | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-mac-acl-binding | acl-bindings | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-copp-lldp | control-plane-policing | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-qos-classification | classification | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-qos-trust | marking-and-trust | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-qos-police | policing | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-qos-port-shaping | shaping-and-scheduling | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-qos-queue-shaping | buffers-and-wred | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-qos-pfc | lossless-ethernet | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control) |
| eos-management-vrf-http-api | management-vrf | Typed | [Source](https://anta.arista.com/v1.11.0/getting-started/) |
| eos-console-ssh-idle-timeout | console-and-vty | Typed | [Source](https://www.arista.com/en/um-eos/eos-connection-management) |
| eos-local-user-role-reference | local-users-and-rbac | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-aaa-local-fallback | aaa-method-lists | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-radius-server-group | radius | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-tacacs-server-group | tacacs | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-ssh-session-limit | ssh | Typed | [Source](https://github.com/aristanetworks/avd/blob/v6.1.0/python-avd/pyavd/_eos_cli_config_gen/j2templates/eos/management-ssh.j2) |
| eos-config-session-description | configuration-transactions | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-netconf-management-enable | netconf | Typed | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-restconf-management-enable | restconf | Typed | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-span-filtered-local-mirror | span-and-erspan | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-storm-control-unknown-unicast | storm-control | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-twamp-light-reflector | active-probes | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-loopback-description | loopback | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-private-vlan-isolated | private-vlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-static-fdb-entry | bridging-and-fdb | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-stp-edge-bpdu-guard | stp-edge-protection | Typed | [Source](https://www.arista.com/en/um-eos/eos-spanning-tree-protocol) |
| eos-storm-control-broadcast | storm-control | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-dot1x-authenticator-baseline | 802-1x-and-mab | Typed | [Source](https://www.arista.com/en/um-eos/eos-control-plane-security) |
| eos-dhcp-snooping-option82 | dhcp-snooping | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-ip-source-guard | arp-inspection-and-ip-source-guard | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-ipv6-neighbor-advertisement-timers | neighbor-discovery | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv6) |
| eos-dhcpv4-synthetic-scope | dhcp-server | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-dhcpv6-subnet-dns | dhcpv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-dynamic-nat-overload-profile | nat44 | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-urpf-loose-mode | reverse-path-validation | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-pbr-class-and-policy | policy-based-routing | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-bgp-ecmp-limit | ecmp-and-hashing | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bfd-profile-intervals | bfd | Typed | [Source](https://www.arista.com/en/um-eos/eos-bidirectional-forwarding-detection) |
| eos-rip-v2-interface | rip-and-ripng | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) |
| eos-ospfv3-interface | ospfv3 | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-ospfv3-stub-area | ospf-areas | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-isis-net-and-interface | is-is | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-isis-ti-lfa-link-protection | igp-fast-reroute | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-isis-redistribute-connected | redistribution | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-bgp-community-list | community-sets | Typed | [Source](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=3432) |
| eos-bgp-as-path-list | as-path-lists | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-flowspec-family | flowspec | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-link-state-af | link-state | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-srv6-default-vrf-local-address | srv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-segment-routing-over-ipv6-srv6) |
| eos-ipsec-key-length-check | ipsec-and-ike | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-mac-address-learning-aging | bridging-and-fdb | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-neighbor-discovery-ra-60 | neighbor-discovery | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv6) |
| eos-ospfv3-passive-interface | ospfv3 | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-isis-passive-interface | is-is | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-isis-ipv6-multitopology | is-is | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-flow-spec-counter-poll | flowspec | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-maximum-paths-aspath-relax | ecmp-and-hashing | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-private-vlan-promiscuous | private-vlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-ospfv3-area-range | ospf-areas | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-pbr-ipv6-policy | policy-based-routing | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-bgp-flow-spec-interface-enable | flowspec | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-mgmt-ssh-access-list | ssh | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-restconf-vrf-context | restconf | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-netconf-vrf-context | netconf | Typed | [Source](https://aristanetworks.github.io/openmgmt/configuration/netconf/) |
| eos-dhcp-server-global-domain | dhcp-server | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-isis-metric-interface | is-is | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-rpki-cache-reference | rpki | Typed | [Source](https://www.arista.com/en/support/advisories-notices/security-advisory/25044-security-advisory-0222) |
| eos-sr-policy-static-candidate | sr-policy-and-pcep | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-dns-proxy-disable | dns-proxy-and-forwarding | Typed | [Source](https://www.arista.com/en/support/advisories-notices/security-advisory/12135-security-advisory-61) |
| eos-event-handler-echo-onboot | event-automation | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-command-line-interface-cli) |
| eos-https-client-certificate-request | tls-and-trust | Typed | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-nd-advertisement-window | neighbor-discovery | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv6) |
| eos-nd-default-withdrawal | neighbor-discovery | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv6) |
| eos-nd-dhcp-flags | neighbor-discovery | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv6) |
| eos-nd-reachability-and-retries | neighbor-discovery | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv6) |
| eos-varp-anycast-gateway | anycast-gateway | Typed | [Source](https://www.arista.com/en/um-eos/eos-vrrp-and-varp) |
| eos-link-tracking-upstream-downstream | link-detection | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-qinq-tunnel-port | qinq-and-evc | Typed | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-ipv6-address-locking-port | ipv6-first-hop-security | Typed | [Source](https://www.arista.com/en/um-eos/eos-ip-address-locking) |
| eos-ipv4-icmp-redirect-control | icmp-and-path-discovery | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-ip-counters-layer3 | counters-and-thresholds | Typed | [Source](https://www.arista.com/en/um-eos/eos-ingress-and-egress-per-port-for-ipv4-and-ipv6-counters) |
| eos-overheat-shutdown-policy | environmental-alarms | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-environment-commands) |
| eos-bmp-enable-no-station | bgp-monitoring | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-vpls-address-family | vpls | Typed | [Source](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=3786) |
| eos-ipfix-sampled-tracker | netflow-and-ipfix | Typed | [Source](https://www.arista.com/en/um-eos/eos-sampled-flow-tracking) |
| eos-ipfix-hardware-tracker | netflow-and-ipfix | Typed | [Source](https://www.arista.com/en/um-eos/eos-sampled-flow-tracking) |
| eos-mvpn-rsvp-p2mp | vpn-multicast | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-configuring-rsvp-te-p2mp-tunnels) |
| eos-dci-multidomain-vrf | dc-interconnect | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-configuring-evpn) |
| eos-file-systems-crash-nfs | file-services | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-guest-kvm-definition | application-hosting | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-command-line-interface-cli) |
| eos-select-boot-image | boot-and-upgrade | Typed | [Source](https://www.arista.com/en/um-eos/eos-switch-booting-commands) |
| eos-bgp-max-routes-absolute-warning | prefix-limits | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-max-routes-warning-only | prefix-limits | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-rr-ipv6-client | route-reflection | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bgp-neighbor-weights | path-selection | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-l2-vlan-scope | dhcp-snooping | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-l2-guard-client | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-l2-dai-boundary | arp-inspection-and-ip-source-guard | Typed | [Source](https://www.arista.com/en/um-eos/eos-ipv4) |
| eos-relay6-source | dhcpv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-configuring-dhcp) |
| eos-relay6-simple | dhcpv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-configuring-dhcp) |
| eos-static-fdb-access | bridging-and-fdb | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-static-fdb-trunk | bridging-and-fdb | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-multicast-router | pim | Typed | [Source](https://www.arista.com/en/um-eos/eos-protocol-independent-multicast) |
| eos-multicast-pim-rp | pim | Typed | [Source](https://www.arista.com/en/um-eos/eos-protocol-independent-multicast) |
| eos-multicast-pim-port | pim | Typed | [Source](https://www.arista.com/en/um-eos/eos-protocol-independent-multicast) |
| eos-multicast-igmp-port | igmp-and-mld | Typed | [Source](https://www.arista.com/en/um-eos/eos-igmp-and-igmp-snooping) |
| eos-multicast-snoop | snooping | Typed | [Source](https://www.arista.com/en/um-eos/eos-igmp-and-igmp-snooping) |
| eos-multicast-msdp | msdp-and-anycast-rp | Typed | [Source](https://www.arista.com/en/um-eos/eos-multicast-source-discovery-protocol-msdp) |
| eos-rip-explicit-timers | rip-and-ripng | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) |
| eos-pim-shared-rp-groups | pim | Typed | [Source](https://www.arista.com/en/um-eos/eos-protocol-independent-multicast) |
| eos-extension-repository-url | eos-extensions | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-extension-repository-described | eos-extensions | Inspect only | [Source](https://www.arista.com/en/um-eos/eos-session-management-commands) |
| eos-wan-routed-physical-31 | ethernet-wan | Typed | [Source](https://www.arista.com/en/um-eos/eos-ethernet-ports) |
| eos-wan-dot1q-subinterface-31 | ethernet-wan | Typed | [Source](https://www.arista.com/en/um-eos/eos-ethernet-ports) |
| eos-tracking-object-line-protocol | object-tracking | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-dot1x-authenticator-edge | 802-1x-and-mab | Typed | [Source](https://www.arista.com/en/um-eos/eos-control-plane-security) |
| eos-vpn-targets-ipv4-symmetric | l3vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) |
| eos-vpn-targets-ipv4-asymmetric | l3vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) |
| eos-vpn-targets-ipv4-receive | l3vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) |
| eos-vpn-targets-ipv6-symmetric | l3vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) |
| eos-vpn-targets-ipv6-asymmetric | l3vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) |
| eos-vpn-targets-ipv6-receive | l3vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) |
| eos-vxlan-static-her | vxlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-vxlan-configuration) |
| eos-evpn-mac-vrf-varp | evpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-sample-configurations) |
| eos-evpn-esi-single-active | evpn-multihoming | Typed | [Source](https://www.arista.com/en/um-eos/eos-vxlan-configuration) |
| eos-evpn-two-peers | evpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-configuring-evpn) |
| eos-rpki-local-cache | rpki | Typed | [Source](https://www.arista.com/en/support/advisories-notices/security-advisory/25044-security-advisory-0222) |
| eos-rpki-second-cache | rpki | Typed | [Source](https://www.arista.com/en/support/advisories-notices/security-advisory/25044-security-advisory-0222) |
| eos-dhcp4-two-dns-pool | dhcp-server | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-dhcp4-subnet-lease | dhcp-server | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-dhcp4-global-options | dhcp-server | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-dhcp4-independent-subnets | dhcp-server | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-isis-redistribute-static | redistribution | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-span-port-channel-source | span-and-erspan | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-span-gre-egress | span-and-erspan | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |
| eos-pvlan-community-access-310 | private-vlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-pvlan-isolated-access-320 | private-vlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-pvlan-isolated-secondary-trunk-330 | private-vlan | Typed | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-netconf-explicit-port | netconf | Typed | [Source](https://aristanetworks.github.io/openmgmt/configuration/netconf/) |
| eos-restconf-explicit-port | restconf | Typed | [Source](https://aristanetworks.github.io/openmgmt/configuration/restconf/) |
| eos-ipsec-ike-sa-policy-reference | ipsec-and-ike | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| eos-dhcpv6-subnet-two-dns | dhcpv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-dhcpv6-global-two-dns | dhcpv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-dhcpv6-global-single-dns | dhcpv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-dhcpv6-mixed-v4-v6-subnets | dhcpv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-dhcp-overview) |
| eos-ldp-patch-tagged | l2vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-ldp-pseudowire) |
| eos-ldp-patch-port | l2vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-ldp-pseudowire) |
| eos-patch-local-translation | l2vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-ldp-pseudowire) |
| eos-patch-local-port | l2vpn | Typed | [Source](https://www.arista.com/en/um-eos/eos-ldp-pseudowire) |
| eos-vpls-peer-activation | vpls | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-control-functions) |
| eos-qinq-isolated-port-pair | qinq-and-evc | Typed | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-qinq-priority | qinq-and-evc | Typed | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-qinq-provider-tpid | qinq-and-evc | Typed | [Source](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) |
| eos-core-isis-full | isis-sr-mpls | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-loopback-sid | isis-sr-mpls | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-loopback-v6 | isis-sr-mpls | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-isis-interface | isis-ti-lfa | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-policy | sr-te | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-core-policy-weighted | sr-te | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-core-link-state | bgp-link-state | Typed | [Source](https://www.arista.com/assets/data/pdf/user-manual/CloudEOS_vEOS_Router_Config_Guide.pdf#page=106) |
| eos-core-bgp-srte | sr-te | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-core-proxy-and-prefix | isis-sr-mpls | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-explicit-shutdown | isis-sr-mpls | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-absolute-sid | isis-sr-mpls | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-dual-family-sid | isis-sr-mpls | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-repair-levels | isis-ti-lfa | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-interface-opt-out | isis-ti-lfa | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-dual-stack-repair | isis-ti-lfa | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-core-ipv6-disabled | srv6 | Typed | [Source](https://www.arista.com/en/um-eos/eos-segment-routing-over-ipv6-srv6) |
| eos-core-rsvp-explicit | rsvp-te | Typed | [Source](https://www.arista.com/en/um-eos/eos-rsvp-te-overview) |
| eos-core-srte-v6-peer | sr-te | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-core-srte-multipath | sr-te | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-core-srte-repeat-label | sr-te | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-queue-ecn-delay-q3-10ms | buffers-and-wred | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-queue-ecn-delay-q2-20ms | buffers-and-wred | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-queue-ecn-delay-q4-25ms | buffers-and-wred | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-queue-ecn-delay-q5-50ms | buffers-and-wred | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-queue-ecn-delay-q6-100ms | buffers-and-wred | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-queue-ecn-delay-mixed-units-one-port | buffers-and-wred | Typed | [Source](https://www.arista.com/en/um-eos/eos-quality-of-service) |
| eos-vrrp-ethernet-enabled | fhrp-vrrp | Typed | [Source](https://www.arista.com/en/um-eos/eos-vrrp-and-varp) |
| eos-vrrp-ethernet-disabled | fhrp-vrrp | Typed | [Source](https://www.arista.com/en/um-eos/eos-vrrp-and-varp) |
| eos-isis-passive-metric | routing-isis | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-isis-router-passive | routing-isis | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-isis-overload-dual-stack | routing-isis | Typed | [Source](https://www.arista.com/en/um-eos/eos-is-is) |
| eos-flowspec-af-typed | flowspec | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bmp-active-vrf | bmp-active-station | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bmp-passive-address | bmp-passive-station | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bmp-station-keepalive | bmp-tcp-keepalive | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bmp-local-rib-and-addpath | bmp-rib-and-additional-paths | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bmp-station-bestpath-override | bmp-station-bestpath-export | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-flowspec-mixed-family | flowspec | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-bmp-lab-passive-keepalive | bmp-station | Typed | [Source](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) |
| eos-ospfv3-broadcast-baseline | ospfv3 | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-ospfv3-point-to-point-fast-timers | ospfv3 | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-ospfv3-broadcast-priority | ospfv3 | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-ospfv3-point-to-point-wide-timers | ospfv3 | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-ospfv3-broadcast-high-priority | ospfv3 | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-ospfv3-ethernet-priority-alternate | ospfv3 | Typed | [Source](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) |
| eos-rip-global-directional-maps | rip-and-ripng | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) |
| eos-rip-ethernet-directional-maps | rip-and-ripng | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) |
| eos-rip-per-interface-precedence | rip-and-ripng | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) |
| eos-tacacs-host-controls | tacacs | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-tacacs-group-order-vrf | tacacs | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-aaa-tacacs-order | tacacs | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-aaa-radius-order | radius | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-radius-dual-vrf-identity | radius | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-radius-two-port-pairs | radius | Typed | [Source](https://www.arista.com/en/um-eos/eos-user-security) |
| eos-boot-system-usb | boot-and-upgrade | Typed | [Source](https://www.arista.com/en/um-eos/eos-switch-booting-commands) |
| eos-boot-system-file | boot-and-upgrade | Typed | [Source](https://www.arista.com/en/um-eos/eos-switch-booting-commands) |
| eos-boot-console-speed | boot-and-upgrade | Typed | [Source](https://www.arista.com/en/um-eos/eos-switch-booting-commands) |
| eos-boot-local-swi-and-console | boot-and-upgrade | Typed | [Source](https://www.arista.com/en/um-eos/eos-switch-booting-commands) |
| eos-ip-counters-layer3-out | counters-and-thresholds | Typed | [Source](https://www.arista.com/en/um-eos/eos-ingress-and-egress-per-port-for-ipv4-and-ipv6-counters) |
| eos-ip-counters-layer3-disable-in | counters-and-thresholds | Typed | [Source](https://www.arista.com/en/um-eos/eos-ingress-and-egress-per-port-for-ipv4-and-ipv6-counters) |
| eos-ip-counters-layer3-disable-out | counters-and-thresholds | Typed | [Source](https://www.arista.com/en/um-eos/eos-ingress-and-egress-per-port-for-ipv4-and-ipv6-counters) |
| eos-ip-counters-layer3-pair | counters-and-thresholds | Typed | [Source](https://www.arista.com/en/um-eos/eos-ingress-and-egress-per-port-for-ipv4-and-ipv6-counters) |
| eos-rip-extranet-host | rip-and-ripng | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) |
| eos-rip-extranet-host-tagged | rip-and-ripng | Typed | [Source](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) |
| eos-copp-class-arp | control-plane-policing | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-copp-class-lldp | control-plane-policing | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-copp-class-bpdu | control-plane-policing | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-copp-min-only | control-plane-policing | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-copp-max-only | control-plane-policing | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-copp-dual | control-plane-policing | Typed | [Source](https://www.arista.com/en/um-eos/eos-traffic-management) |
| eos-jump-in-and-next-out | route-map | Typed | [Source](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) |
| eos-aging-scope-discard | bridging-and-fdb | Typed | [Source](https://www.arista.com/en/um-eos/eos-data-transfer) |

## sonic

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| sonic-port-basic | port-admin | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/user-manual/SONiC-User-Manual.md) |
| sonic-vlan-members | vlan-members | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-portchannel-lacp | portchannel-lacp | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-vlan-interface-ipv4 | vlan-interface | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-routed-interface-ipv4 | routed-interface | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-loopback-addresses | loopback | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-portchannel-address | portchannel-l3 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-bgp-neighbor | bgp-neighbor | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_Design_Doc_Unified_FRR_Mgmt_Interface.md) |
| sonic-acl-table-rule | acl-rule | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) |
| sonic-vrf | vrf | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-vlan-subinterface | vlan-subinterface | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-vxlan-tunnel | vxlan-tunnel | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/vxlan/EVPN/EVPN_VXLAN_HLD.md) |
| sonic-macsec-profile | macsec-profile | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md) |
| sonic-static-route | static-route | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-interface-ipv6 | interface-ipv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-vlan-ipv6 | vlan-ipv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-portchannel-l3-v6 | portchannel-ipv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-acl-ipv6 | acl-ipv6 | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) |
| sonic-mirror-session | port-mirroring | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-loopback-v6 | loopback-ipv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-stp-global | spanning-tree | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/user-manual/SONiC-User-Manual.md) |
| sonic-dhcp-relay | dhcpv4-relay | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/yang-models/sonic-dhcpv4-relay.yang) |
| sonic-ntp | ntp | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/user-manual/SONiC-User-Manual.md) |
| sonic-telemetry | telemetry | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/yang-models/sonic-telemetry.yang) |
| sonic-bgp-peer-group | bgp-peer-group | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_Design_Doc_Unified_FRR_Mgmt_Interface.md) |
| sonic-bgp-ipv6-neighbor | bgp-ipv6-neighbor | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_Design_Doc_Unified_FRR_Mgmt_Interface.md) |
| sonic-vxlan-evpn-vlan | vxlan-evpn-vlan | Inspect only | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/vxlan/EVPN/EVPN_VXLAN_HLD.md) |
| sonic-port-breakout-doc-shape | port-breakout | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/dynamic-port-breakout/sonic-dynamic-port-breakout-HLD.md) |
| sonic-qos-queue-map | qos-queue-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| sonic-macsec-port-binding | macsec-port-binding | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md) |
| sonic-prefix-v4-exact | prefix-list | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-prefix-list.yang) |
| sonic-prefix-v4-range | prefix-list | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-prefix-list.yang) |
| sonic-prefix-v6-exact | prefix-list | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-prefix-list.yang) |
| sonic-prefix-v6-range | prefix-list | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-prefix-list.yang) |
| sonic-route-map-local-preference | route-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) |
| sonic-route-map-deny-statement | route-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) |
| sonic-route-map-set-med | route-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) |
| sonic-route-map-set-community | route-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) |
| sonic-acl-standard-subnet-permit | acl-standard | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) |
| sonic-acl-standard-host-deny | acl-standard | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) |
| sonic-acl-extended-tcp-destination-port | acl-extended | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) |
| sonic-acl-extended-udp-range-drop | acl-extended | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/ACL-High-Level-Design.md) |
| sonic-acl-ipv6-source-drop | acl-ipv6 | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/Extend-L3V6ACLs.md) |
| sonic-acl-ipv6-icmpv6-allow | acl-ipv6 | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/acl/Extend-L3V6ACLs.md) |
| sonic-system-domain-resolver | domain-and-resolver | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) |
| sonic-system-syslog | syslog | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-syslog.yang) |
| sonic-system-clock-ntp | clock | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang) |
| sonic-system-banner | banners | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-banner.yang) |
| sonic-system-lldp | lldp | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-lldp.yang) |
| sonic-system-snmp-metadata | snmp | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-snmp.yang) |
| sonic-mgmt-vrf-state | management-vrf | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mgmt_vrf.yang) |
| sonic-aaa-auth-order | aaa-method-lists | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-aaa.yang) |
| sonic-radius-timeout | radius | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-radius.yang) |
| sonic-tacacs-order | tacacs | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-tacacs.yang) |
| sonic-ssh-policy | ssh | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ssh-server.yang) |
| sonic-gnmi-vrf | gnmi-and-openconfig | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-gnmi.yang) |
| sonic-gnmi-save | sonic-persistence | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-gnmi.yang) |
| sonic-rest-client-auth | vendor-apis | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-restapi.yang) |
| sonic-sflow-dual-collectors | sflow | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-sflow.yang) |
| sonic-sflow-port | sflow | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-sflow.yang) |
| sonic-crm-route-limits | counters-and-thresholds | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang) |
| sonic-storm-broadcast | storm-control | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-storm-control.yang) |
| sonic-storm-unknown | storm-control | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-storm-control.yang) |
| sonic-stp-host-guard | stp-edge-protection | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-spanning-tree.yang) |
| sonic-mclag-domain-and-member | multichassis-aggregation | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mclag.yang) |
| sonic-nd-ra-options | neighbor-discovery | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan.yang) |
| sonic-relay6-servers | dhcpv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcpv6-relay.yang) |
| sonic-sag-gateway | anycast-gateway | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-anycast-gateway.yang) |
| sonic-nat-static-destination | nat44 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-nat.yang) |
| sonic-nat-lifetime | nat44 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-nat.yang) |
| sonic-fg-ecmp | ecmp-and-hashing | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-fine-grained-ecmp.yang) |
| sonic-policy-community | community-sets | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-routing-policy-sets.yang) |
| sonic-policy-aspath | as-path-lists | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-routing-policy-sets.yang) |
| sonic-bmp-table-switch | bgp-monitoring | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bmp.yang) |
| sonic-evpn-mh-delay | evpn-multihoming | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-evpn.yang) |
| sonic-srv6-locator | srv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-srv6.yang) |
| sonic-nvgre-vsid | gre-and-ip-tunnels | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-nvgre-tunnel.yang) |
| sonic-warm-restart-timers | failure-and-upgrade-behavior | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang) |
| sonic-vxlan-l3-association | l3vpn | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vxlan.yang) |
| sonic-bgp-instance-id | instance-and-as | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-med-selection | path-selection | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-path-originate | origination | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-timed-neighbor | timers-and-restart | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-family-rr | route-reflection | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-neighbor.yang) |
| sonic-bgp-family-limits | prefix-limits | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-neighbor.yang) |
| sonic-bgp-family-outbound | policy-attachment | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-neighbor.yang) |
| sonic-bgp-family-v6 | address-families | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-neighbor.yang) |
| sonic-more-console-port-serial | console-and-vty | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-console.yang) |
| sonic-more-console-port-log-policy | console-and-vty | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-console.yang) |
| sonic-more-console-switch-management | console-and-vty | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-console.yang) |
| sonic-more-ztp-inband-v4 | zero-touch-provisioning | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ztp.yang) |
| sonic-more-ztp-outofband-v6 | zero-touch-provisioning | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ztp.yang) |
| sonic-more-ztp-profile-default | zero-touch-provisioning | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ztp.yang) |
| sonic-more-dns-nameserver-v4 | domain-and-resolver | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) |
| sonic-more-dns-nameserver-v6 | domain-and-resolver | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) |
| sonic-more-dns-resolver-options | domain-and-resolver | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) |
| sonic-more-dhcp-server-interface-address | dhcp-relay | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server.yang) |
| sonic-more-dhcp-server-vlan-pool | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-more-dhcp-server-range | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-more-dhcp-server-port-ranges | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-more-dhcp-server-option60-match | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-more-dhcp-server-custom-option | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-more-qos-dscp-to-tc | classification | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dscp-tc-map.yang) |
| sonic-more-qos-dscp-default-classes | classification | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dscp-tc-map.yang) |
| sonic-more-qos-dot1p-to-tc | classification | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dot1p-tc-map.yang) |
| sonic-more-qos-tc-to-queue | classification | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-tc-queue-map.yang) |
| sonic-more-qos-tc-to-dscp | marking-and-trust | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-tc-dscp-map.yang) |
| sonic-more-qos-port-marking-map | marking-and-trust | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port-qos-map.yang) |
| sonic-more-qos-port-classifier-map | classification | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port-qos-map.yang) |
| sonic-more-qos-scheduler-meter | shaping-and-scheduling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-scheduler.yang) |
| sonic-more-copp-meter-group | control-plane-policing | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-copp.yang) |
| sonic-more-mac-move-guard-global | port-security | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mac-move-guard.yang) |
| sonic-more-telemetry-tls-file-references | tls-and-trust | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-telemetry.yang) |
| sonic-more-qos-dot1p-port-map | classification | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port-qos-map.yang) |
| sonic-more-qos-portchannel-map | classification | Inspect only | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port-qos-map.yang) |
| sonic-more-qos-packet-meter | shaping-and-scheduling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-scheduler.yang) |
| sonic-more-mac-move-guard-learn-action | port-security | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mac-move-guard.yang) |
| sonic-more-mac-move-guard-disabled | port-security | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mac-move-guard.yang) |
| sonic-more-qos-meter-bytes-egress | shaping-and-scheduling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-scheduler.yang) |
| sonic-more-qos-meter-packets-low-rate | shaping-and-scheduling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-scheduler.yang) |
| sonic-more-qos-meter-packets-high-rate | shaping-and-scheduling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-scheduler.yang) |
| sonic-more-copp-meter-drop-profile | control-plane-policing | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-copp.yang) |
| sonic-more-console-ssh-hardening | ssh | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ssh-server.yang) |
| sonic-bmp-rib-snapshot | bgp-monitoring | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bmp.yang) |
| sonic-clock-ntp-pool | ntp | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang) |
| sonic-local-auth-order | aaa-method-lists | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-aaa.yang) |
| sonic-gnmi-save-disabled | configuration-transactions | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-gnmi.yang) |
| sonic-fdb-sync-fpm | bridging-and-fdb | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-fdb-sync.yang) |
| sonic-erspan-capture | packet-capture | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mirror-session.yang) |
| sonic-fast-linkup-port | link-detection | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-fast-linkup.yang) |
| sonic-static-route-bfd-v4 | bfd | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-route-bfd-v6 | bfd | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-redistribute-static-bgp | redistribution | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-common.yang) |
| sonic-mpls-interface-enable | mpls-forwarding | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-interface.yang) |
| sonic-static-ecmp4 | static-routes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-ecmp6 | static-routes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-floating | static-routes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-vrf-leak | vrf-and-route-leaking | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-vrf6 | static-routes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-explicit-default | static-routes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-sink | static-routes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-svi-bfd | bfd | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-vrf-ecmp | vrf-and-route-leaking | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-static-tagged-uplink | static-routes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang) |
| sonic-frr-router | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-passive-false | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-compatibility | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-throttle | ospf-convergence | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-lsa-timers | ospf-convergence | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-startup-drain | ospf-convergence | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-maintenance | ospf-convergence | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-distances | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-global-distance | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-stub | ospf-areas | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.area.j2) |
| sonic-frr-stub-no-summary | ospf-areas | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.area.j2) |
| sonic-frr-area-filter | ospf-areas | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.area.j2) |
| sonic-frr-network | ospf-areas | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-range-metric | ospf-areas | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.policyrange.j2) |
| sonic-frr-range-hide | ospf-areas | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.policyrange.j2) |
| sonic-frr-passive-loopback | ospf-areas | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-vrf-isolation | ospf-areas | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.comm_list.j2) |
| sonic-frr-link-ptp | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-frr-link-broadcast | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-frr-link-address | ospf-convergence | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-frr-pim-sm | pim | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py) |
| sonic-frr-pim-ecmp | pim | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py) |
| sonic-frr-pim-ssm | pim | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py) |
| sonic-frr-igmp-v2 | igmp-and-mld | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py) |
| sonic-frr-igmp-v3 | igmp-and-mld | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py) |
| sonic-frr-igmp-disable | igmp-and-mld | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py) |
| sonic-acl-portchannel-binding | acl-bindings | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/doc/Configuration.md) |
| sonic-policer-bytes-sr-tcm-profile | policing | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/doc/Configuration.md) |
| sonic-vrrp-ipv4-configdb | fhrp-vrrp | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/vrrp/VRRP_Adaptation_HLD.md) |
| sonic-restconf-listener-port | restconf | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/Management%20Framework.md) |
| sonic-clock-timezone-configdb | clock | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/OpenConfig_System.md) |
| sonic-vrrp-dual-vip-v2 | fhrp-vrrp | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/vrrp/VRRP_Adaptation_HLD.md) |
| sonic-vrrp-dual-vip-v6 | fhrp-vrrp | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/vrrp/VRRP_Adaptation_HLD.md) |
| sonic-vrrp-portchannel-v3 | fhrp-vrrp | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/vrrp/VRRP_Adaptation_HLD.md) |
| sonic-vrrp-ethernet-v6 | fhrp-vrrp | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/vrrp/VRRP_Adaptation_HLD.md) |
| sonic-bgp-af-max-prefix-warning-percent | prefix-limits | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-af-max-prefix-restart-seconds | prefix-limits | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-af-max-prefix-warning-only | prefix-limits | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-af-route-reflector-client-ipv4 | route-reflection | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-af-route-reflector-client-ipv6 | route-reflection | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-nat44-two-protocols | nat44 | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/nat/nat_design_spec.md) |
| sonic-nat44-pool-pat | nat44 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-nat.yang) |
| sonic-nat44-disabled-timeouts | nat44 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-nat.yang) |
| sonic-nat44-twice-id | nat44 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-nat.yang) |
| sonic-bgp-explicit-med-flags | path-selection | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-relay6-interface-id-true | dhcpv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcpv6-relay.yang) |
| sonic-relay6-interface-id-false | dhcpv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcpv6-relay.yang) |
| sonic-pac-db-example | 802-1x-and-mab | Typed | [Source](https://github.com/sonic-net/SONiC/blob/e0636b3e288bbea7d84c264ca0e178d6de445d49/doc/pac/Port%20Access%20Control.md) |
| sonic-pac-db-fields | 802-1x-and-mab | Typed | [Source](https://github.com/sonic-net/SONiC/blob/e0636b3e288bbea7d84c264ca0e178d6de445d49/doc/pac/Port%20Access%20Control.md) |
| sonic-system-syslog-observed-strings | syslog | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-syslog.yang) |
| sonic-system-lldp-observed-strings | lldp | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-lldp.yang) |
| sonic-pac-db-example-strings | 802-1x-and-mab | Typed | [Source](https://github.com/sonic-net/SONiC/blob/e0636b3e288bbea7d84c264ca0e178d6de445d49/doc/pac/Port%20Access%20Control.md) |
| sonic-pac-db-fields-strings | 802-1x-and-mab | Typed | [Source](https://github.com/sonic-net/SONiC/blob/e0636b3e288bbea7d84c264ca0e178d6de445d49/doc/pac/Port%20Access%20Control.md) |
| sonic-ospf-scope-cost-1 | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-ospf-scope-cost-2 | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-ospf-scope-area-1 | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-ospf-scope-area-2 | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-ospf-scope-bfd-1 | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-ospf-scope-bfd-2 | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-ospf-scope-vrf-1 | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-ospf-scope-vrf-2 | ospfv2 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/templates/ospfd/ospfd.conf.db.interface.j2) |
| sonic-flex-buffer-pool-watermark | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-debug-counter | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-eni | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-dash-meter | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-ha-set | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-icmp-session | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-pfcwd | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-pg-drop | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-pg-watermark | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-port | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-port-rates | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-port-buffer-drop | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-port-phy-attr | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-queue | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-queue-watermark | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-rif | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-rif-rates | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-acl | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-flow-cnt-trap | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-flow-cnt-route | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-tunnel | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-wred-ecn-queue | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-wred-ecn-port | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-srv6 | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-switch | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-copp-stats | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-icmp-min | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-icmp-max | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-queue-delay | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-flex-disabled | sonic-counter-polling | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) |
| sonic-wan-routed-physical-31 | ethernet-wan | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-interface.yang) |
| sonic-wan-dot1q-subinterface-31 | ethernet-wan | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/subport/sonic-sub-port-intf-hld.md) |
| sonic-wan-tagged-down | ethernet-wan | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan-sub-interface.yang) |
| sonic-wan-tagged-v6 | ethernet-wan | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan-sub-interface.yang) |
| sonic-wan-tagged-partner | ethernet-wan | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan-sub-interface.yang) |
| sonic-wan-bundle-partner | ethernet-wan | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan-sub-interface.yang) |
| sonic-netberg-mac-acl-source-match | mac-acl | Typed | [Source](https://netbergtw.com/top-support/netberg-sonic/access-control-lists-acls/) |
| sonic-netberg-mac-acl-destination-v6 | mac-acl | Typed | [Source](https://netbergtw.com/top-support/netberg-sonic/access-control-lists-acls/) |
| sonic-vxlan-l2-static | vxlan | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vxlan.yang) |
| sonic-vxlan-l2-pipe | vxlan | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vxlan.yang) |
| sonic-vxlan-l2-uniform | vxlan | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vxlan.yang) |
| sonic-vxlan-nvo | evpn | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vxlan.yang) |
| sonic-vxlan-nvo-pair | evpn | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vxlan.yang) |
| sonic-vxlan-nvo-ipv6 | evpn | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vxlan.yang) |
| sonic-sag-gateway-alternate | anycast-gateway | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-anycast-gateway.yang) |
| sonic-evpn-mh-global-startup-delay | evpn-multihoming | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-evpn.yang) |
| sonic-evpn-mh-global-default-delay | evpn-multihoming | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-evpn.yang) |
| sonic-dhcp4-port-ips | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-dhcp4-port-ranges | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-dhcp4-option60-address | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-dhcp4-and-ranges | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-dhcp4-circuit-range | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-dhcp4-custom-port | dhcp-server | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang) |
| sonic-chassis-thermal-fast | sonic-asic-sensors | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-asic-sensors.yang) |
| sonic-chassis-thermal-slow | sonic-asic-sensors | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-asic-sensors.yang) |
| sonic-chassis-thermal-status | sonic-asic-sensors | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-asic-sensors.yang) |
| sonic-chassis-thermal-interval | sonic-asic-sensors | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-asic-sensors.yang) |
| sonic-chassis-linecards | sonic-chassis-module | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-chassis-module.yang) |
| sonic-chassis-fabric | sonic-chassis-module | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-chassis-module.yang) |
| sonic-chassis-switch-host | sonic-chassis-module | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-chassis-module.yang) |
| sonic-chassis-voq-pair | sonic-system-port | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-port.yang) |
| sonic-chassis-voq-fabric | sonic-system-port | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-port.yang) |
| sonic-mgmt-vrf-global-off | management-vrf-global-off | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mgmt_vrf.yang) |
| sonic-mgmt-ssh-bounded | management-ssh-bounded | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ssh-server.yang) |
| sonic-mgmt-ssh-default-boundary | management-ssh-default-boundary | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ssh-server.yang) |
| sonic-mgmt-gnmi-management | management-gnmi-management | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-gnmi.yang) |
| sonic-mgmt-gnmi-crl | management-gnmi-crl | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-gnmi.yang) |
| sonic-mgmt-gnmi-persist | management-gnmi-persist | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-gnmi.yang) |
| sonic-mgmt-telemetry-vrf | management-telemetry-vrf | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-telemetry.yang) |
| sonic-mgmt-telemetry-certs | management-telemetry-certs | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-telemetry.yang) |
| sonic-mgmt-rest-certs | management-rest-certs | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-restapi.yang) |
| sonic-fg-route-v4-link | fg-route-v4-link | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-fine-grained-ecmp.yang) |
| sonic-fg-nexthop-v6 | fg-nexthop-v6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-fine-grained-ecmp.yang) |
| sonic-fg-prefix-v4-max-next-hops | fg-prefix-v4-max-next-hops | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-fine-grained-ecmp.yang) |
| sonic-fg-prefix-v6-multiple-prefixes | fg-prefix-v6-multiple-prefixes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-fine-grained-ecmp.yang) |
| sonic-vlan-ra-min-interval-explicit-false | vlan-ra-min-interval-explicit-false | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ipv6-nd-common.yang) |
| sonic-vlan-ra-max-interval-o-flag | vlan-ra-max-interval-o-flag | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ipv6-nd-common.yang) |
| sonic-vlan-ra-interval-only | vlan-ra-interval-only | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ipv6-nd-common.yang) |
| sonic-vlan-ra-explicit-o-flag-only | vlan-ra-explicit-o-flag-only | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ipv6-nd-common.yang) |
| sonic-vlan-ra-inside-vrf | vlan-ra-inside-vrf | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan.yang) |
| sonic-bgp-group-member | bgp-group-member | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-peergroup.yang) |
| sonic-bgp-group-families | bgp-group-families | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-peergroup.yang) |
| sonic-bgp-listen-extranet | bgp-listen-extranet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-peergroup.yang) |
| sonic-bgp-peer-v6-source | bgp-peer-v6-source | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-neighbor.yang) |
| sonic-bgp-peer-shutdown | bgp-peer-shutdown | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-peer-bfd | bgp-peer-bfd | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-group-multihop | bgp-group-multihop | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-dual-vrf-peer | bgp-dual-vrf-peer | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-vrf-import-map | bgp-vrf-import-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-family-distance | bgp-family-distance | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-family-multipath | bgp-family-multipath | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-family-apply-map | bgp-family-apply-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-family-prefix-in | bgp-family-prefix-in | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-family-default-map | bgp-family-default-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-family-reflect-self | bgp-family-reflect-self | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-family-explicit-limit | bgp-family-explicit-limit | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-network-policy | bgp-network-policy | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-aggregate-v6 | bgp-aggregate-v6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-copp-group-sr-tcm-valid-cbs-cir | copp-group-sr-tcm-valid-cbs-cir | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-copp.yang) |
| sonic-copp-group-storm-default-omissions | copp-group-storm-default-omissions | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-copp.yang) |
| sonic-crm-route-percentage-thresholds | crm-route-percentage-thresholds | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang) |
| sonic-crm-route-used-counts | crm-route-used-counts | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang) |
| sonic-warm-restart-bgp-min-timer-eoiu-off | warm-restart-bgp-min-timer-eoiu-off | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang) |
| sonic-warm-restart-bgp-max-timer-eoiu-omitted | warm-restart-bgp-max-timer-eoiu-omitted | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang) |
| sonic-ztp-active-dual-stack-inband | ztp-active-dual-stack-inband | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ztp.yang) |
| sonic-ztp-ipv6-explicit-off | ztp-ipv6-explicit-off | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ztp.yang) |
| sonic-srv6-locator-128-bit-length-budget | srv6-locator-128-bit-length-budget | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-srv6.yang) |
| sonic-srv6-locator-default-lengths-omitted | srv6-locator-default-lengths-omitted | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-srv6.yang) |
| sonic-bgp-family-apply-map-sets | bgp-family-apply-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-family-default-map-sets | bgp-family-default-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) |
| sonic-bgp-network-policy-sets | bgp-network-policy | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-vrf-import-map-sets | bgp-vrf-import-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-bgp-aggregate-v6-sets | bgp-aggregate-v6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) |
| sonic-prefix-set-ipv4-neighbor-in | bgp-prefix-set | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-routing-policy-sets.yang) |
| sonic-prefix-set-ipv4-neighbor-out-range | bgp-prefix-set | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-routing-policy-sets.yang) |
| sonic-prefix-set-ipv6-neighbor-in-out | bgp-prefix-set | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-routing-policy-sets.yang) |
| sonic-crm-acl-entry-tcam-thresholds | acl-entry-tcam-thresholds | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang) |
| sonic-crm-ipv4-route-scale-thresholds | ipv4-route-scale-thresholds | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang) |
| sonic-mclag-portchannel-peer-a | mclag-portchannel-peer-a | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mclag.yang) |
| sonic-mclag-portchannel-peer-b | mclag-portchannel-peer-b | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mclag.yang) |
| sonic-macsec-template-window-256 | macsec-policy | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-macsec.yang) |
| sonic-macsec-template-xpn-rekey | macsec-policy | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-macsec.yang) |
| sonic-macsec-template-xpn-fallback | macsec-policy | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-macsec.yang) |
| sonic-macsec-template-integrity-only | macsec-policy | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-macsec.yang) |
| sonic-macsec-template-implicit-defaults | macsec-policy | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-macsec.yang) |
| sonic-crm-ip-forwarding | crm-ip-forwarding | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang) |
| sonic-crm-fdb-acl | crm-fdb-acl | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang) |
| sonic-crm-nat-multicast | crm-nat-multicast | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang) |
| sonic-crm-mpls-srv6 | crm-mpls-srv6 | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang) |
| sonic-warm-teamd-min-timer | boot-and-upgrade | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang) |
| sonic-warm-teamd-max-timer | boot-and-upgrade | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang) |
| sonic-warm-swss-min-timer | boot-and-upgrade | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang) |
| sonic-warm-swss-max-timer | boot-and-upgrade | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang) |
| sonic-warm-teamd-swss-independent-timers | boot-and-upgrade | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang) |
| sonic-warm-bgp-teamd-swss-modules | boot-and-upgrade | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang) |
| sonic-techsupport-global-baseline | event-automation | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-auto_techsupport.yang) |
| sonic-techsupport-global-off-and-cleanup-disabled | event-automation | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-auto_techsupport.yang) |
| sonic-techsupport-global-precise-decimal-spelling | event-automation | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-auto_techsupport.yang) |
| sonic-techsupport-global-iso-since | event-automation | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-auto_techsupport.yang) |
| sonic-techsupport-feature-disabled-swss | event-automation | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/auto-techsupport/auto_techsupport_and_coredump_mgmt.md) |
| sonic-techsupport-feature-enabled-bgp | event-automation | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/auto-techsupport/auto_techsupport_and_coredump_mgmt.md) |
| sonic-techsupport-feature-memory-disabled-zero | event-automation | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-auto_techsupport.yang) |
| sonic-techsupport-feature-mixed-overrides | event-automation | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/auto-techsupport/auto_techsupport_and_coredump_mgmt.md) |
| sonic-passwh-baseline | local-users-rbac | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang) |
| sonic-passwh-expiration-disabled | local-users-rbac | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang) |
| sonic-passwh-minimal-length | local-users-rbac | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang) |
| sonic-passwh-max-length | local-users-rbac | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang) |
| sonic-passwh-history-min | local-users-rbac | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang) |
| sonic-passwh-history-max | local-users-rbac | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang) |
| sonic-passwh-complexity-selective | local-users-rbac | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang) |
| sonic-passwh-disabled | local-users-rbac | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang) |
| sonic-passwh-expiration-max | local-users-rbac | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-passwh.yang) |
| sonic-mux-heartbeat-dual | active-probes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-linkmgr.yang) |
| sonic-mux-heartbeat-asymmetric | active-probes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-linkmgr.yang) |
| sonic-mux-tor-source | active-probes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-linkmgr.yang) |
| sonic-mux-vlan-source | active-probes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-linkmgr.yang) |
| sonic-mux-loss-reporting | active-probes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-linkmgr.yang) |
| sonic-mux-active-standby | active-probes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-cable.yang) |
| sonic-mux-active-active | active-probes | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/dualtor/active_active_hld.md) |
| sonic-mux-hardware-prober | active-probes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-cable.yang) |
| sonic-mux-pair-manual | active-probes | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-cable.yang) |
| sonic-mux-ports | active-probes | Typed | [Source](https://github.com/sonic-net/SONiC/blob/master/doc/dualtor/dualtor_active_standby_hld.md) |
| sonic-dns-options-low | domain-and-resolver | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) |
| sonic-dns-options-high | domain-and-resolver | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) |
| sonic-dns-options-ordered-search | domain-and-resolver | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) |
| sonic-dns-options-singleton-list | domain-and-resolver | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) |
| sonic-ntp-association-named | ntp | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang) |
| sonic-ntp-association-pool | ntp | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang) |
| sonic-ntp-association-mixed | ntp | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang) |
| sonic-ntp-association-omitted | ntp | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang) |
| sonic-route-map-actions-metric-min | route-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) |
| sonic-route-map-actions-metric-max | route-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) |
| sonic-route-map-actions-inline | route-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) |
| sonic-route-map-actions-combined | route-map | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) |
| sonic-pfcwd-min-drop | lossless-ethernet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) |
| sonic-pfcwd-max-forward | lossless-ethernet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) |
| sonic-pfcwd-alert-history | lossless-ethernet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) |
| sonic-pfcwd-history-off | lossless-ethernet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) |
| sonic-pfcwd-poll-min | lossless-ethernet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) |
| sonic-pfcwd-poll-max | lossless-ethernet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) |
| sonic-pfcwd-mixed | lossless-ethernet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) |
| sonic-pfcwd-port | lossless-ethernet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) |
| sonic-pfcwd-priorities | lossless-ethernet | Typed | [Source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) |

## vyos

| Case | Topic | Typed coverage | Reference |
|---|---|---|---|
| vyos-ethernet-ipv4 | ethernet-ipv4 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-vlan-subinterface | vlan-subinterface | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/) |
| vyos-bond-lacp | bond-lacp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/) |
| vyos-bridge-vlan-aware | bridge-vlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/) |
| vyos-vrf-interface | vrf-interface | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/vrf/) |
| vyos-static-route | static-route | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/static.html) |
| vyos-ospf | ospf | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-bgp-ipv4 | bgp-ipv4 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-policy | bgp-policy | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-firewall-input | firewall-input | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/) |
| vyos-source-nat | source-nat | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html) |
| vyos-dhcp-server | dhcp-server | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html) |
| vyos-macsec-mka | macsec-mka | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html) |
| vyos-macsec-static-sak | macsec-static-sak | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html) |
| vyos-ospfv3 | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/vrf/) |
| vyos-isis | isis | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/isis.html) |
| vyos-bfd | bfd | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bfd.html) |
| vyos-vrrp | vrrp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/highavailability/index.html) |
| vyos-vxlan | vxlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/vxlan.html) |
| vyos-wireguard | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-dhcp-relay | dhcp-relay | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html) |
| vyos-dhcpv6-relay | dhcpv6-relay | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html) |
| vyos-dns-forwarding | dns-forwarding | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dns.html) |
| vyos-ntp | ntp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/ntp.html) |
| vyos-snmp | snmp | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/service/snmp.html) |
| vyos-lldp | lldp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/lldp.html) |
| vyos-syslog | syslog | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/syslog.html) |
| vyos-policy-route | policy-routing | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/policy/route.html) |
| vyos-bridge-vlan-tagged | bridge-vlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-macsec-mka-replay-window | macsec-mka-replay-window | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html) |
| vyos-prefix-v4-exact | prefix-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/prefix-list.html) |
| vyos-prefix-v4-range | prefix-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/prefix-list.html) |
| vyos-prefix-v6-exact | prefix-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/prefix-list.html) |
| vyos-prefix-v6-range | prefix-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/prefix-list.html) |
| vyos-v4-local-preference | route-map | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/policy/route-map.html) |
| vyos-v6-add-community | route-map | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/policy/route-map.html) |
| vyos-explicit-deny-sequence | route-map | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/policy/route-map.html) |
| vyos-on-match-next-extension | route-map | Inspect only | [Source](https://docs.vyos.io/en/1.6/configuration/policy/route-map.html) |
| vyos-acl-standard-subnet-permit | acl-standard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-acl-standard-host-deny | acl-standard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-acl-extended-tcp-https | acl-extended | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-acl-extended-icmp-filter | acl-extended | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-acl-extended-tcp-syn-match | acl-extended | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-acl-ipv6-source-prefix-drop | acl-ipv6 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) |
| vyos-acl-ipv6-icmpv6-nd | acl-ipv6 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) |
| vyos-system-domain-resolver | domain-and-resolver | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/system/name-server.html) |
| vyos-system-clock-ntp | clock | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/service/ntp.html) |
| vyos-system-syslog | syslog | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/system/syslog.html) |
| vyos-system-banner | banners | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/system/login.html) |
| vyos-system-lldp | lldp | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/service/lldp.html) |
| vyos-system-ssh | ssh | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/service/ssh.html) |
| vyos-system-snmp-metadata | snmp | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/service/snmp.html) |
| vyos-vrrp-tracked-delayed-preempt | fhrp-vrrp | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/highavailability/) |
| vyos-vrrp-unicast-peers | fhrp-vrrp | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/highavailability/) |
| vyos-bgp-instance-private-as | instance-and-as | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-peer-group-ebgp | templates | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-ipv4-ipv6-unicast | address-families | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-ebgp-ttl-security | session-protection | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-neighbor-timers | timers-and-restart | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-prefix-policy-attachment | policy-attachment | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-inbound-prefix-limit | prefix-limits | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-ebgp-multipath | path-selection | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-route-reflector-client | route-reflection | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-rpki-cache | rpki | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/rpki.html) |
| vyos-bgp-bmp-monitor-target | bgp-monitoring | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-graceful-restart-stale-path | timers-and-restart | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-l3vpn-route-target | l3vpn | Typed | [Source](https://docs.vyos.io/en/rolling/configexamples/l3vpn-hub-and-spoke.html) |
| vyos-bgp-evpn-headend-replication | evpn | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-rip-network-auth-and-timers | rip-and-ripng | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html) |
| vyos-ospf-area-network | ospf-areas | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-pim-rp-groups | pim | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/pim.html) |
| vyos-pim-igmp-ssm-joins | igmp-and-mld | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/pim.html) |
| vyos-pim-igmp-query-settings | igmp-and-mld | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/pim.html) |
| vyos-pim-ecmp-rebalance | pim | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/pim.html) |
| vyos-igmp-proxy-upstream-downstream | igmp-and-mld | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/igmp-proxy.html) |
| vyos-pim6-mld-listener | igmp-and-mld | Inspect only | [Source](https://docs.vyos.io/en/latest/configuration/protocols/pim6.html) |
| vyos-mpls-forwarding-ttl-profile | mpls-forwarding | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/mpls.html) |
| vyos-mpls-ldp-router-and-interface | ldp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/mpls.html) |
| vyos-mpls-ldp-targeted-peer | ldp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/mpls.html) |
| vyos-sr-mpls-isis-label-block | sr-mpls | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-te-segment-list | sr-policy-and-pcep | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-srv6-static-segment-route | srv6 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/static.html) |
| vyos-evpn-bgp-vni-route-target | evpn | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-ipsec-route-based-peer | ipsec-and-ike | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/vpn/ipsec/site2site_ipsec.html) |
| vyos-ipsec-policy-tunnel-description | ipsec-and-ike | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/vpn/ipsec/site2site_ipsec.html) |
| vyos-openvpn-client-udp | openvpn-and-sstp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn.html) |
| vyos-openvpn-server-tun-pool | openvpn-and-sstp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn.html) |
| vyos-dns-forwarding-restricted | dns-proxy-and-forwarding | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dns.html) |
| vyos-dhcp-server-small-scope | dhcp-server | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html) |
| vyos-ssh-limited-listener | ssh | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/ssh.html) |
| vyos-qos-cake-fq-policy | shaping-and-scheduling | Inspect only | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-qos-fair-queue-policy | shaping-and-scheduling | Inspect only | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-netflow-exporter | netflow-and-ipfix | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/flow-accounting.html) |
| vyos-tftp-readonly-root | file-services | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/tftp-server.html) |
| vyos-loopback-management-address | loopback | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/loopback.html) |
| vyos-pim6-static-rp-groups | pim | Typed | [Source](https://docs.vyos.io/en/latest/configuration/protocols/pim6.html) |
| vyos-multicast-static-rpf-next-hop | pim | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/multicast.html) |
| vyos-bridge-igmp-snooping | snooping | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-more-console-serial | console-and-vty | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/console.html) |
| vyos-more-operator-group | local-users-and-rbac | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/login.html) |
| vyos-more-rest-api-strict | vendor-apis | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/https.html) |
| vyos-more-network-event-link | event-automation | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/service_monitoring_network_event.xml.in) |
| vyos-more-flow-export-version | netflow-and-ipfix | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/flow-accounting.html) |
| vyos-more-link-detect-disable | link-detection | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-more-routed-ethernet-mtu | routed-ethernet | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-more-qinq-vif-s | qinq-and-evc | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-more-bond-active-backup | port-aggregation | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bonding.html) |
| vyos-more-bridge-native-vlan | trunk-vlans | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-more-bridge-root-guard | stp-edge-protection | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-more-bridge-isolated-member | bridging-and-fdb | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-more-bridge-vlan-svi | svi-and-irb | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-more-ipv6-source-validation | reverse-path-validation | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-more-nat64-source-prefix | nat64-and-nptv6 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/nat/nat64.html) |
| vyos-more-source-pool | nat44 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html) |
| vyos-more-icmp-input-rate | icmp-and-path-discovery | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-more-static-ecmp | ecmp-and-hashing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/static.html) |
| vyos-more-ospf-interface-timers | ospf-convergence | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-more-ospfv3-area-range | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-more-ospf-redistribute-static | redistribution | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-more-isis-fast-reroute | igp-fast-reroute | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/isis.html) |
| vyos-more-bgp-community-list | community-sets | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-more-bgp-as-path-filter | as-path-lists | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-more-geneve-basic | geneve-and-gretap | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/geneve.html) |
| vyos-more-gre-keyed | gre-and-ip-tunnels | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) |
| vyos-more-bridge-mac-filter | mac-acls | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/bridge.html) |
| vyos-more-control-plane-limit | control-plane-policing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-more-webproxy-safe-domain | threat-and-content-policy | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/service/webproxy.html) |
| vyos-more-ssh-listen-port | ssh | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/ssh.html) |
| vyos-more-qos-priority-match | classification | Inspect only | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-more-qos-mark-dscp | marking-and-trust | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-more-qos-limiter | policing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/trafficpolicy/) |
| vyos-more-neighbor-discovery-ra | neighbor-discovery | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-more-config-archive-revisions | configuration-transactions | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/) |
| vyos-more-nat-subscriber-limit | carrier-grade-nat | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/nat/cgnat.html) |
| vyos-more-ip-no-forwarding | global-ipv4-routing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/ip.html) |
| vyos-more-ipv6-no-forwarding | global-ipv6-unicast-routing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/ipv6.html) |
| vyos-more-vrf-admin-ssh | management-vrf | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/vrf/) |
| vyos-more-remote-pool | remote-access | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/vpn/l2tp.html) |
| vyos-more-node-exporter | telemetry | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) |
| vyos-more-icmp-module | active-probes | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) |
| vyos-more-timer-entry | event-automation | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/system/task-scheduler.html) |
| vyos-phase3-vlan-aware-bridge-trunk | vlan-database | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-phase3-vlan-aware-bridge-qinq | qinq-and-evc | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-phase3-access-port-native-vlan | access-vlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-phase3-access-port-tagged-vif | access-vlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-phase3-stp-basic-bridge | stp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-phase3-stp-timers | stp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) |
| vyos-phase3-radius-server-transport | radius | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/login.html) |
| vyos-phase3-span-ingress-mirror | span-and-erspan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-phase3-span-egress-mirror | span-and-erspan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-phase3-ethernet-speed-duplex | optics-and-phy | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-phase3-eapol-certificate-references | 802-1x-and-mab | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-phase3-bgp-flowspec-family | flowspec | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-phase3-bgp-link-state-family | link-state | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-phase3-dmvpn-nhrp-hub | dmvpn-and-nhrp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/vpn/dmvpn.html) |
| vyos-phase3-dmvpn-nhrp-spoke | dmvpn-and-nhrp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/vpn/dmvpn.html) |
| vyos-phase3-ipv4-base-chain-acl | acl-bindings | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-phase3-ipv6-base-chain-acl | acl-bindings | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) |
| vyos-phase3-prometheus-host-counters | counters-and-thresholds | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) |
| vyos-bmp-ipv4-unicast-post-policy | bgp-monitoring | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bmp-ipv4-unicast-local-rib | bgp-monitoring | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bmp-ipv6-unicast-pre-policy | bgp-monitoring | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bmp-ipv6-unicast-post-policy | bgp-monitoring | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bmp-ipv6-unicast-local-rib | bgp-monitoring | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-sflow-dual-stack-export | sflow | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/sflow.html) |
| vyos-sflow-ingress-egress-drop-monitor | sflow | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/sflow.html) |
| vyos-anycast-gateway-pseudo-ethernet | anycast-gateway | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/pseudo-ethernet.html) |
| vyos-evpn-multihoming-uplink-tracking | evpn-multihoming | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-config-tree-retain-commit-history | vyos-configuration-tree | Typed | [Source](https://docs.vyos.io/en/rolling/cli.html) |
| vyos-resource-conntrack-capacity | device-resource-behavior | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/conntrack.html) |
| vyos-macsec-software-traffic | macsec-forwarding | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html) |
| vyos-tacacs-disabled-server-endpoint | tacacs | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/login.html) |
| vyos-tls-syslog-name-validation | tls-and-trust | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/syslog.html) |
| vyos-ipv6-ra-zero-router-lifetime | ipv6-first-hop-security | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/router-advert.html) |
| vyos-container-log-policy-placeholder | application-hosting | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/container/index.html) |
| vyos-bgp-max-prefix-ipv4 | prefix-limits | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-max-prefix-ipv6 | prefix-limits | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-rr-ipv4-client | route-reflection | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-rr-ipv6-client | route-reflection | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-nat44-dnat-tcp | nat44 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html) |
| vyos-nat44-snat-pinned-host | nat44 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html) |
| vyos-nat44-paired-loopback | nat44 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html) |
| vyos-operator-show-membership | local-users-and-rbac | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in) |
| vyos-bgp-dual-stack-multipath | path-selection | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-relay6-hops | dhcpv6 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html) |
| vyos-relay6-id | dhcpv6 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html) |
| vyos-aaa-radius-server-failover-local-fallback | aaa-method-lists | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/login.html) |
| vyos-aaa-tacacs-optional-reject-fallback | aaa-method-lists | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in) |
| vyos-update-check-rolling-url | boot-and-upgrade | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/updates.html) |
| vyos-aaa-tacacs-mandatory-reject | aaa-method-lists | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in) |
| vyos-mld-v2-timer | igmp-and-mld | Typed | [Source](https://docs.vyos.io/en/latest/configuration/protocols/pim6.html) |
| vyos-mld-interval-count | igmp-and-mld | Typed | [Source](https://docs.vyos.io/en/latest/configuration/protocols/pim6.html) |
| vyos-mld-join-multiple-sources | igmp-and-mld | Typed | [Source](https://docs.vyos.io/en/latest/configuration/protocols/pim6.html) |
| vyos-pim6-interface-priority | pim | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/protocols_pim6.xml.in) |
| vyos-pim-interface-source | pim | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/protocols_pim.xml.in) |
| vyos-pim-level-timers | pim | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/protocols_pim.xml.in) |
| vyos-pim6-level-timers | pim | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/protocols_pim6.xml.in) |
| vyos-cdp-legacy-protocol-global | cdp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/lldp.html) |
| vyos-cdp-legacy-interface | cdp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/lldp.html) |
| vyos-private-vlan-local-proxy-arp | private-vlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-private-vlan-local-proxy-arp-vif | private-vlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-wan-routed-physical-31 | ethernet-wan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-wan-dot1q-vif-31 | ethernet-wan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-remote-access-ikev2-x509-ethernet | remote-access | Inspect only | [Source](https://docs.vyos.io/en/rolling/configuration/vpn/ipsec/remoteaccess_ipsec.html) |
| vyos-recovery-reload | failure-and-upgrade-behavior | Typed | [Source](https://docs.vyos.io/en/rolling/cli.html) |
| vyos-recovery-reboot | failure-and-upgrade-behavior | Typed | [Source](https://docs.vyos.io/en/rolling/cli.html) |
| vyos-recovery-software-watchdog | failure-and-upgrade-behavior | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/watchdog.html) |
| vyos-policy-route-ipv4-1 | policy-routing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/route.html) |
| vyos-policy-route-ipv4-200 | policy-routing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/route.html) |
| vyos-policy-route-ipv4-main | policy-routing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/route.html) |
| vyos-policy-route-ipv6-1 | policy-routing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/route.html) |
| vyos-policy-route-ipv6-200 | policy-routing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/route.html) |
| vyos-policy-route-ipv6-main | policy-routing | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/policy/route.html) |
| vyos-vxlan-svd-evpn-vni | vxlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/vxlan.html) |
| vyos-vxlan-unicast-dual-stack-address | vxlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/vxlan.html) |
| vyos-vxlan-multicast-group | vxlan | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/vxlan.html) |
| vyos-evpn-vni-route-targets | evpn | Typed | [Source](https://docs.vyos.io/en/rolling/configexamples/autotest/L3VPN_EVPN/L3VPN_EVPN.html) |
| vyos-evpn-head-end-replication | evpn | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-evpn-ethernet-uplink | evpn-multihoming | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-rpki-local-cache | rpki | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/rpki.html) |
| vyos-rpki-local-and-secondary-cache | rpki | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/rpki.html) |
| vyos-dhcp4-two-ranges-and-exclusion | dhcp-server | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html) |
| vyos-dhcp4-lease-dns-domain-options | dhcp-server | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html) |
| vyos-dhcp4-static-mapping | dhcp-server | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html) |
| vyos-dhcp4-authoritative-separate-network | dhcp-server | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html) |
| vyos-partner-ospf-static | redistribution | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-partner-ospf-connected | redistribution | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-ospf-timers-ethernet-pair | ospf-convergence | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-ipsec-group-only-ikev2 | ipsec-and-ike | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/vpn/ipsec/site2site_ipsec.html) |
| vyos-bgp-policy-ipv4-prefix-import | bgp-prefix-policy-import | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-policy-ipv4-route-export | bgp-route-policy-export | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-policy-ipv6-prefix-import | bgp-prefix-policy-import | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-policy-ipv6-route-export | bgp-route-policy-export | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-policy-ebgp-ttl-hop-one | bgp-ttl-security | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-policy-graceful-restart-ipv6-peer | bgp-graceful-restart | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-policy-dualstack-same-neighbor-directions | bgp-dualstack-policy-directions | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-bgp-policy-mixed-same-af-import | bgp-mixed-policy-attachment | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-firewall-v4-mark-udp | firewall-dscp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-firewall-v4-mark-tcp | firewall-dscp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-firewall-v4-mark-zero | firewall-dscp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) |
| vyos-firewall-v6-mark-udp | firewall-dscp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) |
| vyos-firewall-v6-mark-tcp | firewall-dscp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) |
| vyos-firewall-v6-mark-zero | firewall-dscp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) |
| vyos-qinq-multi-service-dual-stack | qinq-and-evc | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-qinq-vif-s-vif-c-boundary | qinq-and-evc | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-qinq-dual-stack-ethernet-handoff | qinq-and-evc | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-qinq-customer-client-ipv4 | qinq-and-evc | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-qinq-customer-client-ipv6 | qinq-and-evc | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-qinq-customer-client-dual | qinq-and-evc | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-qinq-customer-client-mixed | qinq-and-evc | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-qos-priority-queue-dscp-ef | classification | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/trafficpolicy/index.html) |
| vyos-qos-four-policy-interfaces | shaping-and-scheduling | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-qos-cake-single-attachment | shaping-and-scheduling | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-qos-fair-single-attachment | shaping-and-scheduling | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-qos-priority-single-attachment | classification | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-qos-limiter-single-attachment | policing | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-qos-fair-limits | shaping-and-scheduling | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-qos-cake-percentage | shaping-and-scheduling | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-qos-limiter-dscp | policing | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/qos.xml.in) |
| vyos-sr-isissrgb-basic | sr-mpls | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-isissrgb-low-range | sr-mpls | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-isis-srlb-separated | sr-mpls | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-isis-prefix-index-null | sr-mpls | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-isis-prefix-absolute-no-php | sr-mpls | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-te-label-list | sr-te-segment-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-te-single-label-list | sr-te-segment-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-te-adjacency-v4 | sr-te-segment-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-te-adjacency-v6 | sr-te-segment-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-te-prefix-v4-spf | sr-te-segment-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-sr-te-prefix-v6-strict | sr-te-segment-list | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-srv6-static-next-hop | srv6 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/static.html) |
| vyos-srv6-static-interface | srv6 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/static.html) |
| vyos-isis-tilfa-level1-link | igp-fast-reroute | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/isis.html) |
| vyos-isis-tilfa-level2-node | igp-fast-reroute | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/isis.html) |
| vyos-isis-tilfa-level2-fallback | igp-fast-reroute | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/isis.html) |
| vyos-ls-collector-v6 | link-state | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/bgp/neighbor-afi-link-state.xml.i) |
| vyos-ls-dual-collector | link-state | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/bgp/neighbor-afi-link-state.xml.i) |
| vyos-ls-source | link-state | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/isis/protocol-common-config.xml.i#L52-L64) |
| vyos-ls-isis-to-bgp | link-state | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/isis/protocol-common-config.xml.i#L52-L64) |
| vyos-sr-passive-ethernet-prefix | sr-mpls | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html) |
| vyos-rings-virtio-128 | buffers-and-wred | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-ring-rx-only | buffers-and-wred | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-ring-tx-only | buffers-and-wred | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-ring-asymmetric | buffers-and-wred | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-ring-high-capacity | buffers-and-wred | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-vrrp-ethernet-enabled | fhrp-vrrp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/highavailability/) |
| vyos-vrrp-ethernet-disabled | fhrp-vrrp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/highavailability/) |
| vyos-dmvpn-nhrp-spoke | dmvpn-and-nhrp | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/vpn/dmvpn.html) |
| vyos-dmvpn-mgre-hub-ethernet | dmvpn-and-nhrp | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/vpn/dmvpn.html) |
| vyos-dmvpn-mgre-spoke-static-nhs | dmvpn-and-nhrp | Typed | [Source](https://docs.vyos.io/en/1.5/configuration/vpn/dmvpn.html) |
| vyos-flowspec-af-typed | flowspec | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) |
| vyos-geneve-ipv4-bridge | geneve-ipv4-bridge | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/geneve.html) |
| vyos-geneve-ipv6-underlay-dual-stack | geneve-ipv6-underlay-dual-stack | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/geneve.html) |
| vyos-geneve-vni-low-boundary | geneve-vni-boundary | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/geneve.html) |
| vyos-geneve-vni-high-boundary | geneve-vni-boundary | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/vni.xml.i) |
| vyos-geneve-custom-port-mtu | geneve-custom-port-mtu | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/geneve.html) |
| vyos-geneve-explicit-unicast-mac | geneve-mac | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_geneve.xml.in) |
| vyos-geneve-admin-disabled | geneve-disable | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/geneve.html) |
| vyos-geneve-vrf-address | geneve-vrf | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/geneve.html) |
| vyos-geneve-bridge-vrf-disable | geneve-bridge-vrf-disable | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/geneve.html) |
| vyos-gretap-ipv4-bridge | gretap-ipv4-bridge | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) |
| vyos-ip6gretap-ipv6-bridge | ip6gretap-ipv6-bridge | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) |
| vyos-gretap-l2-address-and-mtu | gretap-address-mtu | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) |
| vyos-ip6gretap-dual-stack-inner-addresses | ip6gretap-dual-stack-address | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) |
| vyos-ip6gretap-vrf-disable | ip6gretap-vrf-disable | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) |
| vyos-gretap-explicit-mtu-bridge | gretap-explicit-mtu-bridge | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) |
| vyos-geneve-vni-zero | geneve-vni-boundary | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/vni.xml.i) |
| vyos-ospfv3-ethernet-p2p-tuned | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-ospfv3-ethernet-broadcast-dr | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-ospfv3-ethernet-broadcast-no-dr | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-ospfv3-ethernet-passive-prefix | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-ospfv3-ethernet-custom-instance-mtu | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-ospfv3-loopback-passive | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) |
| vyos-ospfv3-bfd-profile | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html#ospfv3-ipv6) |
| vyos-ospfv3-mtu-ignore | ospfv3 | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html#ospfv3-ipv6) |
| vyos-tftp-vrf-ipv6-port | file-services | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/tftp-server.html) |
| vyos-aaa-radius-server-disabled-retained | radius | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/login.html) |
| vyos-aaa-radius-source-timeout | radius | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/login.html) |
| vyos-aaa-tacacs-source-timeout-mandatory | tacacs | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in) |
| vyos-aaa-tacacs-implicit-optional-security-mode | tacacs | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in) |
| vyos-aaa-tacacs-active-disabled | tacacs | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/system_login.py#L160-L221) |
| vyos-aaa-tacacs-vrf | tacacs | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in) |
| vyos-aaa-radius-dual-source-priority | radius | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/radius-server-ipv4-ipv6.xml.i) |
| vyos-aaa-radius-time-budget | radius | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/system_login.py#L160-L221) |
| vyos-aaa-radius-vrf | radius | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in) |
| vyos-monitoring-host-loopback-link | counters-and-thresholds | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) |
| vyos-monitoring-host-textfile | counters-and-thresholds | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) |
| vyos-monitoring-frr-peers | counters-and-thresholds | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) |
| vyos-monitoring-frr-routing | counters-and-thresholds | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) |
| vyos-monitoring-events | event-automation | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/service_monitoring_network_event.xml.in) |
| vyos-monitoring-tenant | telemetry | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) |
| vyos-monitoring-vpp-stats | vyos-vpp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) |
| vyos-conntrack-sizing-limits | device-resource-behavior | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/conntrack.html) |
| vyos-conntrack-sizing-hash-only | device-resource-behavior | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/conntrack.html) |
| vyos-conntrack-sizing-expected | device-resource-behavior | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/conntrack.html) |
| vyos-conntrack-sizing-table-only | device-resource-behavior | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/conntrack.html) |
| vyos-eapol-ca-client-pki-references | 802-1x-and-mab | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/interfaces/ethernet.html) |
| vyos-eapol-intermediate-ca-reference | 802-1x-and-mab | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/interfaces/ethernet.html) |
| vyos-eapol-client-certificate-reference | 802-1x-and-mab | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/interfaces/ethernet.html) |
| vyos-eapol-independent-ethernet-ports | 802-1x-and-mab | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/interfaces/ethernet.html) |
| vyos-eapol-multiple-ca-chain-references | 802-1x-and-mab | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/interfaces/ethernet.html) |
| vyos-eapol-separate-ca-and-client-names | 802-1x-and-mab | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/interfaces/ethernet.html) |
| vyos-eapol-mac-identity-default | 802-1x-and-mab | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/interfaces/ethernet.html) |
| vyos-offload-virtio-lab | nic-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-offload-receive-gro | nic-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-offload-tx-fallback | nic-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-offload-software-tx | nic-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-offload-receive-checksum | nic-offload | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_ethernet.xml.in) |
| vyos-offload-flow-steering | nic-offload | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_ethernet.xml.in) |
| vyos-offload-large-receive-endpoint | nic-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) |
| vyos-offload-independent-ports | nic-offload | Typed | [Source](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_ethernet.xml.in) |
| vyos-flowtable-default | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-description | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-tagged | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-global | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-bond | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-hardware-pair | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-ipv4-tcp | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-ipv4-udp | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-ipv6-tcp | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-ipv6-udp | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-tunnel | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-flowtable-wireguard | hardware-flow-offload | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) |
| vyos-wireguard-v4-fixed-east | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-v6-fixed-east | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-v4-roaming-east | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-v4-fixed-west | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-v6-fixed-west | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-v4-roaming-west | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-dual-stack-dns | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-hub-spokes | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-default-route | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-staged-vrf | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-wireguard-staged-minimal | wireguard | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) |
| vyos-ntp-ptp-basic-upstream | ntp-over-ptp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/ntp.html) |
| vyos-ntp-ptp-custom-port | ntp-over-ptp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/ntp.html) |
| vyos-ntp-ptp-preferred-upstream | ntp-over-ptp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/ntp.html) |
| vyos-ntp-mixed-transport-peers | ntp-over-ptp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/ntp.html) |
| vyos-ntp-ptp-server-listen-transport | ntp-over-ptp | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/service/ntp.html) |
| vyos-openvpn-s2s-tls | openvpn-and-sstp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn-examples.html) |
| vyos-openvpn-server-pool | openvpn-and-sstp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn.html) |
| vyos-openvpn-client-negotiation | openvpn-and-sstp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn.html) |
| vyos-openvpn-tls-ca-references | openvpn-and-sstp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn.html) |
| vyos-openvpn-keepalive-mtu | openvpn-and-sstp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn.html) |
| vyos-openvpn-fingerprint-tls-auth-ref | openvpn-and-sstp | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn-examples.html) |
| vyos-update-check | boot-and-upgrade | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/updates.html) |
| vyos-update-url-only | boot-and-upgrade | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/updates.html) |
| vyos-update-url-port | boot-and-upgrade | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/updates.html) |
| vyos-update-lab | boot-and-upgrade | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/system/updates.html) |
| vyos-https-api-rest | vendor-apis | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/https.html) |
| vyos-https-api-parent-and-strict | vendor-apis | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/service/https.html) |
| vyos-container-log-journal | application-hosting | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/container/index.html) |
| vyos-container-log-file | application-hosting | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/container/index.html) |
| vyos-container-log-mixed | application-hosting | Typed | [Source](https://docs.vyos.io/en/rolling/configuration/container/index.html) |
| vyos-policy-step-next | route-map | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/policy/route-map.html) |
| vyos-policy-step-goto | route-map | Typed | [Source](https://docs.vyos.io/en/1.6/configuration/policy/route-map.html) |

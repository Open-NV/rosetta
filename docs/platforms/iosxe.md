# Cisco IOS XE (autonomous)

## Scope and release boundaries

Autonomous IOS XE examples use router and Catalyst switch configuration. Hardware families have different forwarding silicon and feature and licensing matrices. Each fixture identifies its intended scope.

## Lab constraints

Catalyst 8000V provides a virtual router on supported x86 hypervisors and clouds for routed IOS XE configuration, including routing, ACL, NAT and virtual interfaces within image limits. Catalyst access-switch ASIC behavior, physical optics, throughput and hardware-bound features need the matching physical platform. Check the release notes, license tier and Feature Navigator.

## Documented syntax variations

IOS XE retains IOS-like configuration modes. Platform families expose different commands and limits. Catalyst switch VLAN/SVI and router subinterfaces use different configuration patterns. Interface characteristics, routing features and hardware capabilities depend on model and release.

[UTD traffic redirection](../iosxe-utd-service.md) covers inspection on routed Ethernet ports, the sensor handoff and engine failure settings. Check the actual service image separately from the router software.

## Cisco source references

- [IOS XE interface characteristics](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/infra/interface-characteristics/interface-characteristics-configuration-guide.html)
- [IOS XE EtherChannel guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/etherchannel/etherchannel-configuration-guide/m_ethernetchannel.html)
- [Catalyst 8000V virtual router overview](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/cisco-catalyst-8000v-virtual-routers/introduction.html)
- [Catalyst 8000V installation limitations](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/installation-overview/overview-of-c8000v-installation.html)


## Additional Cisco references

- [Catalyst 9300 endpoint admission control](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112)
- [IOS XE Flexible NetFlow guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html)
- [IOS XE DHCP snooping guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/sec-crypto/fhs-sisf/fhs-and-sisf-configuration-guide/dhcp-snooping.html)
- [IOS XE SNMP guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/mgmt/management-configuration-guide/snmp-configuration.html)

## Fixture coverage

The matching `fixtures/research/iosxe.json` file contains original, synthetic CLI fragments. Values use documentation/example ranges, key and community fields use explicit lab placeholders. Every record states its scope and dependencies.

## Physical MACsec cross-check

The [Cisco Community Catalyst 9200 example](https://community.cisco.com/t5/networking-knowledge-base/configuring-macsec-switch-to-switch-with-pre-shared-key/tac-p/5257540) uses IOS XE 17.3(1) at both ends. Compare its network-link activation, MKA policy and pre-shared key-chain references with `iosxe-macsec-physical-link`. The [Catalyst 9500 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) targets a different switch family and release. Neither reference qualifies every port. Use a pair of supported physical ports, matching disposable lab key material supplied outside the fixture, and verify secured sessions plus encrypted counters on both ends. An interface reference round trip alone provides no packet protection evidence.

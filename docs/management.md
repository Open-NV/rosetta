# Management services

The [system configuration tree](../opennv_rosetta/yang/opennv-rosetta.yang) represents explicit settings. The [fixture inventory](../inventory/coverage.md) gives selected device syntax, source guides and assumptions. The [service tests](../tests/opennv/test_management.py) cover resolver order, scoped log servers, invalid ranges, banner boundaries and platform differences.

- Resolver addresses preserve input order. The device domain, the search list and a VRF-specific EOS resolver priority are distinct. A renderer must preserve VRF scope or fail.
- NTP supports selected prefer, version, source-interface, VRF and administrative-state options. Managed XE uses prefer before version. A SONiC source-interface array and a legacy scalar are separate representations. The older up/down values remain readable. For the pinned [SONiC NTP model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang), review enabled/disabled and the list of source interfaces against the target build.
- A numeric UTC offset differs from a named time zone. A configured time source does not establish synchronization, clock accuracy or persistence.
- SNMP examples cover location and contact metadata. They omit access credentials. Selected SSH version or port commands and autonomous XE management service switches are syntax cases. No access policy, trust material, firewall rules or reachability checks are implied. Never use a service enablement fragment alone to open management access.
- Syslog examples separate host, source, transport, port, VRF, severity and buffer properties. For IOS, IOS XE and [EOS](https://www.arista.com/en/support/advisories-notices/end-of-support/77-support/quick-start-guide/um-eos?start=130), the translator normalizes numeric trap severities 0 through 7 to names. Verify facility and server behavior on the deployed version.
- [LLDP](lldp.md) covers per-port transmit and receive settings, timers, advertised information and how to move a silent Ethernet port between vendors.
- The typed banner profile supports selected single-line messages. EOS uses an EOF terminator. Treat other multiline banner text as opaque during inspection. Reject embedded line separators or a missing terminator. Do not publish device banners or administrative contacts from a live network without sanitization.

These examples have separate assumptions under [IOS](../fixtures/research/ios.json), [XE](../fixtures/research/iosxe.json), [managed XE](../fixtures/research/iosxe_sdwan.json), [NX-OS](../fixtures/research/nxos.json), [XR](../fixtures/research/iosxr.json), [EOS](../fixtures/research/eos.json), [SONiC](../fixtures/research/sonic.json) and [VyOS](../fixtures/research/vyos.json). Verify configuration access, effective service state, isolation, persistence, failover and rollback in an authorized lab.

[CDP on VyOS and SONiC](../lab/discovery/README.md) covers the packet tests, configuration examples and what changed after CDP was disabled.

## Discovery and spanning tree on Cisco profiles

The [classic IOS switch guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst_digital_building_series_switches/software/15-2_6_e/configuration_guide/b_1526e_consolidated_cdb_cg/m_1525e_cdp_cg.html), [Catalyst IOS XE 17.15 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/nmgmt/b_1715_nmgmt_9300_cg.pdf#page=75) and [NX-OS CDP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/configuration/system-management/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-103x/m-configuring-cdp.html) describe independent global and port controls. `system/config/cdp-enabled` maps to `cdp run` on IOS and IOS XE, and `cdp enable` on NX-OS. The same NX-OS spelling in interface mode belongs to the port. The model preserves explicit false and omission separately. CDP advertisements and LLDP transmission are independent.

The offline profiles support explicit CDP versions, 5–254 second refresh and 10–255 second hold timers. The managed XE subset contains only the [qualified global and interface controls](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html). Check effective timers, link exposure and neighbors in an isolated topology. An enabled interface can still have discovery suppressed globally.

Rosetta expands explicit per-VLAN bridge priority lists into keyed entries. The [Nexus Rapid PVST+ guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-105x.pdf#page=140) documents priorities in multiples of 4096 from 0 to 61440. Omission differs from priority zero. Overlapping entries fail closed. MST mode is separate and cannot be merged with per-VLAN priority entries. Region mapping and root election require additional evidence. The [regression tests](../tests/opennv/test_cisco_discovery.py) cover these scope and boundary cases.

## SONiC service fields

The `sonic-services` container holds a named list of [policers](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md#policer), the [REST server](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/Management%20Framework.md) port and the [system timezone](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/OpenConfig_System.md). The profile requires decimal strings for native rate, burst and port fields. RFC 7951 retains 64-bit unsigned rates and bursts as strings. A candidate port is a number in the range 1–65535. A timezone name must be a relative path without dot segments. Confirm the actual zone exists on the target.

The policer adapter pairs each rate with its burst and validates the documented meter, mode, color and packet actions. The pairing is a conservative profile constraint. Verify units, mode-specific requirements, attachment and resource limits on the release and ASIC. The REST server profile only models the port. Configure authentication and certificates separately. The path snapshot does not cover POLICER or REST_SERVER.

[Five CONFIG_DB readbacks](../fixtures/captures/sonic/campaigns/sonic-services-5/) include a byte policer, an alternative REST port and a timezone. The tests compare each captured value and JSON type with Rosetta's rendered output. The database accepts rows independently of service activation or enforcement.

## VyOS discovery

The [discovery trial](../fixtures/captures/vyos/discovery/) retained LLDP on Ethernet, the CDP compatibility setting, proxy ARP for private VLANs on the parent and VLAN 120, and IPv6 PIM settings. The isolated guest had no remote speaker. Confirm neighbors, proxy responses, actual port isolation and multicast adjacency separately.

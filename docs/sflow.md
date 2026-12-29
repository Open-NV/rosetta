# Typed sFlow configuration

This projection models a deliberately narrow, profile-specific subset of sFlow configuration. It rejects unknown fields. Verify ASIC support, licensing, software, forwarding profile and collector reachability separately. Interface attachments for IOS and IOS XR are emitted with `interface_lines(profile, name, data)` so callers can place them in the owning interface stanza. SONiC is rendered as CONFIG_DB JSON through `config_db(data)`.

## Supported profile forms

- **IOS (Catalyst 1000)** covers agent address, up to two numbered collectors, packet sampling and counter sampling under interfaces. The command ranges in the projection follow the [Catalyst 1000 IOS 15.2(7)Ex sFlow guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst1000/software/releases/15_2_7_e/configuration_guides/sys_mgmt/b_1527e_sys_mgmt_c1000_cg/m_sm_configuring_sflow.html). This is model and release scoped. Do not assume these commands apply to all IOS platforms.
- **EOS** covers destination, polling interval, sample rate, and `sflow run`, following the [Arista EOS sFlow guide](https://www.arista.com/en/um-eos/eos-sflow). The projection does not model per-interface overrides or every collector transport option.
- **NX-OS** covers feature enablement, one collector with VRF, and Ethernet data sources, following the [Nexus 9000 NX-OS 10.7 system management guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-sflow-10x.html). Availability and supported source interfaces depend on the Nexus model and hardware capabilities.
- **IOS XR** covers exporter, sampler, monitor options, interface attachment, and optional hardware profile selection, following the [Cisco 8000 IOS XR sFlow guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/netflow/configuration-guide/netflow-configuration-ios-xr-8000/sflow-configuration-for-traffic-monitoring-and-analysis/configure-sflow.html). Hardware-profile requirements and accepted sample-header limits vary by release and line card. Verify them against the exact platform.
- **SONiC** covers `SFLOW`, `SFLOW_COLLECTOR`, and `SFLOW_SESSION` CONFIG_DB rows, based on the [upstream SONiC sFlow model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-sflow.yang) and [sFlow design notes](https://github.com/sonic-net/SONiC/blob/master/doc/sflow/sflow_hld.md). This is the community CONFIG_DB shape. Validate the exact image's YANG and services because vendor distributions can differ.
- **VyOS** covers agent interface, selected interfaces, sampling rate, polling, servers, egress sampling, and drop monitoring from the [VyOS rolling sFlow reference](https://docs.vyos.io/en/rolling/configuration/system/sflow.html). The rolling documentation may change. Check the installed release and supported dataplane before applying settings.

## Validation boundaries

Addresses, names, numeric ranges, required nested fields, duplicate keys, and profile ownership are checked in the typed model. The parser accepts only the documented forms listed above. Interface references, collector reachability, hardware sampling support, resource impact, and operational counters still require target-specific review. Rendered configuration should be reviewed before application. This module does not apply commands or make changes to a device.

Full-device checks resolve configured interface names, NX-OS collector VRFs and IOS sampling IDs within the candidate. A missing local definition is reported as an unresolved reference. A complete local definition still requires packet capture at the collector to verify export.

## IOS XE evidence

The [NBAR protocol entry for sFlow](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_nbar/prot_lib/config_library/pp5200/nbar-prot-pack5200/s.html) identifies traffic on
port 6343. The [SD-WAN Manager guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book/m-network.html) describes Cflowd
export to an IPFIX collector. Neither establishes an sFlow exporter on the
chosen IOS XE images. Both profiles remain open. To qualify one, capture
the agent settings, interface sampling and collector configuration through
the supported management path, then decode a sample at the collector.

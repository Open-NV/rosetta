# Hardware and controller qualification cases

These synthetic examples come from documentation. None has passed physical or controller testing. The [matrix](matrix.csv) links each case to a feature. An offline syntax fingerprint preserves the initial interpretation. It cannot certify vendor acceptance.

Each platform links to its native snippets. Review the exact release, mode, dependencies and safety impact before use. Some examples are EXEC settings, incomplete stanzas or centralized policy. Never apply the file as a batch. Changes to ports, stack roles, TCAM, clocking, power and controller policies may interrupt service.

## [ios](../fixtures/hardware/ios.json)

### ios-3750x-stack-priority

**Chassis and stacking** · Cisco Catalyst 3750-X StackWise Plus, IOS 15.2(4)E · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_4_e/command/reference/CR_3750X/cli3.html)

Synthetic member numbering. The command is specific to Catalyst 3750-X stacks and affects a future master election, not the active master immediately.

**Verification required**  show switch reports member 2 with priority 14. Physical stack membership and election behavior require a stack.

### ios-3750x-sdm-access-profile

**TCAM and hardware profiles** · Cisco Catalyst 3750-X, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsdm.html)

SDM profiles and available resources vary by exact model and license. Changing a profile requires a reload to take effect.

**Verification required**  show sdm prefer reports access as the configured profile. Forwarding resource allocation must be checked on the hardware after reload.

### ios-3750x-poe-budget-cap

**PoE** · Cisco Catalyst 3750-X PoE+ access port, IOS 12.2(53)SE2 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/12-2_53_se/command/reference/3750xcr/cli1.html)

The synthetic 7 W cap is only meaningful on a PoE-capable port. Actual allocation is negotiated with the powered device and constrained by chassis budget.

**Verification required**  show power inline GigabitEthernet1/0/2 reports the configured limit and negotiated draw when a compatible powered device is attached.

### ios-3750x-port-speed-duplex

**Port speed and duplex** · Cisco Catalyst 3750-X 10/100/1000BASE-T port, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swint.html)

Gigabit copper capabilities differ from SFP and other port types. This forced setting is a synthetic compatibility case, not a recommended general default.

**Verification required**  show interfaces GigabitEthernet1/0/1 reports 1000 Mb/s full duplex with a compatible peer.

### ios-3750x-egress-queue-shape

**Shaping and scheduling** · Cisco Catalyst 3750-X egress queues, IOS 15.2(2)E · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_2_e/command/reference/CR_3750X/cli3.html)

SRR weights are platform-specific hardware scheduler values. This fixture selects a modest synthetic ratio and must be validated against the queue map.

**Verification required**  show mls qos interface GigabitEthernet1/0/3 queueing confirms queue weights and shaped scheduling on hardware.

### ios-3750x-udld-aggressive

**Link detection** · Cisco Catalyst 3750-X fiber uplink, IOS 15.2(4)E · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_4_e/configurationguide/b_1524e_consolidated_3750x_3560x_cg/b_1524e_consolidated_3750x_3560x_cg_chapter_0100111.html)

Aggressive UDLD is suitable only when both ends support UDLD and the port role is understood. This synthetic case tests configuration/readback only.

**Verification required**  show udld GigabitEthernet1/0/4 reports the port enabled and its neighbor state when a compatible fiber peer is present.

### ios-macsec-linksec-must-secure

**MACsec forwarding** · Catalyst 3750-X or 3560-X on IOS 15.0(2)SE with a MACsec-capable access link. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swmacsec.html)

The authenticator, AAA integration, EAP credentials and supplicant are already configured separately. This is a single interface policy delta.

**Verification required**  Verify the selected authorization method, peer identity and MACsec counters during test traffic. Repeat with an incapable endpoint and record the observed cleartext or blocked behavior. Restore the original policy before reconnecting any non-lab traffic.

### ios-macsec-linksec-should-secure

**MACsec forwarding** · Catalyst 3750-X or 3560-X on IOS 15.0(2)SE with a MACsec-capable access link. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swmacsec.html)

The authenticator, AAA integration, EAP credentials and supplicant are already configured separately. This is a single interface policy delta.

**Verification required**  Verify the selected authorization method, peer identity and MACsec counters during test traffic. Repeat with an incapable endpoint and record the observed cleartext or blocked behavior. Restore the original policy before reconnecting any non-lab traffic.

## [iosxe](../fixtures/hardware/iosxe.json)

### iosxe-c9300-ptp-boundary

**PTP and SyncE** · Cisco Catalyst 9300 boundary-clock-capable SKU and port, IOS XE 17.15 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/lyr2/b_1715_lyr2_9300_cg/configuring_precision_time_protocol__ptp_.html)

PTP support depends on Catalyst 9300 SKU, port type, and timestamping capability. The example is a capability-gated test case.

**Verification required**  show ptp clock reports boundary mode and show ptp port interface TenGigabitEthernet1/0/1 reports a hardware timestamping port after a PTP peer is connected.

### iosxe-c9300-poe-cap

**PoE** · Cisco Catalyst 9300 PoE+ access port, IOS XE 17.13 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-13/configuration_guide/int_hw/b_1713_int_and_hw_9300_cg.pdf#page=126)

Only PoE-capable Catalyst 9300 models and ports accept this setting. Actual draw and available budget depend on the attached PD and power supplies.

**Verification required**  show power inline GigabitEthernet1/0/1 reports the limit and negotiated allocation with a compatible powered device.

### iosxe-c9300-port-autoneg

**Port speed and duplex** · Cisco Catalyst 9300 copper-capable access port, IOS XE 17.15 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/interface_and_hardware_commands.pdf#page=74)

Autonegotiation support and behavior vary by media and port. This example uses a copper-capable port and retains automatic negotiation.

**Verification required**  show interfaces GigabitEthernet1/0/3 reports negotiated speed and duplex with a compatible peer.

### iosxe-c9300-breakout-4x10

**Breakout and lanes** · Cisco Catalyst 9300 with C9300-NM-2Q dual-mode uplinks, IOS XE 17.14 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-14/configuration_guide/int_hw/b_1714_int_and_hw_9300_cg.pdf#page=24)

This module has two dual-mode 40G ports. Confirm the module, switch number and supported port group before testing the four-way 10G breakout.

**Verification required**  Check child interface enumeration, parent port state, optics and forwarding on each lane after the required hardware change.

### iosxe-c9300-stackwise-priority

**Chassis and stacking** · Cisco Catalyst 9300 StackWise-1T stack, IOS XE 17.15 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/stck_mgr_ha/b_1715_stck_mgr_ha_9300_cg/managing_switch_stacks.html)

The EXEC priority setting changes a future election preference and does not immediately replace the current active member.

**Verification required**  Output identifies each physical member, role, and priority. Stack membership requires multiple compatible switches and stack cables.

### iosxe-c9300-egress-queue-view

**Buffers and WRED** · Cisco Catalyst 9300 wired access port QoS, IOS XE 17.15 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/qos/b_1715_qos_9300_cg.pdf#page=124)

Queue-limit units and thresholds are ASIC and policy dependent. The sample policy is synthetic and unattached.

**Verification required**  show policy-map LAB-QUEUE reports queue-limit programming. Platform queue counters confirm hardware realization when attached in a lab.

### iosxe-macsec-link-a

**MACsec forwarding** · Catalyst 9500 IOS XE 17.18 on two eligible network ports. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html)

Provision a mutually valid chain called LAB-MKA separately on each peer. Check port capability, license, matching cipher and clock. These are isolated single-end examples.

**Verification required**  Use the other link case for the peer. Compare MKA session status, elected key server, bidirectional protected octets and replay drops with baseline. Test loss and restoration of the peer in an isolated network.

### iosxe-macsec-link-b

**MACsec forwarding** · Catalyst 9500 IOS XE 17.18 on two eligible network ports. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html)

Provision a mutually valid chain called LAB-MKA separately on each peer. Check port capability, license, matching cipher and clock. These are isolated single-end examples.

**Verification required**  Use the other link case for the peer. Compare MKA session status, elected key server, bidirectional protected octets and replay drops with baseline. Test loss and restoration of the peer in an isolated network.

## [iosxe_sdwan](../fixtures/hardware/iosxe_sdwan.json)

### iosxe-sdwan-c8200-system-identity

**Mode and onboarding** · Cisco Catalyst C8200L-1N-4T physical cEdge, IOS XE Catalyst SD-WAN 17.15.x. Identity is centrally managed with Cisco SD-WAN Manager 20.x · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html)

Values are synthetic. System IP must be unique, site ID must match the intended site, and organization-name must exactly match the certificate organization. The Validator DNS name must resolve to a reachable approved service.

**Verification required**  On the controller, the device appears with the intended system IP and site ID after authentication. On the cEdge, show sdwan control local-properties matches the synthetic identity. Certificate and controller acceptance require the real managed overlay.

### iosxe-sdwan-c8200-bootstrap-transport

**Transport VPN** · Cisco Catalyst C8200L-1N-4T physical cEdge WAN port, IOS XE Catalyst SD-WAN 17.15.x. Bootstrap and claim handled by Cisco SD-WAN Manager 20.x · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/hardware-and-software-installation.html)

This is the cEdge IOS XE transport portion of a minimum bootstrap. Device certificate trust, authorized chassis/serial identity, WAN reachability, and Manager claim/template attachment are required externally. No credentials or certificate contents are included.

**Verification required**  On the controller, the claimed device completes its bootstrap/template workflow. On the cEdge, show sdwan control connections reports an authenticated control connection. Show sdwan running-config confirms transport configuration. Physical DHCP and link negotiation require the C8200L port and reachable WAN.

### iosxe-sdwan-c8200-tloc-extension

**TLOC extension** · Cisco Catalyst C8200L-1N-4T physical cEdge with two connected Ethernet ports, IOS XE Catalyst SD-WAN 17.15.x · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/tloc-extension.html)

TLOC extension is a physical, same-site cEdge peer design. The selected interface names must exist on the C8200L SKU/module. The paired router, link, address plan, and transport reachability are external prerequisites.

**Verification required**  On the cEdge, show sdwan running-config confirms the extension and show sdwan omp tlocs reports the extended TLOC. On hardware, both C8200L ports and the same-site peer link must be present and operational.

### iosxe-sdwan-controller-aar-policy

**Application-aware routing** · Controller-managed application-aware routing for Cisco Catalyst C8200L-1N-4T cEdge, IOS XE Catalyst SD-WAN 17.15.x and Cisco SD-WAN Control Components 20.x · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/application-aware-routing.html)

This policy payload is authored and activated on Cisco SD-WAN Controller/Manager for IOS XE cEdge sites. The policy applies to service-to-WAN traffic and requires overlay BFD tunnel measurements.

**Verification required**  On the controller, LAB-AAR is valid, activated, and attached to site 201. On the cEdge, show sdwan policy app-route-policy-filter and BFD tunnel SLA state show policy receipt and path measurements. Path selection needs a live overlay with service-side traffic.

### iosxe-sdwan-controller-omp-preference

**Central control policy** · Controller-managed OMP route policy for Cisco Catalyst C8200L-1N-4T cEdge sites, IOS XE Catalyst SD-WAN 17.15.x and Cisco SD-WAN Control Components 20.x · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/centralized-policy.html)

Centralized OMP control policy is configured on the Cisco SD-WAN Controller and is not downloaded as local cEdge policy configuration. Site, prefix, and preference values are synthetic. Policy direction changes which controller route table is affected.

**Verification required**  On the controller, LAB-PREFER is valid and attached outbound to site 201. On the cEdge, show sdwan omp routes for 203.0.113.0/24 displays the resulting preference after OMP updates arrive. Route state requires connected controllers and peers.

### iosxe-sdwan-c8200-physical-negotiation

**Port speed and duplex** · Cisco Catalyst C8200L-1N-4T onboard physical Ethernet/SFP port, IOS XE Catalyst SD-WAN 17.15.x · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

IOS XE cEdge interface support is constrained by the physical platform, installed module, and transceiver. This sample retains autonegotiation. It does not imply every C8200L port or optic supports every rate.

**Verification required**  On hardware, show interfaces GigabitEthernet0/0/2 reports operational speed, duplex, transceiver, and link state on the physical router. On the controller, the interface's transport or service role is present in the managed device configuration.

### iosxe-sdwan-macsec-template-settings

**MACsec policy** · Managed Catalyst SD-WAN IOS XE 17.12.1a or later. Confirm Manager and MACsec-capable hardware compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html)

Qualified template commands define a policy only. Establish interface linkage and supported options separately in the Manager preview. No association with a transport is inferred.

**Verification required**  Preview the variables, confirm every command is accepted on the selected edge and verify effective MKA policy and rekey timer after delivery. Restore the prior template revision.

### iosxe-sdwan-macsec-edge-must-secure

**MACsec forwarding** · Managed Catalyst SD-WAN IOS XE 17.12.1a or later. Confirm Manager and MACsec-capable hardware compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html)

Both chains are external lab dependencies. The qualified guide contains inconsistent descriptions of the access-control modes. This case preserves the requested setting without guessing how unprotected traffic is treated.

**Verification required**  Check Manager preview and the actual port configuration before traffic. Compare session status and protected octets at both ends. Verify behavior with an unavailable peer and during rollover on the same build. Reject unexpected cleartext.

### iosxe-sdwan-macsec-edge-should-secure

**MACsec forwarding** · Managed Catalyst SD-WAN IOS XE 17.12.1a or later. Confirm Manager and MACsec-capable hardware compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html)

Both chains are external lab dependencies. The qualified guide contains inconsistent descriptions of the access-control modes. This case preserves the requested setting without guessing how unprotected traffic is treated.

**Verification required**  Check Manager preview and the actual port configuration before traffic. Compare session status and protected octets at both ends. Verify behavior with an unavailable peer and during rollover on the same build. Reject unexpected cleartext.

## [nxos](../fixtures/hardware/nxos.json)

### nxos-n9k-pfc-on

**Lossless Ethernet** · Cisco Nexus 9300-FX3 class, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-priority-flow-control/configure-priority-flow-control_2.html)

PFC requires compatible ASIC, QoS policy, and a lossless peer. Enabling it without matching peer behavior can create congestion propagation.

**Verification required**  show interface priority-flow-control reports PFC operational on Ethernet1/1 with the expected priority state on hardware.

### nxos-n9k-breakout-4x10

**Breakout and lanes** · Cisco Nexus 9300 40G QSFP parent port, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_overview_9x.html)

The parent port and optic must support the selected lane map. Exact breakout forms vary among Nexus 9000 models and line cards.

**Verification required**  show interface brief lists four child interfaces after the platform completes the port reconfiguration.

### nxos-n9k-tcam-egress-racl

**TCAM and hardware profiles** · Cisco Nexus 9300 supported fixed-system profile, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x.pdf#page=72)

Egress RACL region sizes depend on the ASIC and competing allocations. Changes can require a reload.

**Verification required**  Inspect the configured and active e-racl sizes before and after a lab reload. Confirm egress filter installation and counters.

### nxos-n9k-wred-queue-policy

**Buffers and WRED** · Cisco Nexus 9300 egress queuing ASIC, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/congestion-avoidance-configurations.html)

WRED support and threshold units depend on ASIC and policy type. This synthetic policy is intentionally unattached until verified on the target platform.

**Verification required**  show policy-map type queuing LAB-WRED displays programmed WRED thresholds and hardware queue association.

### nxos-n9k-vpc-domain-priority

**Multichassis aggregation** · Cisco Nexus 9300 vPC pair, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_vpcs_9x.html)

vPC is a two-device virtual chassis-like pair, not a stack. Peer-link and keepalive topology must exist before production use.

**Verification required**  Confirm the configured role priority and election outcome with show vpc role and a compatible peer.

### nxos-n9k-port-fec-assertion

**Optics and PHY** · Cisco Nexus 9300 25G-capable SFP28 port, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_overview_9x.html)

RS-FEC IEEE is appropriate only for supported 25G optics and PHY combinations. Peer FEC must match for the link to operate.

**Verification required**  show interface fec reports administrative and operational FEC state for Ethernet1/1 with a compatible optic and peer.

### nxos-macsec-link-a

**MACsec forwarding** · Nexus 9000 NX-OS 10.7 with a MACsec-capable line card and matched physical peer. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html)

Provision a mutually valid chain called LAB-MKA separately on each peer. Check port capability, license, matching cipher and clock. These are isolated single-end examples.

**Verification required**  Verify both peer sessions and encrypted packet deltas. Confirm the applied window and election. Test a planned rollover using separate key provisioning, then verify traffic continuity and counters across the transition.

### nxos-macsec-link-b

**MACsec forwarding** · Nexus 9000 NX-OS 10.7 with a MACsec-capable line card and matched physical peer. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html)

Provision a mutually valid chain called LAB-MKA separately on each peer. Check port capability, license, matching cipher and clock. These are isolated single-end examples.

**Verification required**  Verify both peer sessions and encrypted packet deltas. Confirm the applied window and election. Test a planned rollover using separate key provisioning, then verify traffic continuity and counters across the transition.

## [iosxr](../fixtures/hardware/iosxr.json)

### iosxr-ncs5500-ptp-clock

**PTP and SyncE** · Cisco NCS 5500 with PTP-capable line card, IOS XR 24.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/sysman/24xx/configuration/guide/b-system-management-cg-ncs5500-24xx.pdf#page=183)

A telecom boundary clock requires a compatible timing profile and physical timestamp support on the selected ports.

**Verification required**  show ptp clock reports the configured domain and locked state after a compatible timing source is connected.

### iosxr-ncs5500-breakout-4x25

**Breakout and lanes** · Cisco NCS 5500 100G-capable line card, IOS XR 25.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/interfaces/b-ncs5500-interfaces-cli-reference.pdf#page=84)

Port-range and mode must match the exact NCS 5500 optics and line-card lane map. Applying a breakout changes physical interface inventory.

**Verification required**  show interfaces brief lists four 25G child ports after the line card applies the preconfiguration.

### iosxr-ncs6000-standard-fec

**Optics and PHY** · Cisco NCS 6000 100G interface, IOS XR 7.2.x · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-7-2/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-72x.pdf#page=164)

FEC availability is constrained by line card, port speed, and optic. Standard FEC is only a candidate where the hardware supports it.

**Verification required**  show controllers HundredGigE0/0/0/0 phy reports the active FEC mode and error counters on the real PHY.

### iosxr-cisco8000-pfc

**Lossless Ethernet** · Cisco 8000 physical Ethernet interface, IOS XR 24.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/modular_qos/modular-qos-config-cisco8000/wrapper-qos-pfc/configurable-ecn-threshold-and-marking-probability-values.html)

Assumes an applicable hardware PFC profile has already been selected. Requires compatible queue mapping, peer and line card.

**Verification required**  show controllers priority-flow-control interface HundredGigE0/0/0/0 reports enabled priorities and hardware counters.

### iosxr-c8000-carrier-delay

**Link detection** · Cisco 8000 physical Ethernet interface, IOS XR 24.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/ethernet-interfaces-overview/carrier-delay-on-physical-interfaces.html)

Carrier-delay changes link-state propagation timing, not physical failure detection itself. Values must be validated against the routing convergence target.

**Verification required**  show interfaces HundredGigE0/0/0/0 reports configured carrier-delay values. Link transition timing requires physical link testing.

### iosxr-ncs5500-gige-speed

**Port speed and duplex** · Cisco NCS 5500 supported Gigabit Ethernet line-card port, IOS XR 25.1.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/interfaces/25xx/configuration/guide/b-interfaces-hardware-component-cg-ncs5500-25xx/configuring-ethernet-interfaces.html)

The documented 1G copper/fiber port speed behavior is limited to supported Gigabit Ethernet hardware. Speed and autonegotiation must match the peer.

**Verification required**  show controller GigabitEthernet0/0/0/31 and show interface GigabitEthernet0/0/0/31 report configured and operational speed on the PHY.

### iosxr-macsec-link-a

**MACsec forwarding** · Cisco 8000 IOS XR with the supported line card, license and security package. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=23)

Provision a mutually valid chain called LAB-MKA separately on each peer. Check port capability, license, matching cipher and clock. These are isolated single-end examples. LAB-MKA-BACKUP must be provisioned independently. Commit and rollback belong to the lab session.

**Verification required**  Confirm the effective policy, elected MKA role, secured association and encrypted frames in each direction. Trigger a controlled primary chain expiry and verify fallback on both peers. Roll back after the test.

### iosxr-macsec-link-b

**MACsec forwarding** · Cisco 8000 IOS XR with the supported line card, license and security package. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=23)

Provision a mutually valid chain called LAB-MKA separately on each peer. Check port capability, license, matching cipher and clock. These are isolated single-end examples. LAB-MKA-BACKUP must be provisioned independently. Commit and rollback belong to the lab session.

**Verification required**  Confirm the effective policy, elected MKA role, secured association and encrypted frames in each direction. Trigger a controlled primary chain expiry and verify fallback on both peers. Roll back after the test.

## [eos](../fixtures/hardware/eos.json)

### eos-7050-ptp-boundary-clock

**PTP and SyncE** · Arista DCS-7050X3 PTP-capable ports, EOS 4.37.1F · [Reference](https://www.arista.com/en/um-eos/eos-setting-the-ptp-mode)

PTP profiles and timestamping are model-specific. A boundary clock requires compatible hardware ports and a reachable upstream timing peer.

**Verification required**  show ptp reports boundary mode and selected port state. Clock lock requires a physical PTP source.

### eos-7050-pfc-priority

**Lossless Ethernet** · Arista DCS-7050X3 lossless Ethernet port, EOS 4.37.1F · [Reference](https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control)

PFC requires compatible ASIC queue mapping and peer negotiation. The selected no-drop priority is a lab value and must align at both ends.

**Verification required**  show interfaces priority-flow-control reports priority 3 enabled and operational counters on a connected PFC-capable peer.

### eos-7280-tcam-copy

**TCAM and hardware profiles** · Arista DCS-7280SE or DCS-7500E, EOS 4.37.1F · [Reference](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2847)

The command creates a new TCAM profile from the default on supporting ASICs. Activation is a separate operation.

**Verification required**  show hardware tcam profile reports the named profile as configured. It remains inactive until a platform-specific system profile is selected.

### eos-720xp-poe-power-limit

**PoE** · Arista DCS-720XP PoE-capable access port, EOS 4.37.1F · [Reference](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=1386)

PoE is present only on selected Arista access switch models. The nominal cap is bounded by IEEE negotiation and available chassis power.

**Verification required**  show power over ethernet interface Ethernet5 reports configured limit, PD class, and actual draw with a powered device connected.

### eos-7050-layer1-breakout

**Breakout and lanes** · Legacy Arista port group with selectable Ethernet lanes, EOS 4.15.0F · [Reference](https://www.arista.com/assets/data/docs/Manuals/EOS-4.15.0F-Manual.pdf#page=437)

Available profiles depend on SKU and port group. A profile change can rename interfaces and disrupt dependent configuration.

**Verification required**  show hardware port-group reports the selected port group mode and corresponding active ports after the forwarding agent restarts.

### eos-7280-fec-capability

**Optics and PHY** · Arista DCS-7280CR3-36S 400GBASE-ZR coherent port, EOS 4.37.1F · [Reference](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=1247)

Open FEC is only applicable to supported 400GBASE-ZR coherent optics. Both ends need a compatible mode and the interface must support the option.

**Verification required**  show interfaces Ethernet4/1 hardware reports O-FEC capability and active encoding with a compatible coherent optic installed.

## [sonic](../fixtures/hardware/sonic.json)

### sonic-hw-breakout-4x25

**Breakout and lanes** · SONiC-compatible Broadcom fixed-system 100G HWSKU, SONiC static models at 07b0b1a with DPB support · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-breakout_cfg.yang)

Breakout maps are supplied by platform/HWSKU and differ by ASIC and release. The port and its dependent VLAN/route configuration must be treated as fixture-local.

**Verification required**  show interfaces status lists the expected four child interfaces and each is represented in the selected HWSKU port map.

### sonic-hw-pfc-watchdog

**Lossless Ethernet** · SONiC-compatible Broadcom fixed-system PFC-capable 100G port, SONiC static models at 07b0b1a · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-pfcwd.yang)

Watchdog action and timers are release-specific and PFC configuration, buffer profiles, and ASIC support must agree. Values are synthetic lab settings.

**Verification required**  pfcwd show config reports the selected port, action, and timers. Hardware counter behavior requires PFC-capable ASIC traffic.

### sonic-hw-buffer-profile

**Buffers and WRED** · SONiC-compatible Broadcom single-ASIC switch with platform buffer manager, SONiC static models at 07b0b1a · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-buffer-pool.yang)

A partial CONFIG_DB fragment for a platform-specific ingress pool. Capacity and threshold values require HWSKU validation.

**Verification required**  show runningconfiguration and buffer-manager state expose the pool and derived profiles. ASIC allocation must be confirmed on the target platform.

### sonic-hw-port-speed

**Port speed and duplex** · SONiC-compatible Broadcom 100G-capable front-panel port, SONiC static models at 07b0b1a · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port.yang)

A speed is accepted only when supported by the HWSKU, lanes, optic, and current port mode. No duplex knob is implied for modern Ethernet PHYs.

**Verification required**  show interfaces status reports 100000 Mb/s and operational state when compatible optics and peer are present.

### sonic-hw-fec-state

**Optics and PHY** · SONiC-compatible Broadcom 25G/100G-capable front-panel port supporting RS-FEC, SONiC static models at 07b0b1a · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port.yang)

The selected ASIC, transceiver and peer must support Reed-Solomon FEC at this speed.

**Verification required**  show interfaces fec status reports RS as the configured mode and operational mode when the peer and transceiver support it.

### sonic-hw-scheduler-profile

**Shaping and scheduling** · SONiC-compatible Broadcom single-ASIC switch with queue scheduler support, SONiC static models at 07b0b1a · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-scheduler.yang)

The scheduler object is only useful when referenced by a queue and supported by the platform QoS model. This fragment defines a synthetic DWRR scheduler only.

**Verification required**  show runningconfiguration and the platform queue state confirm scheduler profile association and service behavior after it is referenced by a queue.

## [vyos](../fixtures/hardware/vyos.json)

### vyos-ethernet-rate-and-duplex

**Port speed and duplex** · VyOS rolling 1.5.x on a physical Ethernet NIC whose driver advertises 10G full-duplex support · [Reference](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

The NIC, PHY, and connected peer must all support the selected rate and full duplex. The path and arity are validated against the pinned VyOS model. Hardware value ranges still require driver confirmation.

**Verification required**  On hardware, show interfaces ethernet eth0 and ethtool eth0 report 10G/full and an operational link with a matching peer.

### vyos-ethernet-ring-buffers

**Buffers and WRED** · VyOS rolling 1.5.x on a physical NIC with configurable RX and TX descriptor rings · [Reference](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

RX and TX ring values depend on NIC and driver limits. The model validates path arity, not supported ring sizes. Choose values from ethtool -g for the exact device.

**Verification required**  On hardware, ethtool -g eth0 reports current RX/TX ring sizes matching the configured values, subject to driver-supported maxima.

### vyos-ethernet-pause-frames-disabled

**Ethernet pause** · VyOS rolling 1.5.x on a physical Ethernet NIC and link partner with controllable pause-frame behavior · [Reference](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

The interface-level flag disables IEEE 802.3x flow control. Both link ends and congestion behavior must be considered. The config model validates the flag path only.

**Verification required**  On hardware, ethtool -a eth0 or driver-specific PHY state confirms pause RX/TX is disabled after configuration.

### vyos-ethernet-packet-offloads

**NIC offload** · VyOS rolling 1.5.x kernel dataplane on a physical NIC driver supporting the selected offload flags · [Reference](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

TSO, GSO, and GRO support depends on NIC and driver. LRO is omitted because VyOS documents forwarding and bridge risks when receive aggregation alters packet headers.

**Verification required**  In the NIC driver, ethtool -k eth0 reports the selected TSO, GSO, and GRO features enabled. Driver capability and packet forwarding behavior require the real NIC.

### vyos-ethernet-switchdev-mode

**NIC offload** · VyOS rolling 1.5.x kernel dataplane on a switchdev-compatible physical NIC and driver · [Reference](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

Switchdev mode is only supported by compatible physical NICs and switchdev-capable drivers. It changes the forwarding path. This is not a generic NIC offload toggle.

**Verification required**  On hardware, the driver and devlink report switchdev mode and representor ports for the selected physical device.

### vyos-hardware-flowtable-offload

**Hardware flow offload** · VyOS rolling 1.5.x kernel dataplane with a NIC/driver supporting hardware TC flow offload · [Reference](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html)

This is Linux kernel flowtable hardware offload, not VPP. Every interface in the flowtable must support hardware offload and have hw-tc-offload enabled. Only supported connection actions can remain in hardware.

**Verification required**  On hardware, driver and flowtable counters show eligible established connections offloaded. Unsupported match/action combinations may fall back to CPU forwarding.

### vyos-vpp-dpdk-queue-resources

**VyOS VPP** · VyOS rolling 1.5.x VPP dataplane on a validated DPDK NIC, for example Intel E810 PCI ID 8086:1592 · [Reference](https://docs.vyos.io/en/rolling/vpp/configuration/dataplane/interface.html)

The interface must be an Ethernet device supported by VyOS VPP/DPDK. Queue count must fit enabled worker cores and NIC capabilities. Hugepages and CPU isolation are configured and rebooted in a separate prior step. They cannot be introduced in the same commit as VPP configuration. No unsupported-NIC bypass is used.

**Verification required**  On hardware, VPP reports eth2 initialized with the requested RX/TX queues and descriptor counts. PCI/driver recognition, isolated CPU workers, and hugepages require the bare-metal NIC host.

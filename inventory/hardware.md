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

### ios-lab-hardware-span-session

**SPAN and ERSPAN** · Physical Catalyst 3750-X. Not supported by IOSvL2 virtual image · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_span_and_rspan.html)

Catalyst 3750-X IOS 15.2(3)E local SPAN with distinct synthetic source and destination ports. IOSvL2 CML 2.9 lists port mirroring as unsupported. A SPAN destination stops acting as a normal switch port. Use an isolated lab destination.

**Verification required**  show monitor session 2 reports the configured source and destination on supported hardware. The IOSvL2 exclusion is documented at https://developer.cisco.com/docs/modeling-labs/2-9/iosvl2/.

### ios-lab-hardware-private-vlan-host

**Private VLAN** · Physical Catalyst 3750-X with feature support. Not supported by IOSvL2 virtual image · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swpvlan.html)

Catalyst 3750-X with an image and license that support private VLANs, IOS 15.0(2)SE or later, and VTP transparent mode. Primary VLAN 120 and isolated secondary VLAN 121 are lab-only. Keep them off any production trunk. IOSvL2 does not support private VLANs.

**Verification required**  show vlan private-vlan reports primary VLAN 120 and isolated VLAN 121. Show interfaces status reports the host port association. IOSvL2 exclusions are listed at https://developer.cisco.com/docs/modeling-labs/2-9/iosvl2/.

### ios-lab-hardware-bfd-interface

**BFD** · Cisco IOS routed interface with BFD support. Physical router required for this lab target · [Reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html)

Cisco IOS router image and hardware that support single-hop BFD, with a routed Gigabit Ethernet peer at 192.0.2.2 and a matching static route. IOSv CML 2.4 lists BFD as unsupported. This physical-router case does not claim IOSv support.

**Verification required**  show bfd neighbors confirms the session only with a configured peer. IOSv's unsupported list is https://developer.cisco.com/docs/modeling-labs/2-4/iosv/.

### ios-lab-hardware-pause-receive

**Ethernet pause** · Physical Catalyst 3750-X Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swint.html)

Catalyst 3750-X IOS 15.0(2)SE or later on a compatible physical port. This switch family can receive pause frames but does not send them. Peer behavior and congestion effects require a lab link.

**Verification required**  show interfaces GigabitEthernet1/0/4 and show flowcontrol interface GigabitEthernet1/0/4 report the receive flow-control state.

### ios-lab-hardware-environment-traps

**Environmental alarms** · Physical Catalyst 3750-X environmental monitor · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsnmp.html)

Catalyst 3750-X IOS 15.0(2)SE or later. Enables environmental notifications only. An SNMP notification receiver must already be configured, and the chassis must provide the relevant fan, supply, and temperature sensors.

**Verification required**  show running-config includes the environmental trap selection. Sensor state and emitted notifications require the physical chassis and a separately configured receiver.

### ios-lab-iosv-otv-unsupported-command

**OTV** · IOSv CML 2.4 virtual exclusion. Negative parser/configuration case · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-confg.html)

Negative virtual-image case: IOSv CML 2.4 explicitly lists OTV as unsupported. The native commands shown are the documented IOS XE OTV command family and are expected to be rejected by IOSv. Do not treat this as an IOSv supported configuration. See the image support matrix at https://developer.cisco.com/docs/modeling-labs/2-4/iosv/.

**Verification required**  IOSv is documented as not supporting OTV. A rejected command is the expected virtual-image result. Use ASR 1000 IOS XE hardware for an OTV implementation.

### ios-ie4000-peer-clock

**PTP and SyncE** · Cisco IE 4000, IOS 15.2(4)E, PTP-capable Ethernet ports · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/cisco_ie4000/software/release/15-2_4_e/b_ptp_ie4k.pdf#page=34)

Select a hardware timestamping platform and a peer-delay domain. SyncE is a separate test.

**Verification required**  Observe port roles and peer-delay exchanges, then compare measured offset with a reference clock.

### ios-vss-supervisor-standby

**Redundancy** · Legacy Catalyst VSS campus core, matching redundant supervisors · [Reference](https://www.cisco.com/c/en/us/td/docs/solutions/Enterprise/Education/CCVE_DepGd/CCVE_DepGD/CCVEdg_Ch3.html)

Both supervisor images must be compatible. Configured stateful switchover alone does not prove standby readiness.

**Verification required**  Confirm the operating mode, active and standby state and synchronization using show switch virtual redundancy.

### ios-cgs2520-dom-polling

**Optics and PHY** · Cisco CGS 2520, IOS 15.2(3)EA, DOM capable SFP · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/connectedgrid/cgs2520/software/release/15-2-3-ea/tempwrdom.html)

Use supported digital optical monitoring modules with sensor telemetry. A CLI interval cannot provide a missing sensor.

**Verification required**  Compare the observed sensor update cadence for temperature and optical power with the requested interval.

### ios-ethernet-link-discovery

**Ethernet OAM** · IOS 15M&T, Ethernet OAM capable point-to-point link · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cether/configuration/15-mt/ce-15-mt-book/ce-oam.pdf#page=14)

Assume the interface supports link OAM and the far end accepts discovery. This is separate from CFM.

**Verification required**  Read local and remote Ethernet OAM state, check the peer identity and compare received and sent OAMPDUs.

### ios-manual-trustsec-tag

**TrustSec** · IOS 15SY, TrustSec-enabled Catalyst interface · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cts/configuration/15-sy/sec-cts-15-sy-book.pdf#page=57)

Provision link credentials separately. A configured static SGT does not establish peer trust.

**Verification required**  Compare configured and operational SGT for the test link and validate tag receipt on a compatible peer.

### ios-egress-dscp-wred

**Buffers and WRED** · IOS 15M&T, WRED-capable output queue · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_conavd/configuration/15-mt/qos-conavd-15-mt-book.pdf#page=33)

Policy definition only. Verify weighted queueing prerequisites before any lab attachment.

**Verification required**  Check scheduler admission and compare per-DSCP early-drop counters under controlled congestion.

### ios-c3750-routing-sdm

**Device resource behavior** · Catalyst 3750 classic IOS with switch database management · [Reference](https://www.cisco.com/c/en/us/support/docs/switches/catalyst-3750-series-switches/68461-high-cpu-utilization-cat3750.html)

The routing template changes the division of hardware resources. Activation may require a restart on this platform. Confirm the installed feature set. Exclude LAN Base for routing profiles.

**Verification required**  Compare active SDM template and route, host and MAC table capacities before and after a lab activation.

### ios-6500-manual-vfi

**VPLS** · Catalyst 6500 Supervisor 6T, IOS 15.5SY with VPLS support · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup6T/15_5_sy_swcg_6T/vpls.pdf#page=12)

Manual VFI definition only. An MPLS core, eligible hardware and attachment circuit are prerequisites. IOSv excludes VPLS.

**Verification required**  On the specified hardware check the VFI identity, then validate a separately configured pseudowire and attachment circuit.

### ios-nbar-discovery

**Threat and content policy** · NBAR-enabled classic IOS router on a supported interface · [Reference](https://www.cisco.com/c/en/us/td/docs/ios/qos/command/reference/qos_book/qos_i1.html)

Classify applications only. This subset is not full AVC, intrusion prevention or content filtering. The IOSv AVC exclusion still applies.

**Verification required**  Use controlled traffic for known protocols and compare discovery packet counts with the test generator.

### ios-switch-stack-license-level

**Licensing** · Classic IOS 15.0(1)SE on a Catalyst 3750-X stack with member 2 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

A pre-existing entitlement and the corresponding image are required. This boot-level request is scoped to a single Ethernet switch stack member. No activation or licensing operation is performed.

**Verification required**  Check running and next-boot license levels, member inventory and entitlement. Any reload and post-boot feature check requires an isolated licensed switch with rollback access.

### ios-c3750x-partner-auto

**Port speed and duplex** · Catalyst 3750-X copper access port running IOS 15.0(2)SE. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swint.html)

Both ends use autonegotiation, no intermediate device forces a speed.

**Verification required**  Compare configured and operational speed and duplex at both ends after a fresh link cycle. Inspect errors under bidirectional traffic.

### ios-c3750x-pause-off

**Ethernet pause** · Catalyst 3750-X Ethernet port with a controllable pause frame source. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swint.html)

Exercise explicit receive disable separately from default omission and from transmit support.

**Verification required**  Inject pause frames in an isolated link lab. Compare transmit progress and pause counters with the enabled control.

### ios-poe-static-reservation

**PoE** · Catalyst 3750-X powered Ethernet port, IOS 12.2(53)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/12-2_53_se/command/reference/3750xcr/cli1.html)

Maximum in milliwatts on a suitably rated port. Static reservation affects the shared budget before a powered device connects. The policing choice requests logging.

**Verification required**  Check switch headroom with both supplies and one supply. Confirm reservation and show power inline police on an approved test port. Use a calibrated load for any enforcement test.

### ios-poe-auto-policing

**PoE** · Catalyst 3750-X powered Ethernet port, IOS 12.2(53)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/12-2_53_se/command/reference/3750xcr/cli1.html)

The test port can deliver at least 15400 mW. The policing action can interrupt power and data service. This fixture belongs only on an isolated load bench.

**Verification required**  Confirm administrative and negotiated limits, detection, overdraw handling and manual recovery with an approved fixture. Record downtime.

### ios-poe-unused-port

**PoE** · Catalyst 3750-X powered Ethernet port, IOS 12.2(53)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/12-2_53_se/command/reference/3750xcr/cli1.html)

The example targets an unused, disconnected physical port. This command cuts power and disables detection. Do not use on an attached powered endpoint.

**Verification required**  Verify administrative mode with show power inline. Inspect port state and logs on the disconnected port before restoring the test baseline.

### ios-manual-trustsec-trusted

**TrustSec** · IOS 15SY, TrustSec-enabled Catalyst interface · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cts/configuration/15-sy/sec-cts-15-sy-book.pdf#page=57)

Only a trusted partner link should preserve a received tag. This fragment omits credentials and any dynamic authorization policy.

**Verification required**  Compare tagged and untagged traffic on an isolated pair. Verify that the observed source tag and the fallback tag match the intended policy.

### ios-manual-trustsec-bounds

**TrustSec** · IOS 15SY, TrustSec-enabled Catalyst interface · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cts/configuration/15-sy/sec-cts-15-sy-book.pdf#page=57)

Separate isolated Ethernet ports use the documented numeric endpoints. Confirm tag availability and link credentials independently.

**Verification required**  Compare each configured tag with the operational tag on its own port and inspect tagged frames at the peer. Check that no policy is inherited across ports.

### ios-3750x-envmon-selected-variant

**Environmental alarms** · IOS global environmental notification selection · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/snmp/command/nm-snmp-cr-book/nm-snmp-cr-s4.html)

IOS 15S command reference. Selects fan and temperature environmental notifications. A separately configured SNMP receiver and supported chassis sensors are required for delivery.

**Verification required**  Confirm the selected running-config line and verify sensor availability and receiver configuration separately.

### ios-vss-election-chassis-1

**Chassis and stacking** · Catalyst 6500 VSS Supervisor 6T lab running IOS 15.5SY · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup6T/15_5_sy_swcg_6T.pdf#page=117)

Paired synthetic election preferences in a single VSS domain. The local member differs on the two chassis. Domain conversion, links, dual-active detection and reload are separate operations.

**Verification required**  Verify distinct switch numbers, shared domain and election preference on both chassis before a controlled lab drill.

### ios-vss-election-chassis-2

**Chassis and stacking** · Catalyst 6500 VSS Supervisor 6T lab running IOS 15.5SY · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup6T/15_5_sy_swcg_6T.pdf#page=117)

Paired synthetic election preferences in a single VSS domain. The local member differs on the two chassis. Domain conversion, links, dual-active detection and reload are separate operations.

**Verification required**  Verify distinct switch numbers, shared domain and election preference on both chassis before a controlled lab drill.

### ios-resources-default

**TCAM and hardware profiles** · Catalyst 3750-X, IOS 15.0(2)SE with IP Services and matching stack membership · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsdm.html)

Choose one alternative per test. Use a routing-capable image. LAN Base must not select routing templates even where help displays them. Entries assigned to one table reduce capacity available to others.

**Verification required**  Record active and preferred templates, then compare the allocated IPv4, IPv6, policy and MAC capacities on an isolated lab switch after reload. Check that every stack member accepts the choice.

### ios-resources-vlan

**TCAM and hardware profiles** · Catalyst 3750-X, IOS 15.0(2)SE with IP Services and matching stack membership · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsdm.html)

Choose one alternative per test. Use a routing-capable image. LAN Base must not select routing templates even where help displays them. Entries assigned to one table reduce capacity available to others.

**Verification required**  Record active and preferred templates, then compare the allocated IPv4, IPv6, policy and MAC capacities on an isolated lab switch after reload. Check that every stack member accepts the choice.

### ios-resources-dual-ipv4-and-ipv6-default

**TCAM and hardware profiles** · Catalyst 3750-X, IOS 15.0(2)SE with IP Services and matching stack membership · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsdm.html)

Choose one alternative per test. Use a routing-capable image. LAN Base must not select routing templates even where help displays them. Entries assigned to one table reduce capacity available to others.

**Verification required**  Record active and preferred templates, then compare the allocated IPv4, IPv6, policy and MAC capacities on an isolated lab switch after reload. Check that every stack member accepts the choice.

### ios-resources-dual-ipv4-and-ipv6-routing

**TCAM and hardware profiles** · Catalyst 3750-X, IOS 15.0(2)SE with IP Services and matching stack membership · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsdm.html)

Choose one alternative per test. Use a routing-capable image. LAN Base must not select routing templates even where help displays them. Entries assigned to one table reduce capacity available to others.

**Verification required**  Record active and preferred templates, then compare the allocated IPv4, IPv6, policy and MAC capacities on an isolated lab switch after reload. Check that every stack member accepts the choice.

### ios-resources-dual-ipv4-and-ipv6-vlan

**TCAM and hardware profiles** · Catalyst 3750-X, IOS 15.0(2)SE with IP Services and matching stack membership · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsdm.html)

Choose one alternative per test. Use a routing-capable image. LAN Base must not select routing templates even where help displays them. Entries assigned to one table reduce capacity available to others.

**Verification required**  Record active and preferred templates, then compare the allocated IPv4, IPv6, policy and MAC capacities on an isolated lab switch after reload. Check that every stack member accepts the choice.

### ios-resources-indirect-ipv4-and-ipv6-routing

**TCAM and hardware profiles** · Catalyst 3750-X, IOS 15.0(2)SE with IP Services and matching stack membership · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsdm.html)

Choose one alternative per test. Use a routing-capable image. LAN Base must not select routing templates even where help displays them. Entries assigned to one table reduce capacity available to others.

**Verification required**  Record active and preferred templates, then compare the allocated IPv4, IPv6, policy and MAC capacities on an isolated lab switch after reload. Check that every stack member accepts the choice.

### ios-boot-level-lanbase-local

**Licensing** · Catalyst 3750-X or 3560-X, IOS 15.0(1)SE. Select a compatible stack member when specified. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

Boot-level selection only. The switch number is a member selector. Check the image, device family, stack role and purchased tier before any change.

**Verification required**  Compare current and next boot levels on the selected member. Validate separately on an isolated and entitled lab stack after a planned reload.

### ios-boot-level-lanbase-1

**Licensing** · Catalyst 3750-X or 3560-X, IOS 15.0(1)SE. Select a compatible stack member when specified. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

Boot-level selection only. The switch number is a member selector. Check the image, device family, stack role and purchased tier before any change.

**Verification required**  Compare current and next boot levels on the selected member. Validate separately on an isolated and entitled lab stack after a planned reload.

### ios-boot-level-lanbase-9

**Licensing** · Catalyst 3750-X or 3560-X, IOS 15.0(1)SE. Select a compatible stack member when specified. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

Boot-level selection only. The switch number is a member selector. Check the image, device family, stack role and purchased tier before any change.

**Verification required**  Compare current and next boot levels on the selected member. Validate separately on an isolated and entitled lab stack after a planned reload.

### ios-boot-level-ipbase-local

**Licensing** · Catalyst 3750-X or 3560-X, IOS 15.0(1)SE. Select a compatible stack member when specified. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

Boot-level selection only. The switch number is a member selector. Check the image, device family, stack role and purchased tier before any change.

**Verification required**  Compare current and next boot levels on the selected member. Validate separately on an isolated and entitled lab stack after a planned reload.

### ios-boot-level-ipbase-1

**Licensing** · Catalyst 3750-X or 3560-X, IOS 15.0(1)SE. Select a compatible stack member when specified. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

Boot-level selection only. The switch number is a member selector. Check the image, device family, stack role and purchased tier before any change.

**Verification required**  Compare current and next boot levels on the selected member. Validate separately on an isolated and entitled lab stack after a planned reload.

### ios-boot-level-ipbase-9

**Licensing** · Catalyst 3750-X or 3560-X, IOS 15.0(1)SE. Select a compatible stack member when specified. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

Boot-level selection only. The switch number is a member selector. Check the image, device family, stack role and purchased tier before any change.

**Verification required**  Compare current and next boot levels on the selected member. Validate separately on an isolated and entitled lab stack after a planned reload.

### ios-boot-level-ipservices-local

**Licensing** · Catalyst 3750-X or 3560-X, IOS 15.0(1)SE. Select a compatible stack member when specified. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

Boot-level selection only. The switch number is a member selector. Check the image, device family, stack role and purchased tier before any change.

**Verification required**  Compare current and next boot levels on the selected member. Validate separately on an isolated and entitled lab stack after a planned reload.

### ios-boot-level-ipservices-1

**Licensing** · Catalyst 3750-X or 3560-X, IOS 15.0(1)SE. Select a compatible stack member when specified. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

Boot-level selection only. The switch number is a member selector. Check the image, device family, stack role and purchased tier before any change.

**Verification required**  Compare current and next boot levels on the selected member. Validate separately on an isolated and entitled lab stack after a planned reload.

### ios-boot-level-ipservices-9

**Licensing** · Catalyst 3750-X or 3560-X, IOS 15.0(1)SE. Select a compatible stack member when specified. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html)

Boot-level selection only. The switch number is a member selector. Check the image, device family, stack role and purchased tier before any change.

**Verification required**  Compare current and next boot levels on the selected member. Validate separately on an isolated and entitled lab stack after a planned reload.

### ios-catalyst-fourx-standalone

**Breakout and lanes** · Classic IOS Catalyst 6500 or 6800 with FourX, WS-X6904-40G · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/solutions/CVD/Apr2014/CVD-CampusWiredLANDesignGuide-APR14.pdf#page=90)

FourX adapter on a CFP bay. Confirm the actual switch number, slot, group, VSS state, port migration and interruption window.

**Verification required**  Compare operation mode to the saved port group, then exercise four independent 10G Ethernet paths on the specified adapter. Confirm neighbor identity and restore the prior map.

### ios-catalyst-fourx-two-groups

**Breakout and lanes** · Classic IOS Catalyst 6500 or 6800 with FourX, WS-X6904-40G · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/solutions/CVD/Apr2014/CVD-CampusWiredLANDesignGuide-APR14.pdf#page=90)

FourX adapter on a CFP bay. Confirm the actual switch number, slot, group, VSS state, port migration and interruption window.

**Verification required**  Compare operation mode to the saved port group, then exercise four independent 10G Ethernet paths on the specified adapter. Confirm neighbor identity and restore the prior map.

### ios-catalyst-fourx-vss-first

**Breakout and lanes** · Classic IOS Catalyst 6500 or 6800 with FourX, WS-X6904-40G · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/solutions/CVD/Apr2014/CVD-CampusWiredLANDesignGuide-APR14.pdf#page=90)

FourX adapter on a CFP bay. Confirm the actual switch number, slot, group, VSS state, port migration and interruption window.

**Verification required**  Compare operation mode to the saved port group, then exercise four independent 10G Ethernet paths on the specified adapter. Confirm neighbor identity and restore the prior map.

### ios-catalyst-fourx-vss-second

**Breakout and lanes** · Classic IOS Catalyst 6500 or 6800 with FourX, WS-X6904-40G · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/solutions/CVD/Apr2014/CVD-CampusWiredLANDesignGuide-APR14.pdf#page=90)

FourX adapter on a CFP bay. Confirm the actual switch number, slot, group, VSS state, port migration and interruption window.

**Verification required**  Compare operation mode to the saved port group, then exercise four independent 10G Ethernet paths on the specified adapter. Confirm neighbor identity and restore the prior map.

### ios-catalyst-reverse-eight

**Breakout and lanes** · Catalyst Supervisor 6T, IOS 15.4SY with reverse adapter, C6800-8P10G · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_4_sy_swcg_6T/configuring_interfaces.pdf#page=15)

CVR-4SFP10G-QSFP combines four SFP+ connections into one QSFP+ port. Check the line-card port mapping, power constraint and all affected links before migration.

**Verification required**  Check show hw-module slot 1 operation-mode, identify the mapped 40G port and verify neighbor identity and traffic. Confirm unaffected ports and rehearse rollback.

### ios-catalyst-reverse-sixteen

**Breakout and lanes** · Catalyst Supervisor 6T, IOS 15.4SY with reverse adapter, C6800-16P10G · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_4_sy_swcg_6T/configuring_interfaces.pdf#page=15)

CVR-4SFP10G-QSFP combines four SFP+ connections into one QSFP+ port. Check the line-card port mapping, power constraint and all affected links before migration.

**Verification required**  Check show hw-module slot 1 operation-mode, identify the mapped 40G port and verify neighbor identity and traffic. Confirm unaffected ports and rehearse rollback.

### ios-catalyst-reverse-thirty-two

**Breakout and lanes** · Catalyst Supervisor 6T, IOS 15.4SY with reverse adapter, C6800-32P10G · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_4_sy_swcg_6T/configuring_interfaces.pdf#page=15)

CVR-4SFP10G-QSFP combines four SFP+ connections into one QSFP+ port. Check the line-card port mapping, power constraint and all affected links before migration.

**Verification required**  Check show hw-module slot 1 operation-mode, identify the mapped 40G port and verify neighbor identity and traffic. Confirm unaffected ports and rehearse rollback.

### ios-instant-access-parent-only

**Fabric extenders** · Catalyst 6500 Supervisor 2T, classic IOS 15.4SY. Verify card, VSS identity, client model, link count and software compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

Classic IOS VSS parent with eligible supervisor, supported 10G line card, matching Instant Access client and static links. Boundary values exercise syntax only. A parent without links is an incomplete fragment.

**Verification required**  Confirm the association in show fex detail, inventory each fabric member and verify the host ports. Test a single link failure, VLAN isolation, recovery and restoration of the original parent configuration.

### ios-instant-access-low-id

**Fabric extenders** · Catalyst 6500 Supervisor 2T, classic IOS 15.4SY. Verify card, VSS identity, client model, link count and software compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

Classic IOS VSS parent with eligible supervisor, supported 10G line card, matching Instant Access client and static links. Boundary values exercise syntax only. A parent without links is an incomplete fragment.

**Verification required**  Confirm the association in show fex detail, inventory each fabric member and verify the host ports. Test a single link failure, VLAN isolation, recovery and restoration of the original parent configuration.

### ios-instant-access-high-id

**Fabric extenders** · Catalyst 6500 Supervisor 2T, classic IOS 15.4SY. Verify card, VSS identity, client model, link count and software compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

Classic IOS VSS parent with eligible supervisor, supported 10G line card, matching Instant Access client and static links. Boundary values exercise syntax only. A parent without links is an incomplete fragment.

**Verification required**  Confirm the association in show fex detail, inventory each fabric member and verify the host ports. Test a single link failure, VLAN isolation, recovery and restoration of the original parent configuration.

### ios-instant-access-first-chassis

**Fabric extenders** · Catalyst 6500 Supervisor 2T, classic IOS 15.4SY. Verify card, VSS identity, client model, link count and software compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

Classic IOS VSS parent with eligible supervisor, supported 10G line card, matching Instant Access client and static links. Boundary values exercise syntax only. A parent without links is an incomplete fragment.

**Verification required**  Confirm the association in show fex detail, inventory each fabric member and verify the host ports. Test a single link failure, VLAN isolation, recovery and restoration of the original parent configuration.

### ios-instant-access-second-chassis

**Fabric extenders** · Catalyst 6500 Supervisor 2T, classic IOS 15.4SY. Verify card, VSS identity, client model, link count and software compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

Classic IOS VSS parent with eligible supervisor, supported 10G line card, matching Instant Access client and static links. Boundary values exercise syntax only. A parent without links is an incomplete fragment.

**Verification required**  Confirm the association in show fex detail, inventory each fabric member and verify the host ports. Test a single link failure, VLAN isolation, recovery and restoration of the original parent configuration.

### ios-instant-access-dual-chassis

**Fabric extenders** · Catalyst 6500 Supervisor 2T, classic IOS 15.4SY. Verify card, VSS identity, client model, link count and software compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

Classic IOS VSS parent with eligible supervisor, supported 10G line card, matching Instant Access client and static links. Boundary values exercise syntax only. A parent without links is an incomplete fragment.

**Verification required**  Confirm the association in show fex detail, inventory each fabric member and verify the host ports. Test a single link failure, VLAN isolation, recovery and restoration of the original parent configuration.

### ios-instant-access-two-clients

**Fabric extenders** · Catalyst 6500 Supervisor 2T, classic IOS 15.4SY. Verify card, VSS identity, client model, link count and software compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

Classic IOS VSS parent with eligible supervisor, supported 10G line card, matching Instant Access client and static links. Boundary values exercise syntax only. A parent without links is an incomplete fragment.

**Verification required**  Confirm the association in show fex detail, inventory each fabric member and verify the host ports. Test a single link failure, VLAN isolation, recovery and restoration of the original parent configuration.

### ios-instant-access-distinct-association

**Fabric extenders** · Catalyst 6500 Supervisor 2T, classic IOS 15.4SY. Verify card, VSS identity, client model, link count and software compatibility. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

Classic IOS VSS parent with eligible supervisor, supported 10G line card, matching Instant Access client and static links. Boundary values exercise syntax only. A parent without links is an incomplete fragment.

**Verification required**  Confirm the association in show fex detail, inventory each fabric member and verify the host ports. Test a single link failure, VLAN isolation, recovery and restoration of the original parent configuration.

### ios-instant-access-spaced-parent

**Fabric extenders** · Classic IOS Catalyst 6500 Supervisor 2T with eligible 10G ports and Instant Access clients. Match line cards, slot numbering and VSS member identity. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

VSS parent syntax variation. When present, each range selects two distinct 10G members. Port-channel and member state, including shutdown where present, must be reviewed against the intended change. Parent-only fragments cannot forward traffic.

**Verification required**  Check mapped client numbers, individual fabric ports and static membership. Verify the ordinary port group independently when present, then test isolation, link failure, restoration and rollback.

### ios-instant-access-spaced-member

**Fabric extenders** · Classic IOS Catalyst 6500 Supervisor 2T with eligible 10G ports and Instant Access clients. Match line cards, slot numbering and VSS member identity. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

VSS parent syntax variation. When present, each range selects two distinct 10G members. Port-channel and member state, including shutdown where present, must be reviewed against the intended change. Parent-only fragments cannot forward traffic.

**Verification required**  Check mapped client numbers, individual fabric ports and static membership. Verify the ordinary port group independently when present, then test isolation, link failure, restoration and rollback.

### ios-instant-access-documented-pair

**Fabric extenders** · Classic IOS Catalyst 6500 Supervisor 2T with eligible 10G ports and Instant Access clients. Match line cards, slot numbering and VSS member identity. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

VSS parent syntax variation. When present, each range selects two distinct 10G members. Port-channel and member state, including shutdown where present, must be reviewed against the intended change. Parent-only fragments cannot forward traffic.

**Verification required**  Check mapped client numbers, individual fabric ports and static membership. Verify the ordinary port group independently when present, then test isolation, link failure, restoration and rollback.

### ios-instant-access-reverse-pair

**Fabric extenders** · Classic IOS Catalyst 6500 Supervisor 2T with eligible 10G ports and Instant Access clients. Match line cards, slot numbering and VSS member identity. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

VSS parent syntax variation. When present, each range selects two distinct 10G members. Port-channel and member state, including shutdown where present, must be reviewed against the intended change. Parent-only fragments cannot forward traffic.

**Verification required**  Check mapped client numbers, individual fabric ports and static membership. Verify the ordinary port group independently when present, then test isolation, link failure, restoration and rollback.

### ios-instant-access-descriptions

**Fabric extenders** · Classic IOS Catalyst 6500 Supervisor 2T with eligible 10G ports and Instant Access clients. Match line cards, slot numbering and VSS member identity. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

VSS parent syntax variation. When present, each range selects two distinct 10G members. Port-channel and member state, including shutdown where present, must be reviewed against the intended change. Parent-only fragments cannot forward traffic.

**Verification required**  Check mapped client numbers, individual fabric ports and static membership. Verify the ordinary port group independently when present, then test isolation, link failure, restoration and rollback.

### ios-instant-access-staged-shutdown

**Fabric extenders** · Classic IOS Catalyst 6500 Supervisor 2T with eligible 10G ports and Instant Access clients. Match line cards, slot numbering and VSS member identity. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

VSS parent syntax variation. When present, each range selects two distinct 10G members. Port-channel and member state, including shutdown where present, must be reviewed against the intended change. Parent-only fragments cannot forward traffic.

**Verification required**  Check mapped client numbers, individual fabric ports and static membership. Verify the ordinary port group independently when present, then test isolation, link failure, restoration and rollback.

### ios-instant-access-mixed-ports

**Fabric extenders** · Classic IOS Catalyst 6500 Supervisor 2T with eligible 10G ports and Instant Access clients. Match line cards, slot numbering and VSS member identity. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

VSS parent syntax variation. When present, each range selects two distinct 10G members. Port-channel and member state, including shutdown where present, must be reviewed against the intended change. Parent-only fragments cannot forward traffic.

**Verification required**  Check mapped client numbers, individual fabric ports and static membership. Verify the ordinary port group independently when present, then test isolation, link failure, restoration and rollback.

### ios-instant-access-two-static-pairs

**Fabric extenders** · Classic IOS Catalyst 6500 Supervisor 2T with eligible 10G ports and Instant Access clients. Match line cards, slot numbering and VSS member identity. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

VSS parent syntax variation. When present, each range selects two distinct 10G members. Port-channel and member state, including shutdown where present, must be reviewed against the intended change. Parent-only fragments cannot forward traffic.

**Verification required**  Check mapped client numbers, individual fabric ports and static membership. Verify the ordinary port group independently when present, then test isolation, link failure, restoration and rollback.

### ios-ir800-iox-sched-vds-10

**Application hosting** · Cisco IR800 application hosting releases that support this scheduler command. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

The documented scheduler value assigns 10% of one shared core to VDS and 90% to the Guest OS. This is an older IR800 guide and does not establish support on every release.

**Verification required**  Check the active scheduler policy and confirm the VDS and Guest OS CPU shares on the target release.

### ios-ir800-iox-sched-vds-20

**Application hosting** · Cisco IR800 application hosting releases that support this scheduler command. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

The documented scheduler value assigns 20% of one shared core to VDS and 80% to the Guest OS. This is an older IR800 guide and does not establish support on every release.

**Verification required**  Check the active scheduler policy and confirm the VDS and Guest OS CPU shares on the target release.

### ios-ir800-iox-sched-vds-30

**Application hosting** · Cisco IR800 application hosting releases that support this scheduler command. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

The documented scheduler value assigns 30% of one shared core to VDS and 70% to the Guest OS. This is an older IR800 guide and does not establish support on every release.

**Verification required**  Check the active scheduler policy and confirm the VDS and Guest OS CPU shares on the target release.

### ios-ir800-iox-sched-vds-40

**Application hosting** · Cisco IR800 application hosting releases that support this scheduler command. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

The documented scheduler value assigns 40% of one shared core to VDS and 60% to the Guest OS. This is an older IR800 guide and does not establish support on every release.

**Verification required**  Check the active scheduler policy and confirm the VDS and Guest OS CPU shares on the target release.

### ios-ir800-iox-sched-vds-50

**Application hosting** · Cisco IR800 application hosting releases that support this scheduler command. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

The documented scheduler value assigns 50% of one shared core to VDS and 50% to the Guest OS. This is an older IR800 guide and does not establish support on every release.

**Verification required**  Check the active scheduler policy and confirm the VDS and Guest OS CPU shares on the target release.

### ios-ir800-iox-sched-vds-60

**Application hosting** · Cisco IR800 application hosting releases that support this scheduler command. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

The documented scheduler value assigns 60% of one shared core to VDS and 40% to the Guest OS. This is an older IR800 guide and does not establish support on every release.

**Verification required**  Check the active scheduler policy and confirm the VDS and Guest OS CPU shares on the target release.

### ios-ir800-iox-sched-vds-70

**Application hosting** · Cisco IR800 application hosting releases that support this scheduler command. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

The documented scheduler value assigns 70% of one shared core to VDS and 30% to the Guest OS. This is an older IR800 guide and does not establish support on every release.

**Verification required**  Check the active scheduler policy and confirm the VDS and Guest OS CPU shares on the target release.

### ios-ir800-iox-sched-vds-80

**Application hosting** · Cisco IR800 application hosting releases that support this scheduler command. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

The documented scheduler value assigns 80% of one shared core to VDS and 20% to the Guest OS. This is an older IR800 guide and does not establish support on every release.

**Verification required**  Check the active scheduler policy and confirm the VDS and Guest OS CPU shares on the target release.

### ios-ir800-iox-sched-vds-90

**Application hosting** · Cisco IR800 application hosting releases that support this scheduler command. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

The documented scheduler value assigns 90% of one shared core to VDS and 10% to the Guest OS. This is an older IR800 guide and does not establish support on every release.

**Verification required**  Check the active scheduler policy and confirm the VDS and Guest OS CPU shares on the target release.

### ios-ir809-iox-client-gigabit2

**Application hosting** · Cisco IR809 example. Confirm the installed software release and application hosting package. · [Reference](https://community.cisco.com/kxiwq67737/attachments/kxiwq67737/docs-iot/45/1/EI-4-IA-Test-POC.pdf#page=9)

This IR809 example disables HDM and recovery before enabling the client on GigabitEthernet2. Check platform and release behavior before use.

**Verification required**  Check HDM, client interface and recovery state, then confirm the guest client registers on the intended interface.

### ios-ir829-iox-client-gigabit5

**Application hosting** · Cisco IR829 example. Confirm the installed software release and application hosting package. · [Reference](https://community.cisco.com/t5/routing-and-sd-wan/ir829-how-to-configure-nat/td-p/3893776)

This IR829 example enables the client on GigabitEthernet5 with HDM and recovery disabled. Check platform and release behavior before use.

**Verification required**  Check HDM, client interface and recovery state, then confirm the guest client registers on the intended interface.

### ios-ir800-iox-hdm-enable

**Application hosting** · Cisco IR800 platforms and releases with supported HDM application hosting. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/b_guestos.html)

HDM enablement requires the appropriate guest application hosting package. Confirm package and release compatibility.

**Verification required**  Confirm the required package is installed and HDM becomes available as expected.

### ios-ir800-iox-recovery-implicit

**Application hosting** · Cisco IR800 application hosting releases that support IOx recovery. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/b_guestos.html)

The recovery option can automatically reinstall a guest when registration times out. This form uses the implicit five minute timeout. Confirm behavior on the target release.

**Verification required**  Verify the configured timeout and observe registration and recovery behavior in an offline lab before production use.

### ios-ir800-iox-recovery-5

**Application hosting** · Cisco IR800 application hosting releases that support IOx recovery. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/b_guestos.html)

The recovery option can automatically reinstall a guest when registration times out. This form sets a five minute timeout. Confirm behavior on the target release.

**Verification required**  Verify the configured timeout and observe registration and recovery behavior in an offline lab before production use.

### ios-ir800-iox-recovery-15

**Application hosting** · Cisco IR800 application hosting releases that support IOx recovery. Confirm the router model and software release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/b_guestos.html)

The recovery option can automatically reinstall a guest when registration times out. This form sets a fifteen minute timeout. Confirm behavior on the target release.

**Verification required**  Verify the configured timeout and observe registration and recovery behavior in an offline lab before production use.

### ios-ir800-iox-aaa-radius-local

**Application hosting** · Cisco IR800 application hosting releases with compatible AAA and RADIUS configuration. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/b_guestos.html)

This example applies a named AAA method list to IOx authentication and includes local fallback. Replace the LAB-IOX RADIUS configuration with approved lab values before use.

**Verification required**  Confirm the named method list resolves to the intended RADIUS service and local fallback, then verify IOx authentication in an offline lab.

### ios-ir809-iox-client-ipv4-ipv6

**Application hosting** · Cisco IR809 example with an internal Ethernet client interface and IPv4 DHCP pool. Confirm model-specific syntax and addressing. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/b_guestos.html)

Composite lab example for IR809. The TEST-NET /30 is documentation-only. Confirm the internal interface, address plan, DHCP behavior and release support before adapting.

**Verification required**  In an offline lab, verify interface state, IPv4 /30 connectivity, IPv6 autoconfiguration, DHCP lease and gateway, IOx registration and disabled recovery.

### ios-ir829-iox-client-ipv4-ipv6

**Application hosting** · Cisco IR829 example with an internal Ethernet client interface and IPv4 DHCP pool. Confirm model-specific syntax and addressing. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/b_guestos.html)

Composite lab example for IR829. The TEST-NET /30 is documentation-only. Confirm the internal interface, address plan, DHCP behavior and release support before adapting.

**Verification required**  In an offline lab, verify interface state, IPv4 /30 connectivity, IPv6 autoconfiguration, DHCP lease and gateway, IOx registration and disabled recovery.

### ios-gigabit-pause-both-desired

**Ethernet pause** · Catalyst 6500 running IOS 15.4SY with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_3_sy_swcg_6T/configuring_interfaces.html)

Either direction can negotiate independently. Verify the actual media and both partners before assuming support.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### ios-gigabit-pause-send-only

**Ethernet pause** · Catalyst 6500 running IOS 15.4SY with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_3_sy_swcg_6T/configuring_interfaces.html)

The port requests transmission of pause frames and ignores received pause. A peer must support the complementary directions.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### ios-gigabit-pause-receive-only

**Ethernet pause** · Catalyst 6500 running IOS 15.4SY with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_3_sy_swcg_6T/configuring_interfaces.html)

Explicit send off and receive on apply only to the specified module. Never substitute an assumed default for either setting.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### ios-gigabit-pause-send-desired

**Ethernet pause** · Catalyst 6500 running IOS 15.4SY with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_3_sy_swcg_6T/configuring_interfaces.html)

Leave local receive behavior unspecified. Negotiated transmission depends on peer advertisement.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### ios-gigabit-pause-receive-desired

**Ethernet pause** · Catalyst 6500 running IOS 15.4SY with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_3_sy_swcg_6T/configuring_interfaces.html)

Preserve negotiated reception separately from an explicit on or off. A supported full-duplex port is assumed.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### ios-gigabit-offers-one

**Port speed and duplex** · Cisco Catalyst 2960, IOS 15.2(3)E Gigabit copper port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_3_e/command/reference/cr_2960/cli3.pdf#page=74)

Assume copper RJ45 with every selected rate supported. Check the advertised set and peer capabilities before testing the negotiated rate.

**Verification required**  Confirm the saved speed list and reported partner capabilities. Test a peer with one common rate and a peer with no common rate.

### ios-gigabit-offers-two

**Port speed and duplex** · Cisco Catalyst 2960, IOS 15.2(3)E Gigabit copper port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_3_e/command/reference/cr_2960/cli3.pdf#page=74)

Assume copper RJ45 with every selected rate supported. Check the advertised set and peer capabilities before testing the negotiated rate.

**Verification required**  Confirm the saved speed list and reported partner capabilities. Test a peer with one common rate and a peer with no common rate.

### ios-gigabit-offers-three

**Port speed and duplex** · Cisco Catalyst 2960, IOS 15.2(3)E Gigabit copper port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_3_e/command/reference/cr_2960/cli3.pdf#page=74)

Assume copper RJ45 with every selected rate supported. Check the advertised set and peer capabilities before testing the negotiated rate.

**Verification required**  Confirm the saved speed list and reported partner capabilities. Test a peer with one common rate and a peer with no common rate.

### ios-rep-transit

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

Ordinary transit port at the lowest segment number. Other segment ports are outside the fragment.

**Verification required**  Check that the port joins the expected segment without an edge role.

### ios-rep-preferred

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

An internal port requests preference on the highest segment ID.

**Verification required**  Check the alternate port after a failure. Preference alone cannot prove election.

### ios-rep-edge-stp

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

An edge without the primary flag requests topology notifications to an adjacent STP network.

**Verification required**  Inspect the secondary designation and confirm a remote MAC flush on a topology change.

### ios-rep-boundary

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

One end faces equipment that does not speak REP. The local preference is explicit.

**Verification required**  Check the boundary role and forwarding on the adjacent non-REP network.

### ios-rep-boundary-primary

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

The primary edge requests change notifications on a disjoint list of other segments.

**Verification required**  Verify receipt on each named segment and absence on an unrelated segment.

### ios-rep-notify-port

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

The change notification targets a different physical port.

**Verification required**  Verify the configured destination and observe topology change notification delivery.

### ios-rep-primary-offset

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

The secondary edge is the alternate for two VLANs. Time automatic preemption after a single failure.

**Verification required**  Verify that the secondary blocks VLANs 20 and 21 after recovery. Check VLAN 22 independently.

### ios-rep-partner

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

A synthetic neighbor of the primary edge uses the same explicit link timer and VLAN list.

**Verification required**  Verify adjacency, matching link timers, and bidirectional forwarding under load.

### ios-rep-primary-preferred

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

A preferred alternate is expected elsewhere on this segment. Leave the delay at its upper bound.

**Verification required**  Confirm the elected alternate and measure the delay after restoring the failed link.

### ios-rep-primary-id

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

The 16-digit hexadecimal alternate identifier is synthetic and must be replaced with an observed port ID.

**Verification required**  Match the alternate by ID, confirm VLAN 92 is blocked there and measure the shortest automatic delay.

### ios-rep-primary-positive

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

Offset 4 counts from the primary edge. No automatic preemption is requested.

**Verification required**  Confirm which port is fourth and check the blocked VLANs after supervised manual preemption.

### ios-rep-two-edges

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

Both ring ends terminate on this switch. The administrative VLAN is explicitly selected.

**Verification required**  Read back both edge roles and test recovery after a single transit link fails.

### ios-rep-bundle

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

Apply REP to the logical trunk at the top of the documented channel range. The members are omitted.

**Verification required**  Verify member loss and total bundle loss separately while observing the alternate port.

### ios-rep-bare-id

**Cisco REP** · Catalyst 3750, IOS 15.0(2)SE · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750/swrep.html)

The Catalyst example omits the id keyword used in the syntax table. Retain that spelling for review.

**Verification required**  Check acceptance of the bare synthetic ID on this exact release and compare the displayed configuration.

### ios-10g-fiber-pause-both-on

**Lossless Ethernet** · Catalyst 6500, Cisco IOS 15.4SY, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/configuring_interfaces.html)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC.

**Verification required**  Use isolated bursts in both directions. Check each pair of transmit and receive counters and measure packet loss independently.

### ios-10g-fiber-pause-both-off

**Lossless Ethernet** · Catalyst 6500, Cisco IOS 15.4SY, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/configuring_interfaces.html)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC.

**Verification required**  Verify both administrative and operational modes. Confirm that the switch no longer sends pause when the queue fills.

### ios-10g-fiber-pause-sender

**Lossless Ethernet** · Catalyst 6500, Cisco IOS 15.4SY, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/configuring_interfaces.html)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC.

**Verification required**  Burst toward the port, then check whether transmit pause increments match the far-end receive increments.

### ios-10g-fiber-pause-receiver

**Lossless Ethernet** · Catalyst 6500, Cisco IOS 15.4SY, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/configuring_interfaces.html)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC.

**Verification required**  Send controlled pause requests from the peer. Observe the queue drain and resumed traffic on the local port.

### ios-10g-fiber-pause-send-unspecified

**Ethernet pause** · Catalyst 6500, Cisco IOS 15.4SY, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/configuring_interfaces.html)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC.

**Verification required**  Capture the existing send setting before and after enabling receive. Confirm the other direction did not change.

### ios-10g-fiber-pause-receive-unspecified

**Ethernet pause** · Catalyst 6500, Cisco IOS 15.4SY, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/configuring_interfaces.html)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC.

**Verification required**  Capture the existing receive setting before and after enabling send. Confirm the other direction did not change.

### ios-campus-vxlan-border

**VXLAN** · Catalyst 6500 IOS SY campus fabric, licensed hardware and supported Ethernet modules · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/Campus_Fabric.html)

Synthetic dual-stack combination of the guide's two border examples. The default table and BLUE have distinct instances. Both use IPv4 locators.

**Verification required**  Confirm the installed supervisor, license, source loopback, VRF isolation, map-cache and SGT handling. Capture VXLAN traffic for both endpoint families.

### ios-campus-vxlan-control

**VXLAN** · Catalyst 6500 IOS SY campus fabric, licensed hardware and supported Ethernet modules · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/Campus_Fabric.html)

Synthetic dual-stack control node. Authentication is intentionally omitted. Each IPv4 pool permits more-specific registrations and each IPv6 entry is exact.

**Verification required**  Configure authentication privately in an isolated fabric. Verify accepted registrations and rejection of a wrong instance or unauthorized more-specific prefix.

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

### iosxe-lab-c9400-sso-redundancy

**Redundancy** · Physical Catalyst 9400 with redundant supervisors, IOS XE 17.18.x · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/17-18/configuration_guide/ha/b_1718_ha_9400_cg/nonstop_forwarding_with_stateful_switchover.html)

Catalyst 9400 IOS XE 17.18.x with compatible redundant supervisor modules and matching images. Entering SSO mode reloads the standby supervisor. Use a planned isolated hardware maintenance window and verify supervisor compatibility first.

**Verification required**  show redundancy states reports configured and operational SSO after the standby supervisor finishes initializing.

### iosxe-lab-c9300-environment-traps

**Environmental alarms** · Physical Catalyst 9300 environmental monitor · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/network_management_commands.html)

Catalyst 9300 IOS XE 17.18.x. Enables environmental SNMP traps only. Configure a notification host separately and verify that the exact chassis has the relevant sensors. No community or user is included.

**Verification required**  The running configuration shows the selected environmental trap families. Sensor state and delivery require chassis hardware and an independently configured receiver.

### iosxe-lab-c9300-pause-receive

**Ethernet pause** · Physical Catalyst 9300 Ethernet interface · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_interface_characteristics.html)

Catalyst 9300 IOS XE 17.18.x physical Ethernet port. Pause capability and negotiation depend on the specific port and its peer. Use a lab link and verify the operational state.

**Verification required**  show flowcontrol interface GigabitEthernet1/0/4 and show interfaces GigabitEthernet1/0/4 report configured and operational receive flow control.

### iosxe-lab-c9300-trustsec-monitor

**TrustSec** · Physical Catalyst 9300 TrustSec SGACL monitor mode · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/cts/b_1718_cts_9300_cg/configuring_security_group_acl_policies.html)

Catalyst 9300 IOS XE 17.18.x. Enables role-based monitor mode for a synthetic policy lab. It does not configure authentication, SGT assignment, or an enforcement policy. Verify supported interfaces and policy state on the exact SKU.

**Verification required**  show cts role-based permissions reports role-based policy state when a lab policy is installed. This monitor-mode fixture alone does not enforce access policy.

### iosxe-lab-asr1000-ethernet-cfm-oam

**Ethernet OAM** · Physical ASR 1000 IOS XE 17 Ethernet CFM service edge · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m_ce-cfm-0.html)

Physical ASR 1000 IOS XE 17 service-provider EVC/CFM deployment. VLAN 120 and maintenance domain LAB are synthetic. Configure the matching service and peer MEP on the far end before expecting continuity state.

**Verification required**  show ethernet cfm maintenance-points reports configured local and remote maintenance points after the VLAN service and peer are present.

### iosxe-lab-c9300-wred-policy

**Buffers and WRED** · Physical Catalyst 9300 wired port QoS, IOS XE 17.18.x · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/qos/b_1718_qos_9300_cg/configuring_weighted_random_early_detection.html)

Catalyst 9300 IOS XE 17.18.x wired egress queue and supported policy-map configuration. DSCP AF11 thresholds are synthetic and hardware queue limits vary by interface and ASIC. Apply only on an isolated test port with matching class policy.

**Verification required**  show policy-map interface GigabitEthernet1/0/5 reports the policy attachment and WRED counters. Confirm queue and threshold programming against the specific hardware.

### iosxe-c9300-monitor-interval

**Optics and PHY** · Catalyst 9300, IOS XE 17.13, DOM-capable transceivers · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-13/command_reference/b_1713_9300_cr/interface_and_hardware_commands.pdf#page=68)

Sensor availability and range depend on the module and cage. This command sets polling for the entire transceiver type.

**Verification required**  Check running configuration and compare actual optical monitoring timestamps against the configured cadence.

### iosxe-asr-cgn-mode

**Carrier-grade NAT** · Cisco ASR 1000, IOS XE 16, CGN-enabled platform · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-16/nat-xe-16-book/iadnat-cgn.html)

Global mode fragment only. Pools, inside subscribers, logging and translations are separate prerequisites. Treat changes of NAT mode as disruptive.

**Verification required**  Verify the CGN setting and observe address and port allocations for multiple test subscribers sharing one public pool.

### iosxe-c9500-sdm-core

**TCAM and hardware profiles** · Supported Catalyst 9500 variant, IOS XE 17.13.x · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-13/configuration_guide/sys_mgmt/b_1713_sys_mgmt_9500_cg.pdf#page=158)

Only select the core template on the listed SKUs. Verify activation and reload requirements before resource testing.

**Verification required**  Compare the active template and allocated route and ACL entries against the model-specific core profile.

### iosxe-c9500-sdm-nat

**Device resource behavior** · NAT template capable Catalyst 9500, IOS XE 17.13.x · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-13/configuration_guide/sys_mgmt/b_1713_sys_mgmt_9500_cg.pdf#page=158)

This is an alternative to the core template. Hardware allocation changes and activation may require a reload. Check Network Advantage and the exact model. Exclude C9500X for this standard NAT template.

**Verification required**  Confirm the active template and measure simultaneous translation, route and ACL use within the verified lab limits.

### iosxe-c9500-receive-pause

**Lossless Ethernet** · Cisco Catalyst 9500, IOS XE 17.12, eligible flow-control port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-12/configuration_guide/int_hw/b_1712_int_and_hw_9500_cg/configuring_interface_characteristics.html)

Global receive pause is one aspect of a lossless design. This does not imply PFC, DCBX, protected traffic classes or zero loss.

**Verification required**  Check negotiated pause and receive counters on this SKU, then determine separately whether priority-based pause is supported.

### iosxe-c9300-combined-negotiation

**Port speed and duplex** · Catalyst 9300 IOS XE 17.18.x and compatible copper media. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_interface_characteristics.html)

The combined syntax orders speed before duplex and autoneg. A peer must offer the requested rate.

**Verification required**  Inspect the retained command and negotiated rate on both ends. Confirm that no duplex mismatch counters grow.

### iosxe-c9300-legacy-cli-full

**Port speed and duplex** · Catalyst 9300 IOS XE 17.18.x copper port with a fixed-rate lab partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_interface_characteristics.html)

A partner set to the identical rate and duplex is available on this isolated link.

**Verification required**  Read back both commands and verify operational speed and duplex against the peer before a traffic check.

### iosxe-c9300-dom-minimum

**Optics and PHY** · Catalyst 9300 IOS XE 17.13.x with optical modules that implement DOM. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-13/command_reference/b_1713_9300_cr/interface_and_hardware_commands.pdf#page=68)

The configured minimum is in seconds. Monitoring a synthetic guest cannot establish that fresh readings are collected.

**Verification required**  Check timestamps across multiple collections, then compare temperature and optical power readings with the module diagnostics.

### iosxe-poe-static-reservation

**PoE** · Catalyst 9300 UPOE Ethernet port, autonomous IOS XE 17.18 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_poe.pdf#page=9)

Maximum in milliwatts on a suitably rated port. Static reservation affects the shared budget before a powered device connects. The policing choice requests logging.

**Verification required**  Check switch headroom with both supplies and one supply. Confirm reservation and show power inline police on an approved test port. Use a calibrated load for any enforcement test.

### iosxe-poe-auto-policing

**PoE** · Catalyst 9300 UPOE Ethernet port, autonomous IOS XE 17.18 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_poe.pdf#page=9)

The test port can deliver at least 15400 mW. The policing action can interrupt power and data service. This fixture belongs only on an isolated load bench.

**Verification required**  Confirm administrative and negotiated limits, detection, overdraw handling and manual recovery with an approved fixture. Record downtime.

### iosxe-poe-unused-port

**PoE** · Catalyst 9300 UPOE Ethernet port, autonomous IOS XE 17.18 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_poe.pdf#page=9)

The example targets an unused, disconnected physical port. This command cuts power and disables detection. Do not use on an attached powered endpoint.

**Verification required**  Verify administrative mode with show power inline. Inspect port state and logs on the disconnected port before restoring the test baseline.

### iosxe-c9300-ptp-e2e-transparent

**PTP and SyncE** · Physical Catalyst 9300 PTP-capable SKU and Layer 2 Ethernet port, IOS XE 17.15 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/lyr2/b_1715_lyr2_9300_cg/configuring_precision_time_protocol__ptp_.html)

Cisco IOS XE 17.15 Catalyst 9300, PTP-capable model and physical Layer 2 port. The global PTP mode applies to switch ports, so review all affected ports before deployment. Transparent clock mode is unsupported on native Layer 3 and EtherChannel interfaces. inter-VLAN transparent-clock operation is unsupported.

**Verification required**  Confirm global mode and domain in running configuration, then inspect PTP port state and corrected residence-time behavior with a compatible connected clock.

### iosxe-c9300-ptp-boundary-delay

**PTP and SyncE** · Catalyst 9300 IOS XE 17.15 with PTP-capable ports and compatible time source · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/lyr2/b_1715_lyr2_9300_cg/configuring_precision_time_protocol__ptp_.html)

An autonomous Catalyst 9300 uses the default PTP profile. The two Layer 2 Ethernet ports are configured explicitly. Global enablement may affect other ports. Verify the image supports this clock mode and domain.

**Verification required**  Verify clock mode and port state. Check PTP on the selected interface, absence of local participation on the excluded port, and time error under traffic using an independent reference.

### iosxe-c9300-ptp-p2p-transparent

**PTP and SyncE** · Catalyst 9300 IOS XE 17.15 with PTP-capable ports and compatible time source · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/lyr2/b_1715_lyr2_9300_cg/configuring_precision_time_protocol__ptp_.html)

An autonomous Catalyst 9300 uses the default PTP profile. The two Layer 2 Ethernet ports are configured explicitly. Global enablement may affect other ports. Verify the image supports this clock mode and domain.

**Verification required**  Verify clock mode and port state. Check PTP on the selected interface, absence of local participation on the excluded port, and time error under traffic using an independent reference.

### iosxe-c9300-breakout-port1-variant

**Breakout and lanes** · Cisco Catalyst 9300 with C9300-NM-2Q dual-mode uplinks, IOS XE 17.14 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-14/configuration_guide/int_hw/b_1714_int_and_hw_9300_cg.pdf#page=24)

Single uplink on the C9300-NM-2Q. Confirm the parent port and switch number against the physical chassis before use.

**Verification required**  Check child interface enumeration, parent port state, optics and forwarding on each lane after the required hardware change.

### iosxe-c9300x-nm4c-breakout

**Breakout and lanes** · Catalyst 9300X with C9300X-NM-4C, IOS XE 17.14 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-14/configuration_guide/int_hw/b_1714_int_and_hw_9300_cg.pdf#page=24)

Range inferred from the module-specific port limit. Requires compatible 40G optics. The guide excludes 100G QSFP breakout on this module.

**Verification required**  Check child interface enumeration, parent port state, optics and forwarding on each lane after the required hardware change.

### iosxe-c9300-breakout-stack

**Breakout and lanes** · Cisco Catalyst 9300 with C9300-NM-2Q dual-mode uplinks, IOS XE 17.14 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-14/configuration_guide/int_hw/b_1714_int_and_hw_9300_cg.pdf#page=24)

Each stack member has two eligible uplinks. The same port number on different members names distinct interfaces.

**Verification required**  Check child interface enumeration, parent port state, optics and forwarding on each lane after the required hardware change.

### iosxe-c9300-trustsec-monitor-all

**TrustSec** · Physical Catalyst 9300 TrustSec SGACL monitor mode · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/cts/b_1718_cts_9300_cg/configuring_security_group_acl_policies.html)

Procedure step 3 uses all. The worked example uses enable. Confirm command availability and readback on the target build before treating them as equivalent. Requires TrustSec and counters enabled.

**Verification required**  Inspect the running configuration and show cts role-based permissions with controlled test groups. Verify the monitored state and counters independently of policy enforcement.

### iosxe-c9300-envmon-selected-variant

**Environmental alarms** · Physical Catalyst 9300 environmental monitor · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/network_management_commands.html)

Catalyst 9300 IOS XE 17.18.x. Selects environmental shutdown and power-supply notifications. Configure a receiver separately and check the exact chassis sensors.

**Verification required**  The running configuration should retain the two selected envmon event names.

### iosxe-stackwise-virtual-domain-pair

**Chassis and stacking** · Catalyst 9600 with compatible StackWise Virtual supervisor and IOS XE release · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/ha/svl/svl-configuration-guide/configuring_cisco_stackwise_virtual.html)

Both physical switches require a consistent domain. The links, dual-active detection, compatible supervisors, software and reload are independent prerequisites.

**Verification required**  Check the peer domain, dual-active detection and virtual link status, then verify recovery after an isolated event.

### iosxe-c9500-40x-svl-dad-switch-1

**Chassis and stacking** · Cisco Catalyst C9500-40X fixed 10G ports. Check software support against the release-specific StackWise Virtual guide. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan-cloud-onramp-for-colocation/solution-user-guide/cisco-sdwan-cloud-onramp-colocation-solution-guide-20-8.pdf#page=68)

Modeled as autonomous Catalyst switch configuration. The Cloud OnRamp example has domain 10 and link 1. Port positions and switch numbers are synthetic peer assignments. Verify exact model, port compatibility, cabling, supported speeds and reload plan.

**Verification required**  show stackwise-virtual link lists TenGigabitEthernet1/0/38 and TenGigabitEthernet1/0/39 under SVL 1. show stackwise-virtual dual-active-detection lists TenGigabitEthernet1/0/40.

### iosxe-c9500-40x-svl-dad-switch-2

**Chassis and stacking** · Cisco Catalyst C9500-40X fixed 10G ports. Check software support against the release-specific StackWise Virtual guide. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/command_reference/b_1718_9500_cr/high_availability_commands.html)

Modeled as autonomous Catalyst switch configuration. The Cloud OnRamp example has domain 10 and link 1. Port positions and switch numbers are synthetic peer assignments. Verify exact model, port compatibility, cabling, supported speeds and reload plan.

**Verification required**  show stackwise-virtual link lists TenGigabitEthernet2/0/38 and TenGigabitEthernet2/0/39 under SVL 1. show stackwise-virtual dual-active-detection lists TenGigabitEthernet2/0/40.

### iosxe-c9500-svl-link-id-255-dad

**Chassis and stacking** · Cisco Catalyst 9500 C9500-40X with a supported 40G uplink module and fixed 10G port, IOS XE 17.13 or later. A single switch member only. · [Reference](https://www.cisco.com/c/en/us/products/collateral/switches/catalyst-9500-series-switches/catalyst-migration-4500x-6880x-to-9500-switches.html)

This synthetic boundary case exercises the documented upper per-interface SVL identifier. SVL identifier and global domain ID are separate settings. The DAD interface is distinct from the SVL interface.

**Verification required**  show stackwise-virtual link reports FortyGigabitEthernet1/1/1 as an SVL port. show stackwise-virtual dual-active-detection reports TenGigabitEthernet1/0/40 as DAD.

### iosxe-resources-distribution

**TCAM and hardware profiles** · Catalyst 9500 with IOS XE 17.13.x, excluding C9500X · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-13/configuration_guide/sys_mgmt/b_1713_sys_mgmt_9500_cg.pdf#page=158)

Use a standard distribution profile only on a supported base or High Performance model. The Catalyst 9500X does not offer this standard template.

**Verification required**  Verify preferred and active profiles separately and check post-reload FIB and ACL allocations against the actual model and licensed features.

### iosxe-cnim-8t-storm-broadcast

**Storm control** · Autonomous Catalyst 8300 with C-NIM-8T on a physical LAN switch port. IOS XE 17.11.1 is the module introduction baseline. Verify the exact software train, slot and port mode. This is not a managed-device template. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html)

Synthetic percentages of the negotiated Ethernet port rate. The two levels request distinct suppression and recovery thresholds. The command synopsis uses storm-control action. Confirm its spelling and the effective values on this release.

**Verification required**  Use an isolated port with console recovery. Confirm the installed module, port speed and Layer 2 mode, then compare readback and counters below and above both thresholds for broadcast. Check notification delivery and recovery without disrupting unrelated traffic.

### iosxe-cnim-8t-storm-multicast

**Storm control** · Autonomous Catalyst 8300 with C-NIM-8T on a physical LAN switch port. IOS XE 17.11.1 is the module introduction baseline. Verify the exact software train, slot and port mode. This is not a managed-device template. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html)

Synthetic percentages of the negotiated Ethernet port rate. The two levels request distinct suppression and recovery thresholds. The command synopsis uses storm-control action. Confirm its spelling and the effective values on this release.

**Verification required**  Use an isolated port with console recovery. Confirm the installed module, port speed and Layer 2 mode, then compare readback and counters below and above both thresholds for multicast. Check notification delivery and recovery without disrupting unrelated traffic.

### iosxe-cnim-8t-storm-unicast

**Storm control** · Autonomous Catalyst 8300 with C-NIM-8T on a physical LAN switch port. IOS XE 17.11.1 is the module introduction baseline. Verify the exact software train, slot and port mode. This is not a managed-device template. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html)

Synthetic percentages of the negotiated Ethernet port rate. The two levels request distinct suppression and recovery thresholds. The command synopsis uses storm-control action. Confirm its spelling and the effective values on this release.

**Verification required**  Use an isolated port with console recovery. Confirm the installed module, port speed and Layer 2 mode, then compare readback and counters below and above both thresholds for unicast. Check the shutdown indication and documented port recovery procedure with an out-of-band path. Do not exercise on a shared uplink.

### iosxe-macsec-fallback-a

**MACsec forwarding** · Catalyst 9500 IOS XE 17.18, point-to-point Ethernet with PSK on a MACsec-capable network port. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html)

Provide matching keys outside this fixture. Use a distinct fallback chain with one infinite-lifetime key and a CKN distinct from every primary CKN. Exclude EVC, point-to-multipoint and SAP.

**Verification required**  Compare with the opposite fallback case. Check protected frames both ways on primary, then verify fallback after controlled primary mismatch. Check for cleartext leakage with neither key valid. Restore primary and confirm recovery and counters on both devices.

### iosxe-macsec-fallback-b

**MACsec forwarding** · Catalyst 9500 IOS XE 17.18, point-to-point Ethernet with PSK on a MACsec-capable network port. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html)

Provide matching keys outside this fixture. Use a distinct fallback chain with one infinite-lifetime key and a CKN distinct from every primary CKN. Exclude EVC, point-to-multipoint and SAP.

**Verification required**  Compare with the opposite fallback case. Check protected frames both ways on primary, then verify fallback after controlled primary mismatch. Check for cleartext leakage with neither key valid. Restore primary and confirm recovery and counters on both devices.

### iosxe-c9600-pref64-well-known

**PREF64 router advertisements** · Catalyst 9600, IOS XE 17.11.1, eligible routed Ethernet port or SVI · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-11/release_notes/ol-17-11-9600/whats_new_in_cisco_ios_dublin_1711x.html)

Release notes document the command. This interface choice and RFC 8781 prefix are offline test inputs. Confirm support, IPv6 routing, RA activation and translator availability.

**Verification required**  Check that the running interface retains 64:ff9b::/96. Capture an ICMPv6 RA on an isolated client and verify option 38, prefix length, value and scaled lifetime. Verify translation separately.

### iosxe-c9600-pref64-prefix-96

**PREF64 router advertisements** · Catalyst 9600, IOS XE 17.11.1, eligible routed Ethernet port or SVI · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-11/release_notes/ol-17-11-9600/whats_new_in_cisco_ios_dublin_1711x.html)

Release notes document the command. This interface choice and RFC 8781 prefix are offline test inputs. Confirm support, IPv6 routing, RA activation and translator availability.

**Verification required**  Check that the running interface retains 2001:db8:96::/96. Capture an ICMPv6 RA on an isolated client and verify option 38, prefix length, value and scaled lifetime. Verify translation separately.

### iosxe-c9600-pref64-prefix-64

**PREF64 router advertisements** · Catalyst 9600, IOS XE 17.11.1, eligible routed Ethernet port or SVI · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-11/release_notes/ol-17-11-9600/whats_new_in_cisco_ios_dublin_1711x.html)

Release notes document the command. This interface choice and RFC 8781 prefix are offline test inputs. Confirm support, IPv6 routing, RA activation and translator availability.

**Verification required**  Check that the running interface retains 2001:db8:64::/64. Capture an ICMPv6 RA on an isolated client and verify option 38, prefix length, value and scaled lifetime. Verify translation separately.

### iosxe-c9600-pref64-prefix-56

**PREF64 router advertisements** · Catalyst 9600, IOS XE 17.11.1, eligible routed Ethernet port or SVI · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-11/release_notes/ol-17-11-9600/whats_new_in_cisco_ios_dublin_1711x.html)

Release notes document the command. This interface choice and RFC 8781 prefix are offline test inputs. Confirm support, IPv6 routing, RA activation and translator availability.

**Verification required**  Check that the running interface retains 2001:db8:56:700::/56. Capture an ICMPv6 RA on an isolated client and verify option 38, prefix length, value and scaled lifetime. Verify translation separately.

### iosxe-c9600-pref64-prefix-48

**PREF64 router advertisements** · Catalyst 9600, IOS XE 17.11.1, eligible routed Ethernet port or SVI · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-11/release_notes/ol-17-11-9600/whats_new_in_cisco_ios_dublin_1711x.html)

Release notes document the command. This interface choice and RFC 8781 prefix are offline test inputs. Confirm support, IPv6 routing, RA activation and translator availability.

**Verification required**  Check that the running interface retains 2001:db8:48::/48. Capture an ICMPv6 RA on an isolated client and verify option 38, prefix length, value and scaled lifetime. Verify translation separately.

### iosxe-c9600-pref64-prefix-40

**PREF64 router advertisements** · Catalyst 9600, IOS XE 17.11.1, eligible routed Ethernet port or SVI · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-11/release_notes/ol-17-11-9600/whats_new_in_cisco_ios_dublin_1711x.html)

Release notes document the command. This interface choice and RFC 8781 prefix are offline test inputs. Confirm support, IPv6 routing, RA activation and translator availability.

**Verification required**  Check that the running interface retains 2001:db8:2500::/40. Capture an ICMPv6 RA on an isolated client and verify option 38, prefix length, value and scaled lifetime. Verify translation separately.

### iosxe-c9600-pref64-prefix-32

**PREF64 router advertisements** · Catalyst 9600, IOS XE 17.11.1, eligible routed Ethernet port or SVI · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-11/release_notes/ol-17-11-9600/whats_new_in_cisco_ios_dublin_1711x.html)

Release notes document the command. This interface choice and RFC 8781 prefix are offline test inputs. Confirm support, IPv6 routing, RA activation and translator availability.

**Verification required**  Check that the running interface retains 2001:db8::/32. Capture an ICMPv6 RA on an isolated client and verify option 38, prefix length, value and scaled lifetime. Verify translation separately.

### iosxe-cgn-pap-on

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-i3.html)

Pair each subscriber with a public address. No explicit subscriber limit or port block is supplied.

**Verification required**  In a disposable lab compare the saved pooling setting and subscriber translations before and after the change. Check for cleared sessions.

### iosxe-cgn-pap-off

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-i3.html)

Explicitly remove address pairing. A change can invalidate existing NAT sessions.

**Verification required**  In a disposable lab compare the saved pooling setting and subscriber translations before and after the change. Check for cleared sessions.

### iosxe-cgn-pap-limit-only

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-i3.html)

Apply a subscriber limit without selecting bulk port allocation.

**Verification required**  In a disposable lab compare the saved pooling setting and subscriber translations before and after the change. Check for cleared sessions.

### iosxe-cgn-bpa-defaults

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Request port blocks with no explicit sizing. The mode is unknown in this excerpt.

**Verification required**  Verify CGN mode first, then record assigned blocks and effective defaults on the exact release.

### iosxe-cgn-bpa-single

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Request a single block per subscriber. Keep block size implicit and choose contiguous ports.

**Verification required**  Exercise a second allocation after exhaustion and verify that no additional set is allocated to the same subscriber.

### iosxe-cgn-bpa-limit-30

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Explicit limit, size and step exercise the documented range. Capacity depends on reserved ports and the platform.

**Verification required**  Compare subscriber count, block size and spacing to the observed external port assignments. Verify exhaustion handling in isolation.

### iosxe-cgn-bpa-limit-60

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Explicit limit, size and step exercise the documented range. Capacity depends on reserved ports and the platform.

**Verification required**  Compare subscriber count, block size and spacing to the observed external port assignments. Verify exhaustion handling in isolation.

### iosxe-cgn-bpa-limit-120

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Explicit limit, size and step exercise the documented range. Capacity depends on reserved ports and the platform.

**Verification required**  Compare subscriber count, block size and spacing to the observed external port assignments. Verify exhaustion handling in isolation.

### iosxe-cgn-bpa-limit-250

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Explicit limit, size and step exercise the documented range. Capacity depends on reserved ports and the platform.

**Verification required**  Compare subscriber count, block size and spacing to the observed external port assignments. Verify exhaustion handling in isolation.

### iosxe-cgn-bpa-limit-500

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Explicit limit, size and step exercise the documented range. Capacity depends on reserved ports and the platform.

**Verification required**  Compare subscriber count, block size and spacing to the observed external port assignments. Verify exhaustion handling in isolation.

### iosxe-cgn-bpa-limit-1000

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Explicit limit, size and step exercise the documented range. Capacity depends on reserved ports and the platform.

**Verification required**  Compare subscriber count, block size and spacing to the observed external port assignments. Verify exhaustion handling in isolation.

### iosxe-cgn-bpa-pool-export

**Carrier-grade NAT** · Autonomous Cisco IOS XE on ASR 1000, verify release and forwarding hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Synthetic subscriber ACL, public pool and version 9 collector. The collector and test clients must be isolated.

**Verification required**  Check both interface roles and the pool match. Compare port block allocation and release with version 9 events at the collector.

### iosxe-gigabit-pause-both-desired

**Ethernet pause** · Catalyst 4500 running autonomous IOS XE 3.11.xE with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/command/reference/xe-311-cmd/ch2a_ins.html)

Either direction can negotiate independently. Verify the actual media and both partners before assuming support.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### iosxe-gigabit-pause-send-only

**Ethernet pause** · Catalyst 4500 running autonomous IOS XE 3.11.xE with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/command/reference/xe-311-cmd/ch2a_ins.html)

The port requests transmission of pause frames and ignores received pause. A peer must support the complementary directions.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### iosxe-gigabit-pause-receive-only

**Ethernet pause** · Catalyst 4500 running autonomous IOS XE 3.11.xE with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/command/reference/xe-311-cmd/ch2a_ins.html)

Explicit send off and receive on apply only to the specified module. Never substitute an assumed default for either setting.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### iosxe-gigabit-pause-send-desired

**Ethernet pause** · Catalyst 4500 running autonomous IOS XE 3.11.xE with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/command/reference/xe-311-cmd/ch2a_ins.html)

Leave local receive behavior unspecified. Negotiated transmission depends on peer advertisement.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### iosxe-gigabit-pause-receive-desired

**Ethernet pause** · Catalyst 4500 running autonomous IOS XE 3.11.xE with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/command/reference/xe-311-cmd/ch2a_ins.html)

Preserve negotiated reception separately from an explicit on or off. A supported full-duplex port is assumed.

**Verification required**  Compare the saved commands with administrative and operational pause settings at both ends. Record receive and transmit counter changes for each direction under controlled load, then restore the original settings.

### iosxe-gigabit-offers-one

**Port speed and duplex** · Cisco Catalyst 9400, IOS XE 26.x copper port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/26-x/command_reference/b_26x_9400_cr/interface_and_hardware_commands.html)

Assume copper RJ45 with every selected rate supported. Check the advertised set and peer capabilities before testing the negotiated rate.

**Verification required**  Confirm the saved speed list and reported partner capabilities. Test a peer with one common rate and a peer with no common rate.

### iosxe-gigabit-offers-two

**Port speed and duplex** · Cisco Catalyst 9400, IOS XE 26.x copper port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/26-x/command_reference/b_26x_9400_cr/interface_and_hardware_commands.html)

Assume copper RJ45 with every selected rate supported. Check the advertised set and peer capabilities before testing the negotiated rate.

**Verification required**  Confirm the saved speed list and reported partner capabilities. Test a peer with one common rate and a peer with no common rate.

### iosxe-gigabit-offers-three

**Port speed and duplex** · Cisco Catalyst 9400, IOS XE 26.x copper port · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/26-x/command_reference/b_26x_9400_cr/interface_and_hardware_commands.html)

Assume copper RJ45 with every selected rate supported. Check the advertised set and peer capabilities before testing the negotiated rate.

**Verification required**  Confirm the saved speed list and reported partner capabilities. Test a peer with one common rate and a peer with no common rate.

### iosxe-rep-transit

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

Ordinary transit port at the lowest segment number. Other segment ports are outside the fragment.

**Verification required**  Check that the port joins the expected segment without an edge role.

### iosxe-rep-preferred

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

An internal port requests preference on the highest segment ID.

**Verification required**  Check the alternate port after a failure. Preference alone cannot prove election.

### iosxe-rep-edge-stp

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

An edge without the primary flag requests topology notifications to an adjacent STP network.

**Verification required**  Inspect the secondary designation and confirm a remote MAC flush on a topology change.

### iosxe-rep-boundary

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

One end faces equipment that does not speak REP. The local preference is explicit.

**Verification required**  Check the boundary role and forwarding on the adjacent non-REP network.

### iosxe-rep-boundary-primary

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

The primary edge requests change notifications on a disjoint list of other segments.

**Verification required**  Verify receipt on each named segment and absence on an unrelated segment.

### iosxe-rep-notify-port

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

The change notification targets a different physical port.

**Verification required**  Verify the configured destination and observe topology change notification delivery.

### iosxe-rep-primary-offset

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

The secondary edge is the alternate for two VLANs. Time automatic preemption after a single failure.

**Verification required**  Verify that the secondary blocks VLANs 20 and 21 after recovery. Check VLAN 22 independently.

### iosxe-rep-partner

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

A synthetic neighbor of the primary edge uses the same explicit link timer and VLAN list.

**Verification required**  Verify adjacency, matching link timers, and bidirectional forwarding under load.

### iosxe-rep-primary-preferred

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

A preferred alternate is expected elsewhere on this segment. Leave the delay at its upper bound.

**Verification required**  Confirm the elected alternate and measure the delay after restoring the failed link.

### iosxe-rep-primary-id

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

The 16-digit hexadecimal alternate identifier is synthetic and must be replaced with an observed port ID.

**Verification required**  Match the alternate by ID, confirm VLAN 92 is blocked there and measure the shortest automatic delay.

### iosxe-rep-primary-positive

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

Offset 4 counts from the primary edge. No automatic preemption is requested.

**Verification required**  Confirm which port is fourth and check the blocked VLANs after supervised manual preemption.

### iosxe-rep-two-edges

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

Both ring ends terminate on this switch. The administrative VLAN is explicitly selected.

**Verification required**  Read back both edge roles and test recovery after a single transit link fails.

### iosxe-rep-append-vlans

**Cisco REP** · Standalone IOS XE 17.x with a REP-capable Ethernet switch port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-cfg-rep.html)

IOS XE appends nonoverlapping VLANs for the same alternate port.

**Verification required**  Confirm that all four VLANs are present on the alternate and the intervening VLANs are unaffected.

### iosxe-rep-fast-timers

**Cisco REP** · Catalyst 9400, IOS XE 17.13, REP link status layer timers · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/17-13/command_reference/b_1713_9400_cr/layer_2_3_commands.pdf#page=55)

Synthetic fast timers on a supported platform. Verify both ends and observe CPU load before introducing failures.

**Verification required**  Read back retries before the age timer and measure fault detection during a controlled single-link loss.

### iosxe-sdr-tls-site

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/command/reference/sd-routing-cr-book/m-sd-routing-enterprise-security-ssl-proxy-yang-commands.html)

Synthetic SD-Routing enrollment and proxy blocks follow the qualified device example with aligned columns. Substitute laboratory references only. No Manager policy is included.

**Verification required**  Compare both sections of the Manager preview and the device's SD-Routing running configuration. Confirm the intended site and uplink before reviewing proxy status.

### iosxe-sdr-tls-signer

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/command/reference/sd-routing-cr-book/m-sd-routing-enterprise-security-ssl-proxy-yang-commands.html)

A local signing label matches the trustpoint declaration. The device file and signing certificate remain external dependencies.

**Verification required**  Verify the trustpoint identity and installed bundle using authorized metadata. Never export key or certificate contents.

### iosxe-sdr-tls-wan-down

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/command/reference/sd-routing-cr-book/m-sd-routing-enterprise-security-ssl-proxy-yang-commands.html)

An explicitly disabled onboarding interface must remain visible even when the proxy is enabled.

**Verification required**  Check interface state and management reachability independently. Do not infer enrollment from a template name.

### iosxe-sdr-tls-validator-ip

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 26.x enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/26-x/sd-routing-onboard-routing-devices-to-sd-wan-manager.html)

The 26.x onboarding guide supplies the validator address and port spellings. An accompanying proxy setting alone cannot establish activation.

**Verification required**  Compare the address, transport port and WAN selection with the assigned onboarding profile. Verify the activation state separately.

### iosxe-sdr-tls-validator-name

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 26.x enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/26-x/sd-routing-onboard-routing-devices-to-sd-wan-manager.html)

The hostname identifies the validator. The CA policy and proxy exceptions are omitted from this fragment.

**Verification required**  Check the WAN resolver path and the correct validator identity in Manager. Review the missing proxy policy.

### iosxe-sdr-tls-activation

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/command/reference/sd-routing-cr-book/m-sd-routing-enterprise-security-ssl-proxy-yang-commands.html)

Explicit activation does not select traffic, prove enrollment or identify a signing certificate.

**Verification required**  Compare the activation setting with Manager policy and show sslproxy status. Keep intercepted traffic out of the test.

### iosxe-sdr-tls-failure-open

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

The proxy's failure action is independent of the UTD engine's own setting.

**Verification required**  Review potential traffic bypass with the service owner and confirm the selected value on the enrolled router.

### iosxe-sdr-tls-failure-close

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

The proxy's failure action is independent of the UTD engine's own setting.

**Verification required**  Review potential traffic loss with the service owner and confirm the selected value on the enrolled router.

### iosxe-sdr-tls-issuer-1024

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

Metadata for an external signer only. Filenames and lifetime values are synthetic. This historical modulus is a review case only.

**Verification required**  Compare the label, file location, modulus, curve and lifetime in days with the signing profile. Confirm actual issuer status separately.

### iosxe-sdr-tls-issuer-2048

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

Metadata for an external signer only. Filenames and lifetime values are synthetic. The referenced files are absent.

**Verification required**  Compare the label, file location, modulus, curve and lifetime in days with the signing profile. Confirm actual issuer status separately.

### iosxe-sdr-tls-issuer-4096

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

Metadata for an external signer only. Filenames and lifetime values are synthetic. The referenced files are absent.

**Verification required**  Compare the label, file location, modulus, curve and lifetime in days with the signing profile. Confirm actual issuer status separately.

### iosxe-sdr-tls-floor-10

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

The proxy has an explicit protocol floor. Older protocol versions are included for recognition and review only.

**Verification required**  Confirm the exact release's supported protocol floor and both unsupported-traffic actions against the saved policy.

### iosxe-sdr-tls-floor-11

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

The proxy has an explicit protocol floor. Older protocol versions are included for recognition and review only.

**Verification required**  Confirm the exact release's supported protocol floor and both unsupported-traffic actions against the saved policy.

### iosxe-sdr-tls-floor-12

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

The proxy has an explicit protocol floor. Older protocol versions are included for recognition and review only.

**Verification required**  Confirm the exact release's supported protocol floor and both unsupported-traffic actions against the saved policy.

### iosxe-sdr-tls-ocsp

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

The Manager guide describes the unknown revocation result. The unknown-status CLI spelling is inferred from Cisco's related SSL proxy reference and needs SD-Routing readback.

**Verification required**  Compare all three outcomes and the OCSP selection in Manager preview and device configuration. Verify the status responder independently.

### iosxe-sdr-tls-exceptions

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/command/reference/sd-routing-cr-book/m-sd-routing-enterprise-security-ssl-proxy-yang-commands.html)

A deliberately permissive example preserves certificate exceptions for review. It is unsuitable as an approval or default policy.

**Verification required**  Flag the revocation and exception settings for consent and trust review. Check that no output chooses a different action automatically.

### iosxe-sdr-tls-independent-actions

**TLS inspection** · Catalyst 8000V or 8300, autonomous IOS XE 17.14.1a or later enrolled in Cisco SD-Routing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

Different certificate outcomes must survive independent selection. No traffic or certificate material is used.

**Verification required**  Compare each certificate decision in the preview. Confirm exceptions have been explicitly authorized.

### iosxe-10g-fiber-pause-both-on

**Lossless Ethernet** · Catalyst 4500, standalone IOS XE 3.11.xE, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/configuration/guide/xe-311-cg.pdf#page=466)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC. The 4500 guide describes 10G defaults and shows both directions active. Applying the send command on this module still needs device confirmation.

**Verification required**  Use isolated bursts in both directions. Check each pair of transmit and receive counters and measure packet loss independently.

### iosxe-10g-fiber-pause-both-off

**Lossless Ethernet** · Catalyst 4500, standalone IOS XE 3.11.xE, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/configuration/guide/xe-311-cg.pdf#page=466)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC. The 4500 guide describes 10G defaults and shows both directions active. Applying the send command on this module still needs device confirmation.

**Verification required**  Verify both administrative and operational modes. Confirm that the switch no longer sends pause when the queue fills.

### iosxe-10g-fiber-pause-sender

**Lossless Ethernet** · Catalyst 4500, standalone IOS XE 3.11.xE, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/configuration/guide/xe-311-cg.pdf#page=466)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC. The 4500 guide describes 10G defaults and shows both directions active. Applying the send command on this module still needs device confirmation.

**Verification required**  Burst toward the port, then check whether transmit pause increments match the far-end receive increments.

### iosxe-10g-fiber-pause-receiver

**Lossless Ethernet** · Catalyst 4500, standalone IOS XE 3.11.xE, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/configuration/guide/xe-311-cg.pdf#page=466)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC. The 4500 guide describes 10G defaults and shows both directions active. Applying the send command on this module still needs device confirmation.

**Verification required**  Send controlled pause requests from the peer. Observe the queue drain and resumed traffic on the local port.

### iosxe-10g-fiber-pause-send-unspecified

**Ethernet pause** · Catalyst 4500, standalone IOS XE 3.11.xE, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/configuration/guide/xe-311-cg.pdf#page=466)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC. The 4500 guide describes 10G defaults and shows both directions active. Applying the send command on this module still needs device confirmation.

**Verification required**  Capture the existing send setting before and after enabling receive. Confirm the other direction did not change.

### iosxe-10g-fiber-pause-receive-unspecified

**Ethernet pause** · Catalyst 4500, standalone IOS XE 3.11.xE, fixed-rate 10G fiber Ethernet port · [Reference](https://www.cisco.com/c/dam/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/configuration/guide/xe-311-cg.pdf#page=466)

IEEE 802.3x pause applies to the entire link. Only explicit directions are requested. Verify the exact optic and line card. This does not configure PFC. The 4500 guide describes 10G defaults and shows both directions active. Applying the send command on this module still needs device confirmation.

**Verification required**  Capture the existing receive setting before and after enabling send. Confirm the other direction did not change.

### iosxe-appnav-reload-delay

**Application optimization** · Autonomous CSR 1000V or ASR 1000 on an AppNav-XE release with a second controller and reachable WAAS nodes. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/access/4400/appnav/csr-asr/appnav-book/csr_detail_config.html)

Use two controllers including one local address. Cisco documents temporary TCP and routing drops during the reload delay. Review routing recovery and synchronization in a disconnected lab only.

**Verification required**  Check one local controller, both peer states and the recovery interval after a planned lab reload. Measure routing loss before testing primary node failure, backup selection and recovery.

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

### iosxe-sdwan-ha-application-scope

**Redundancy** · cEdge HA-capable platform, Manager CLI add-on and supported peer · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-high-availability.html)

The redundancy parent and application HA hierarchy require an eligible pair and matching release. This fragment selects the scope only.

**Verification required**  Check Manager preview and compare role and application synchronization on both lab endpoints before testing a failover.

### iosxe-sdwan-subslot-10g-lanes

**Breakout and lanes** · Supported cEdge four-lane module on subslot 0/2 · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

The native port name and subslot must be present. A change can flap interfaces and invalidate dependent template bindings.

**Verification required**  Check Manager preview and map all four child lanes to the breakout cable and neighbor ports in a dedicated rack.

### iosxe-sdwan-link-oam-passive

**Ethernet OAM** · Controller-managed cEdge with a supported Ethernet OAM link · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cfm-commands.html)

The remote endpoint must initiate OAM discovery. Confirm this exact interface and command in Manager.

**Verification required**  Observe passive mode and peer discovery, then compare received OAM frames against the active transmitter.

### iosxe-sdwan-class-wred

**Buffers and WRED** · Controller-managed cEdge, supported WAN output queue and Manager CLI template · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html)

The named class is an existing test class. The policy is not attached. Queue support and any hierarchy restrictions are release specific.

**Verification required**  Check Manager preview and queue programming on the eligible WAN interface. Evaluate drop counts during controlled queue buildup.

### iosxe-sdwan-qfp-threshold

**Device resource behavior** · QFP-equipped cEdge and compatible SD-WAN Manager CLI template · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html)

Verify the percentage form and platform monitoring support. A monitoring threshold is distinct from tested forwarding capacity. Preserve the raw CLI token because the percent and packet-rate domains overlap.

**Verification required**  Check device preview and installed alarm threshold, then compare utilization notifications with a bounded lab traffic ramp.

### iosxe-sdwan-system-location

**Device identity and location** · Managed Catalyst IOS XE 17.2.1v qualification, system mode · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html)

Synthetic coordinates represent a lab site in the ocean. No actual branch location is included.

**Verification required**  Confirm the signed longitude and six-digit precision in the Manager preview and device configuration.

### iosxe-sdwan-system-affinity

**Controller connections** · Managed Catalyst IOS XE 17.2.1v qualification, control affinity · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html)

Both group IDs must be allocated on reachable Controllers before pushing an affinity change.

**Verification required**  Compare the control connections and OMP peers against group membership before and after removing a group.

### iosxe-sdwan-tunnel-preference

**Controller connections** · Managed Catalyst IOS XE 17.2.1v qualification, dual transport · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html)

This transport competes with another active color. A default or equal preference may change tie breaking.

**Verification required**  Compare the chosen Manager connection with the preference of the other live tunnel. Test loss and restoration.

### iosxe-sdwan-tunnel-cap

**Underlay transport limits** · Managed Catalyst IOS XE 17.2.1v qualification, control connections · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html)

Only one transport is shown. Other transports and redundancy settings can affect the total count.

**Verification required**  Verify control sessions per color with three reachable Controllers and a separate management path.

### iosxe-sdwan-tunnel-standby

**Redundancy and topology** · Managed Catalyst IOS XE 17.2.1v qualification, backup transport · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html)

A separately configured primary path is reachable before this setting is added to the backup.

**Verification required**  Interrupt the primary path and observe backup activation and recovery. Record both transition times.

### iosxe-sdwan-tunnel-hello

**Underlay transport limits** · Managed Catalyst IOS XE 17.2.1v qualification, tunnel timers · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html)

These are transport control timers. BFD color timers are configured separately.

**Verification required**  Compare received control hello intervals and tolerance with the running configuration and Manager preview.

### iosxe-sdwan-app-route-bfd

**Overlay BFD** · Managed Catalyst IOS XE 17.2.1v qualification, MPLS color · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bfd-commands.html)

Both TLOCs must advertise reachable tunnel endpoints. Path MTU discovery also depends on the underlay.

**Verification required**  Measure actual BFD session intervals and discovered MTU. Repeat after reducing the supported transit MTU.

### iosxe-sdwan-bfd-syslog

**BFD** · Managed Catalyst IOS XE 17.6.3 qualification, system alarms · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bfd-commands.html)

This toggles alarm handling only. A BFD session and reachable logging target are prerequisites.

**Verification required**  Trigger a lab-only session change and compare the alarm, syslog and actual peer state.

### iosxe-sdwan-tracking-ip

**Endpoint tracking** · Managed Catalyst IOS XE 17.7.1a qualification, static-route probe · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-tracker.html)

The target is synthetic. The example defines the probe only and omits the route attachment. Cisco examples show interval 10, below the documented 20 to 600 second range. Strict parsing rejects this example pending release-specific evidence.

**Verification required**  Check the timer, multiplier and state after the target is made reachable and later withdrawn.

### iosxe-sdwan-tracking-tcp

**Endpoint tracking** · Managed Catalyst IOS XE 17.7.1a qualification, TCP endpoint · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-tracker.html)

An isolated listener supplies the transport response. A successful connection does not prove application health. Cisco examples show interval 10, below the documented 20 to 600 second range. Strict parsing rejects this example pending release-specific evidence.

**Verification required**  Compare tracker and track-object states for an accepting endpoint, a refused connection and a timeout.

### iosxe-sdwan-service-vrf-chain

**Service insertion** · Managed Catalyst IOS XE 17.13.1a qualification, chain definition · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

Historical negative example. FILTER-A is outside the documented SC1 through SC16 range. This fragment also lacks a service endpoint. Preserve the native text and reject typed translation.

**Verification required**  Compare with the SC1 positive examples. Confirm rejection of the label and incomplete structure in a release-matched Manager preview.

### iosxe-sdwan-tls-proxy-floor

**TLS inspection** · Managed Catalyst IOS XE 17.2.1v qualification, SSL proxy profile · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html)

This profile fragment contains no trustpoint, identity or enable command. It is insufficient to intercept traffic.

**Verification required**  Review the minimum version in the policy preview. Use only authorized synthetic traffic if testing the feature.

### iosxe-sdwan-tcp-optimize

**Application optimization** · Managed Catalyst IOS XE 17.3.1a qualification, AppQoE TCP · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appqoe-commands.html)

The selected release and service nodes must support TCP optimization. The traffic classification is external.

**Verification required**  Verify the generated CLI and service-node health before checking counters for an eligible synthetic flow.

### iosxe-sdwan-iox-enable

**Application hosting** · Managed Catalyst IOS XE 17.5.1a qualification, IOx prerequisite · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appqoe-commands.html)

This is an IOx activation prerequisite only. An app package, virtual interfaces and resources are not supplied.

**Verification required**  Check IOx status and the remaining CPU and memory allocation on a supported test platform.

### iosxe-sdwan-l2vpn-vpws

**L2VPN** · Managed Catalyst IOS XE 17.16.1a qualification, point-to-point overlay · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-l2vpn-sdwan-commands.html)

This fragment defines a point-to-point instance. Remote endpoints, local bridges and VC membership are omitted.

**Verification required**  Verify instance mode in the Manager preview and compare VC identifiers before forwarding any lab frames.

### iosxe-sdwan-l2vpn-forward

**L2VPN** · Managed Catalyst IOS XE 17.18.1a, multipoint overlay · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-l2vpn-sdwan-commands.html)

The forward action concerns DTP and VTP packets inside this service. Local trunk and VLAN negotiation are outside this fragment.

**Verification required**  Check Manager preview, bridge-domain and circuit membership, then observe local and remote packet handling on isolated Ethernet endpoints.

### iosxe-sdwan-l2vpn-peer

**L2VPN** · Managed Catalyst IOS XE 17.18.1a, point-to-point overlay · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-l2vpn-sdwan-commands.html)

The peer action concerns DTP and VTP packets inside this service. Local trunk and VLAN negotiation are outside this fragment.

**Verification required**  Check Manager preview, bridge-domain and circuit membership, then observe local and remote packet handling on isolated Ethernet endpoints.

### iosxe-sdwan-l2vpn-point-to-point-single-homing

**L2VPN** · Controller-managed IOS XE 17.16.1a, point-to-point single-homing with one Ethernet attachment · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/layer2-vpn.html)

This fragment binds a tagged local service to a circuit. VLAN provisioning, site topology and the remote configuration are external. For dual homing the second router is omitted.

**Verification required**  Inspect Manager preview. Verify site roles, VLAN and peer VC agreement, then test tagged traffic, isolation and any standby transition.

### iosxe-sdwan-l2vpn-point-to-point-dual-homing

**L2VPN** · Controller-managed IOS XE 17.16.1a, point-to-point dual-homing with one Ethernet attachment · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/layer2-vpn.html)

This fragment binds a tagged local service to a circuit. VLAN provisioning, site topology and the remote configuration are external. For dual homing the second router is omitted.

**Verification required**  Inspect Manager preview. Verify site roles, VLAN and peer VC agreement, then test tagged traffic, isolation and any standby transition.

### iosxe-sdwan-l2vpn-multipoint-single-homing

**L2VPN** · Controller-managed IOS XE 17.16.1a, multipoint single-homing with one Ethernet attachment · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/layer2-vpn.html)

This fragment binds a tagged local service to a circuit. VLAN provisioning, site topology and the remote configuration are external. For dual homing the second router is omitted.

**Verification required**  Inspect Manager preview. Verify site roles, VLAN and peer VC agreement, then test tagged traffic, isolation and any standby transition.

### iosxe-sdwan-l2vpn-multipoint-dual-homing

**L2VPN** · Controller-managed IOS XE 17.16.1a, multipoint dual-homing with one Ethernet attachment · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/layer2-vpn.html)

This fragment binds a tagged local service to a circuit. VLAN provisioning, site topology and the remote configuration are external. For dual homing the second router is omitted.

**Verification required**  Inspect Manager preview. Verify site roles, VLAN and peer VC agreement, then test tagged traffic, isolation and any standby transition.

### iosxe-sdwan-voice-outbound

**Voice and SIP** · Managed Catalyst IOS XE 17.2.1v qualification, VoIP dial peer · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-voice-commands.html)

The example matches lab digits only and omits any remote session target or public telephone access.

**Verification required**  Inspect the matched dial peer against a synthetic dial plan on a voice-enabled router. Never route real calls.

### iosxe-sdwan-sdwan-police

**Policing** · Managed Catalyst IOS XE 17.2.1v qualification, local policy definition · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

Definition only. Attaching it requires a supported local policy and a suitable test interface.

**Verification required**  Check the effective rate, burst and exceed behavior in a controlled throughput test with counters.

### iosxe-sdwan-console-idle

**Console and VTY** · Managed Catalyst IOS XE 17.10.1a qualification, console idle timeout · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html)

The two fields express minutes and seconds. Keep another management path available during a console test.

**Verification required**  Verify timeout under an idle session and ensure active session input resets the timer.

### iosxe-sdwan-icmp-throttle

**ICMP and path discovery** · Managed Catalyst IOS XE 17.3.1a qualification, ICMP unreachable generation · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

The value is a generation interval. This affects diagnostic traffic and depends on existing control-plane safeguards.

**Verification required**  Compare the active rate and inter-message timing for a small isolated sequence of unreachable destinations.

### iosxe-sdwan-sw-rapid-pvst

**STP** · Managed Catalyst IOS XE 17.4.1a qualification, LAN switching · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-lan-switching.html)

A switching-capable platform and a loop-free lab topology are prerequisites. This changes the global spanning-tree mode.

**Verification required**  Confirm the selected mode, instance count and port states for two lab VLANs.

### iosxe-sdwan-sw-edge

**STP edge protection** · Managed Catalyst IOS XE 17.5.1a qualification, isolated host-facing port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-lan-switching.html)

The interface is a switchport attached to an isolated endpoint. PortFast on transit connections could introduce a loop.

**Verification required**  Verify edge transitions and the BPDU guard response using a synthetic BPDU and a controlled port recovery.

### iosxe-sdwan-sw-lacp

**LACP** · Managed Catalyst IOS XE 17.6.1a qualification, physical member · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

A matching port channel, member speed and peer are required. The qualified command heading spells channel-group with two consecutive n characters.

**Verification required**  Verify the group identifier, actor priority, selected member and forwarding state on both peers.

### iosxe-sdwan-sw-access

**Access VLAN** · Managed Catalyst IOS XE 17.4.1a qualification, switchport role · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

VLAN 211 must be active and the port must support Layer 2 operation under the selected Manager device profile.

**Verification required**  Verify untagged ingress classification and ensure the test port is outside trunk negotiation.

### iosxe-sdwan-sw-svi

**VLAN database** · Managed Catalyst IOS XE 17.2.1v qualification, switching-capable edge · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

This is a VLAN and SVI fragment before service-VPN assignment. The interface name differs from platforms using routed subinterfaces.

**Verification required**  Confirm VLAN creation and SVI readback. Test line protocol again after adding one active member port.

### iosxe-sdwan-system-eem-manual

**Event automation** · Managed Catalyst IOS XE 17.7.1a qualification, EEM applet · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-event-commands.html)

Manual invocation is intentionally omitted. The applet contains a single diagnostic action.

**Verification required**  Confirm registration and one message for each authorized manual invocation in the test lab.

### iosxe-sdwan-system-transport

**Licensing** · Managed Catalyst IOS XE 17.5.1a qualification, Smart Licensing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-smart-licensing.html)

This is a reference fragment only. It may change outbound reporting on a connected router. No tokens or identity data are included.

**Verification required**  Compare the selected transport in an offline preview. Leave enrollment and vendor communication disabled for isolated lab tests.

### iosxe-sdwan-system-preview

**Configuration transactions** · Managed Catalyst IOS XE 17.2.1v qualification, pending changes · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html)

This input deliberately ends before commit. Manager control can restrict local changes.

**Verification required**  Confirm the DNS change appears only in the pending candidate, discard the transaction and verify the running state is unchanged.

### iosxe-sdwan-sw-age

**Bridging and FDB** · Managed Catalyst IOS XE 17.2.1v qualification, LAN switching · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html)

This is the global dynamic MAC aging interval for a switching-capable router. Static entries have separate behavior.

**Verification required**  Observe dynamic learning and expiry on an isolated bridge with one silent test endpoint.

### iosxe-sdwan-discovery-cdp

**CDP** · Managed Catalyst IOS XE 17.2.1v qualification, discovery · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

Scope is global. Actual advertisements depend on interface-level controls. Keep discovery confined to lab links.

**Verification required**  Compare the global state and two interface overrides before observing the advertised neighbor.

### iosxe-sdwan-dns-forward

**DNS proxy and forwarding** · Managed Catalyst IOS XE 17.2.1r qualification, DNS service · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

Server activation is independent of upstream resolver and client reachability settings. No external clients are authorized.

**Verification required**  Confirm Manager support and verify a synthetic local record and upstream negative response on an isolated link.

### iosxe-sdwan-ip-tuple-hash

**ECMP and hashing** · Managed Catalyst IOS XE 17.8.1a qualification, SD-WAN hashing · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

The example selects the flow key. It does not create equal-cost paths or establish any distribution guarantee.

**Verification required**  Check the algorithm and compare a fixed flow with multiple transport port pairs across equal paths.

### iosxe-sdwan-ip-nd

**Neighbor discovery** · Managed Catalyst IOS XE 17.2.1v qualification, IPv6 LAN · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

The port is assumed to be IPv6-enabled. A separate DHCPv6 service supplies any additional parameters.

**Verification required**  Inspect the advertised prefix, other-configuration flag and host behavior in the lab.

### iosxe-sdwan-ip-dhcp6

**DHCPv6** · Managed Catalyst IOS XE 17.7.1a qualification, DHCPv6 pool · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

A stateless options pool is assumed. The interface attachment and address-assignment policy are outside the fixture.

**Verification required**  Check pool options in the Manager preview and compare the DNS address and domain received by an attached test client.

### iosxe-sdwan-ip-ipv6

**Global IPv6 unicast routing** · Managed Catalyst IOS XE 17.8.1a qualification, forwarding prerequisite · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html)

The global prerequisite does not create any RIPng process, tenant network or usable IPv6 path.

**Verification required**  Verify the forwarding setting and independent VRF routes before testing IPv6 transit.

### iosxe-sdwan-ip-rp

**PIM** · Managed Catalyst IOS XE 17.5.1a qualification, VRF candidate RP · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

This candidate RP requires PIM and a reachable bootstrap router within the same VPN.

**Verification required**  Compare the selected RP and advertised priority in VPN 21. Check that unrelated VPNs do not import the mapping.

### iosxe-sdwan-bgp-autonomous-system

**Instance and AS** · Managed Catalyst IOS XE 17.2.1r qualification, BGP instance · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)

This tests the process identity and log switch without creating peers or injecting routes.

**Verification required**  Compare the AS number in preview and active state. Verify neighbor logging only after establishing an isolated peer.

### iosxe-sdwan-bgp-restart

**Timers and restart** · Managed Catalyst IOS XE 17.2.1r qualification, graceful restart · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)

Peer capabilities and the independent OMP restart behavior matter during control-plane disruption.

**Verification required**  Verify the negotiated capability and stale-route lifecycle during an isolated BGP restart.

### iosxe-sdwan-bgp-peer-timers

**Timers and restart** · Managed Catalyst IOS XE 17.2.1v qualification, peer timers · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)

The configured peer may negotiate a lower hold time. A separate path must reach the peer.

**Verification required**  Check configured timers and negotiated hold time on each end. Observe expiry with keepalives withheld.

### iosxe-sdwan-bgp-hop-limit

**Session protection** · Managed Catalyst IOS XE 17.4.1a qualification, multihop eBGP · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)

Requires valid underlay reachability to a loopback peer. Multihop alone provides no session authentication.

**Verification required**  Check successful peering at the expected distance. Verify that unreachable endpoints fail without installing routes.

### iosxe-sdwan-bgp-med

**Path selection** · Managed Catalyst IOS XE 17.2.1r qualification, MED comparison · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)

This changes route selection across neighboring autonomous systems. Use otherwise comparable lab advertisements.

**Verification required**  Compare the selected path and decision reason with two different neighboring AS numbers and MEDs.

### iosxe-sdwan-bgp-max

**Prefix limits** · Managed Catalyst IOS XE 17.2.1v qualification, IPv4 peer cap · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)

The service VPN must exist. Confirm that this release qualifies the warning-only option independently of the base command.

**Verification required**  Test counts below, at and above the warning threshold and observe the peer state above the maximum.

### iosxe-sdwan-policy-local-filter

**Localized policy** · Managed Catalyst IOS XE 17.2.1v qualification, localized ACL · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

An unattached policy fragment, with the default action left for review. A production default could affect unrelated traffic.

**Verification required**  Preview the destination match and action. With a complete test policy inspect counters for both a matching and a nonmatching packet.

### iosxe-sdwan-policy-tag-count

**Central data policy** · Managed Catalyst IOS XE 17.9.1a qualification, tagged data policy · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

Tag instances and VPN list membership must be defined in the controller. This is a policy definition without activation.

**Verification required**  Check the generated policy sent to each edge and verify the counter increments only for the intended tag combination.

### iosxe-sdwan-policy-icmp

**Active probes** · Managed Catalyst IOS XE 17.4.1a qualification, unscheduled IP SLA · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

No schedule is present. A lab responder and the correct source routing context are required for operation.

**Verification required**  Verify that the operation exists but is inactive before scheduling. Confirm source and target in the lab.

### iosxe-sdwan-l3-pbr

**Policy-based routing** · Managed Catalyst IOS XE 17.2.1v qualification, ingress route map · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

The referenced route map and subinterface already exist. An ingress binding can change forwarding for the entire subnet.

**Verification required**  Verify the binding and matched versus unmatched next hops in the correct routing table.

### iosxe-sdwan-qos-scheduling

**Shaping and scheduling** · Managed Catalyst IOS XE 17.2.1r qualification, class-default shaper · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html)

This defines the class shaper only. A supported egress attachment and appropriate queue structure are prerequisites.

**Verification required**  Compare actual egress rate and queue drops under controlled synthetic load in a separate physical lab.

### iosxe-sdwan-qos-control

**Control-plane policing** · Managed Catalyst IOS XE 17.9.1a qualification, interface control input · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html)

The named policy and eligible platform must be validated. This is the interface form of the managed command.

**Verification required**  Review the policy attachment and control packet counters. Verify routing traffic still reaches the control plane.

### iosxe-sdwan-breakout-native-port-4-variant

**Breakout and lanes** · Cisco 8500-12X4QC Bay 2 in Catalyst SD-WAN controller mode, IOS XE SD-WAN 17.14.1a · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Cisco IOS XE Catalyst SD-WAN 17.14.1a qualified command reference; port native_port_4 maps to physical port 0/2/4 in Bay 2 of supported platforms. The source shows a required no interface cleanup after breakout in controller mode, which this command-only example intentionally omits.

**Verification required**  In a dedicated rack, verify four Te0/2/4 through Te0/2/7 child interfaces and synchronize Manager-visible configuration after the documented interface cleanup.

### iosxe-sdwan-breakout-all-ports-variant

**Breakout and lanes** · Cisco 8500-12X4QC Bay 2 in Catalyst SD-WAN controller mode, IOS XE SD-WAN 17.14.1a · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Cisco IOS XE Catalyst SD-WAN 17.14.1a command reference documents `all` for all Bay 2 ports. This can affect multiple physical ports and requires the documented controller-mode interface cleanup; it is not intended as a deployment recommendation.

**Verification required**  Only on an isolated platform, enumerate all resulting child interfaces and confirm Manager configuration consistency and link operation.

### iosxe-sdwan-poe-auto

**PoE** · Physical Cisco ISR 1100 cEdge with a PoE-capable LAN port, supported power supply and Manager control. Qualified IOS XE Catalyst SD-WAN 17.4.1a syntax. The port number is illustrative and must be checked against the exact SKU. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html)

Leave the ceiling unspecified and check negotiation with a known test load.

**Verification required**  Verify power capability, allocated budget and the approved Manager preview before attachment. Compare running and saved configuration, port power state, negotiated class and measured draw. Restore the initial settings and verify link and load recovery.

### iosxe-sdwan-poe-limited

**PoE** · Physical Cisco ISR 1100 cEdge with a PoE-capable LAN port, supported power supply and Manager control. Qualified IOS XE Catalyst SD-WAN 17.4.1a syntax. The port number is illustrative and must be checked against the exact SKU. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html)

Assume the qualified numeric argument is milliwatts. Confirm that the approved test device fits the local budget and the Manager preserves the explicit ceiling.

**Verification required**  Verify power capability, allocated budget and the approved Manager preview before attachment. Compare running and saved configuration, port power state, negotiated class and measured draw. Restore the initial settings and verify link and load recovery.

### iosxe-sdwan-poe-unused

**PoE** · Physical Cisco ISR 1100 cEdge with a PoE-capable LAN port, supported power supply and Manager control. Qualified IOS XE Catalyst SD-WAN 17.4.1a syntax. The port number is illustrative and must be checked against the exact SKU. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html)

Disable power only on a disconnected, isolated test port. This can interrupt a production endpoint.

**Verification required**  Verify power capability, allocated budget and the approved Manager preview before attachment. Compare running and saved configuration, port power state, negotiated class and measured draw. Restore the initial settings and verify link and load recovery.

### iosxe-sdwan-c8200-cfm-down-mep-evc-vlan

**Ethernet OAM** · Cisco Catalyst C8200L cEdge GigabitEthernet, IOS XE Catalyst SD-WAN 17.4.1a or later with a compatible Cisco SD-WAN Manager CLI template. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book/ethernet-cfm-support-cedge.html)

Cisco documents cEdge CFM from IOS XE Catalyst SD-WAN 17.4.1a and vManage 20.4.1. This synthetic CFM domain uses a down MEP and an EVC plus VLAN maintenance association. Confirm the selected C8200L GigabitEthernet port, EVC, VLAN, CLI-template acceptance, and matching remote endpoint for the target release. The MPID is in Cisco's documented 1–8191 range.

**Verification required**  Inspect the Manager CLI template preview and the device configuration for the IEEE/global CFM activation, domain, EVC/VLAN down service, continuity-check interval, passive Ethernet OAM, local MEP, and alarm notification. Confirm discovery and continuity with a separately configured matching remote MEP.

### iosxe-sdwan-c8200-cfm-down-mep-second-service

**Ethernet OAM** · Cisco Catalyst cEdge GigabitEthernet under IOS XE Catalyst SD-WAN 17.4.1a or later and Cisco SD-WAN Manager 20.4.1 or later. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cfm-commands.html)

This uses the cEdge-qualified `service ... evc ... vlan ... direction down` and `alarm notification all` forms from IOS XE Catalyst SD-WAN 17.4.1a. Domain and service values are synthetic. Confirm the EVC/VLAN and local/remote MEP plan before applying a Manager CLI template.

**Verification required**  Check the rendered Manager CLI template and running configuration. Verify the down MEP uses the intended service and VLAN, then validate remote MEP discovery and CFM alarms against a lab endpoint.

### iosxe-sdwan-port-settings-fixed-speed

**Port speed and duplex** · Cisco IOS XE Catalyst SD-WAN 26.2.1 on a compatible physical RJ45 GigabitEthernet module. The port number is illustrative. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Duplex and negotiation are inherited. Compare the remote setting before forcing a speed. This example assumes a supported physical copper RJ45 port. Exclude SFP and SFP+ media.

**Verification required**  Check the Manager preview and attachment for the exact device and release. Compare show running-config yang to the requested fields and confirm the resulting link state, speed, duplex and error counters on both Ethernet peers.

### iosxe-sdwan-port-settings-duplex

**Port speed and duplex** · Cisco IOS XE Catalyst SD-WAN 26.2.1 on a compatible physical RJ45 GigabitEthernet module. The port number is illustrative. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

The port must support automatic duplex and its current negotiation setting must allow it. This example assumes a supported physical copper RJ45 port. Exclude SFP and SFP+ media.

**Verification required**  Check the Manager preview and attachment for the exact device and release. Compare show running-config yang to the requested fields and confirm the resulting link state, speed, duplex and error counters on both Ethernet peers.

### iosxe-sdwan-port-settings-autoneg

**Port speed and duplex** · Cisco IOS XE Catalyst SD-WAN 26.2.1 on a compatible physical RJ45 GigabitEthernet module. The port number is illustrative. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Confirm which speeds the physical endpoint advertises. The command leaves the existing speed and duplex untouched. This example assumes a supported physical copper RJ45 port. Exclude SFP and SFP+ media.

**Verification required**  Check the Manager preview and attachment for the exact device and release. Compare show running-config yang to the requested fields and confirm the resulting link state, speed, duplex and error counters on both Ethernet peers.

### iosxe-sdwan-port-settings-speed-duplex

**Port speed and duplex** · Cisco IOS XE Catalyst SD-WAN 26.2.1 on a compatible physical RJ45 GigabitEthernet module. The port number is illustrative. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

The module must support 10 Mbps full duplex. Negotiation is left unchanged. This example assumes a supported physical copper RJ45 port. Exclude SFP and SFP+ media.

**Verification required**  Check the Manager preview and attachment for the exact device and release. Compare show running-config yang to the requested fields and confirm the resulting link state, speed, duplex and error counters on both Ethernet peers.

### iosxe-sdwan-port-settings-speed-autoneg

**Port speed and duplex** · Cisco IOS XE Catalyst SD-WAN 26.2.1 on a compatible physical RJ45 GigabitEthernet module. The port number is illustrative. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Confirm that the module allows the combination. The current duplex setting must permit gigabit operation. This example assumes a supported physical copper RJ45 port. Exclude SFP and SFP+ media.

**Verification required**  Check the Manager preview and attachment for the exact device and release. Compare show running-config yang to the requested fields and confirm the resulting link state, speed, duplex and error counters on both Ethernet peers.

### iosxe-sdwan-port-settings-duplex-autoneg

**Port speed and duplex** · Cisco IOS XE Catalyst SD-WAN 26.2.1 on a compatible physical RJ45 GigabitEthernet module. The port number is illustrative. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Speed is inherited. Confirm the negotiated mode at both ends. This example assumes a supported physical copper RJ45 port. Exclude SFP and SFP+ media.

**Verification required**  Check the Manager preview and attachment for the exact device and release. Compare show running-config yang to the requested fields and confirm the resulting link state, speed, duplex and error counters on both Ethernet peers.

### iosxe-sdwan-port-settings-fixed-rj45

**Port speed and duplex** · Cisco IOS XE Catalyst SD-WAN 26.2.1 on a compatible physical RJ45 GigabitEthernet module. The port number is illustrative. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Match the opposite lab port before testing a fixed half-duplex link. Verify collision counters and restore the original settings. This example assumes a supported physical copper RJ45 port. Exclude SFP and SFP+ media.

**Verification required**  Check the Manager preview and attachment for the exact device and release. Compare show running-config yang to the requested fields and confirm the resulting link state, speed, duplex and error counters on both Ethernet peers.

### iosxe-sdwan-ha-group-control-data

**Redundancy** · Cisco IOS XE Catalyst SD-WAN 17.15.1a or later with the matching supported Manager release and HA-capable peer · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Synthetic single-group case based on Cisco's active-standby CLI example. The Ethernet interface must exist on the supported device pair.

**Verification required**  Check CLI add-on preview and the peer control and data link design before any lab failover evaluation.

### iosxe-sdwan-ha-group-init-role

**Redundancy** · Cisco IOS XE Catalyst SD-WAN 17.15.1a or later with the matching supported Manager release and HA-capable peer · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Synthetic group role sample from Cisco's documented active and standby examples. Peer role coordination is outside this fragment.

**Verification required**  Review both peer group role assignments and priorities in the Manager preview.

### iosxe-sdwan-ha-preempt-path-optimization

**Redundancy** · Cisco IOS XE Catalyst SD-WAN Release 17.15.1a qualified command grammar · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-high-availability.html)

Synthetic group sample using documented preempt and path-optimization commands. Cisco recommends preempt for active-active and does not recommend it for active-standby.

**Verification required**  Confirm the intended group mode and WAN routing behavior across both devices before evaluating failover.

### iosxe-sdwan-ha-asymmetric-routing

**Redundancy** · Cisco IOS XE Catalyst SD-WAN firewall high availability group on an HA-capable device pair · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Synthetic Ethernet interface sample from Cisco's CLI examples. Always-divert behavior changes where standby-arriving traffic is handled.

**Verification required**  Check the interface mapping and peer diversion policy in the configuration preview and isolated topology.

### iosxe-sdwan-ha-tracking

**Redundancy** · Cisco IOS XE Catalyst SD-WAN redundancy group, explicit tracking statements only · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Synthetic example uses the documented tracker object and track-enable values. Tracker definitions and dependencies are external.

**Verification required**  Confirm the referenced tracker exists and understand which downstream feature consumes the track-enable identifier.

### iosxe-sdwan-ha-service-vpns

**Redundancy** · Cisco IOS XE Catalyst SD-WAN high availability redundancy group with service VPN associations · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Synthetic VPN associations from Cisco's group example. VPN definitions and route-leaking relationships are external.

**Verification required**  Review the VPN-to-group mapping on both devices and confirm that route-leaking relationships remain in one group.

### iosxe-sdwan-ha-two-groups

**Redundancy** · Cisco IOS XE Catalyst SD-WAN active-active model with two redundancy groups · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Synthetic active-active pair of groups adapted from Cisco's example. Group roles and VPN assignments must be complementary on the peer.

**Verification required**  Compare group IDs, roles, preempt settings, and disjoint VPN assignments across both lab peers.

### iosxe-sdwan-ha-rii-wan-interface

**Redundancy** · Cisco IOS XE Catalyst SD-WAN 17.15.1a or later, interface configuration, Ethernet LAN or WAN interface · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-high-availability.html)

Synthetic interface binding based on the qualified command and Cisco HA guidance that LAN and WAN interfaces need matching RII values on both peers.

**Verification required**  Compare the interface-to-RII mapping on both peers and confirm that identifiers are unique within the HA design.

### iosxe-sdwan-ha-rii-port-channel

**Redundancy** · Cisco IOS XE Catalyst SD-WAN 17.15.1a or later, interface configuration, Ethernet port-channel example · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Synthetic aggregate interface binding. Cisco documents port-channel interconnect support and RII interface pairing. This does not prove that every port-channel role is eligible.

**Verification required**  Confirm the aggregate is the intended HA interface and that its matching peer has the same RII.

### iosxe-sdwan-ha-pair-active-standby-left

**Redundancy** · Cisco IOS XE Catalyst SD-WAN 17.15.1a or later active-standby group intent on one HA-capable peer · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Synthetic left endpoint for an active-standby pair. The peer uses the same group, VPN, tracker, protocol, track-enable value, and exact RII interface mapping with init-role standby. Control, data and diversion share a separate Ethernet interconnect. Tracker definition, HA transport, firewall policy, addressing and live state are external.

**Verification required**  Compare the pair with its peer configuration and check Manager preview, eligible matching devices, peer interface mapping, tracking definitions, and service VPN ownership.

### iosxe-sdwan-ha-pair-active-standby-right

**Redundancy** · Cisco IOS XE Catalyst SD-WAN 17.15.1a or later active-standby group intent on the HA peer · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Synthetic right endpoint complementary to iosxe-sdwan-ha-pair-active-standby-left. This case shares its exact group settings and RII mapping while selecting standby role. Control, data and diversion share a separate Ethernet interconnect. Tracker definition, HA transport, firewall policy, addressing and live state are external.

**Verification required**  Compare the pair with its peer configuration and check Manager preview, eligible matching devices, peer interface mapping, tracking definitions, and service VPN ownership.

### iosxe-sdwan-macsec-link-a

**MACsec forwarding** · Service-side Ethernet on an eligible C8300-2N2S-4T2X 10G port with a MACsec license, managed IOS XE 17.12.1a and Manager 20.12.1. Verify the exact release pair. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-macsec-in-cisco-sd-wan.html)

Synthetic managed service-side peer. Local policy and chain labels differ by endpoint. Combine the Manager attachment syntax with explicit values from the qualified reference. Actual key provisioning, transport transparency, effective access policy and port eligibility require a secure lab.

**Verification required**  Compare the Manager preview and running settings. Inspect MKA state on both physical ports, confirm protected traffic and verify handling of loss, reordering and restoration without collecting keys.

### iosxe-sdwan-macsec-link-b

**MACsec forwarding** · Service-side Ethernet on an eligible C8300-2N2S-4T2X 10G port with a MACsec license, managed IOS XE 17.12.1a and Manager 20.12.1. Verify the exact release pair. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-macsec-in-cisco-sd-wan.html)

Synthetic managed service-side peer. Local policy and chain labels differ by endpoint. Combine the Manager attachment syntax with explicit values from the qualified reference. Actual key provisioning, transport transparency, effective access policy and port eligibility require a secure lab.

**Verification required**  Compare the Manager preview and running settings. Inspect MKA state on both physical ports, confirm protected traffic and verify handling of loss, reordering and restoration without collecting keys.

### iosxe-sdwan-macsec-default-template

**MACsec policy** · Service-side Ethernet on an eligible C8300-2N2S-4T2X 10G port with a MACsec license, managed IOS XE 17.12.1a and Manager 20.12.1. Verify the exact release pair. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-macsec-in-cisco-sd-wan.html)

A direct key-chain reference with no explicit MKA profile. Leave policy properties unknown until a Manager preview and device readback establish effective defaults.

**Verification required**  Compare the Manager preview and running settings. Inspect MKA state on both physical ports, confirm protected traffic and verify handling of loss, reordering and restoration without collecting keys.

### iosxe-sdwan-macsec-vlan-clear

**MACsec policy** · Service-side Ethernet on an eligible C8300-2N2S-4T2X 10G port with a MACsec license, managed IOS XE 17.12.1a and Manager 20.12.1. Verify the exact release pair. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-macsec-in-cisco-sd-wan.html)

Explicit outer VLAN tag visibility follows the Manager configuration guide. Exclude a native VLAN, confirm the release-specific syntax and review the visibility of tags before lab use.

**Verification required**  Compare the Manager preview and running settings. Inspect MKA state on both physical ports, confirm protected traffic and verify handling of loss, reordering and restoration without collecting keys.

### iosxe-sdwan-macsec-replay-inheritance

**MACsec policy** · Service-side Ethernet on an eligible C8300-2N2S-4T2X 10G port with a MACsec license, managed IOS XE 17.12.1a and Manager 20.12.1. Verify the exact release pair. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html)

The tagged subinterface has an explicit strict receive window. Its parent has a different configured value. The command reference gives inconsistent defaults so neither value is inferred.

**Verification required**  Compare the Manager preview and running settings. Inspect MKA state on both physical ports, confirm protected traffic and verify handling of loss, reordering and restoration without collecting keys.

### iosxe-sdwan-macsec-eapol-override

**MACsec policy** · Service-side Ethernet on an eligible C8300-2N2S-4T2X 10G port with a MACsec license, managed IOS XE 17.12.1a and Manager 20.12.1. Verify the exact release pair. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html)

Custom Ethernet type on the parent and subinterface destination override. Verify provider transparency, interoperability and ACL handling. The tag and service must be independently provisioned.

**Verification required**  Compare the Manager preview and running settings. Inspect MKA state on both physical ports, confirm protected traffic and verify handling of loss, reordering and restoration without collecting keys.

### iosxe-sdwan-macsec-eapol-broadcast

**MACsec policy** · Service-side Ethernet on an eligible C8300-2N2S-4T2X 10G port with a MACsec license, managed IOS XE 17.12.1a and Manager 20.12.1. Verify the exact release pair. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html)

A synthetic provider Ethernet destination. This checks explicit formatting only. The provider must carry EAPoL between the intended peers and isolate other ports.

**Verification required**  Compare the Manager preview and running settings. Inspect MKA state on both physical ports, confirm protected traffic and verify handling of loss, reordering and restoration without collecting keys.

### iosxe-sdwan-macsec-eapol-address

**MACsec policy** · Service-side Ethernet on an eligible C8300-2N2S-4T2X 10G port with a MACsec license, managed IOS XE 17.12.1a and Manager 20.12.1. Verify the exact release pair. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html)

A synthetic provider Ethernet destination. This checks explicit formatting only. The provider must carry EAPoL between the intended peers and isolate other ports.

**Verification required**  Compare the Manager preview and running settings. Inspect MKA state on both physical ports, confirm protected traffic and verify handling of loss, reordering and restoration without collecting keys.

### iosxe-sdwan-macsec-bundle-members

**MACsec forwarding** · Eligible C8300 C-NIM Ethernet member ports with MACsec licensing, managed IOS XE 17.12.1a and Manager 20.12.1. Verify module, channel and port combination against the deployed release. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-macsec-in-cisco-sd-wan.html)

Two explicit members, each with its own MKA reference. The port-channel and policies are outside this fragment. Confirm individual port capability and that every active and standby member is protected.

**Verification required**  Compare the Manager preview and running settings. Inspect MKA state on both physical ports, confirm protected traffic and verify handling of loss, reordering and restoration without collecting keys.

### iosxe-sdwan-resources-qfp-75

**Device resource behavior** · Catalyst SD-WAN QFP-equipped cEdge, qualified global command reference from IOS XE 17.2.1v · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html)

The qualified CLI example uses a percentage. Preserve the raw token and confirm units on the release because the documented numeric domains overlap.

**Verification required**  Compare Manager preview, running configuration, effective unit and alert behavior under a bounded device workload. This is an alarm setting only.

### iosxe-sdwan-resources-qfp-60535

**Device resource behavior** · Catalyst SD-WAN QFP-equipped cEdge, qualified global command reference from IOS XE 17.2.1v · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html)

The qualified CLI example uses a packet rate. Do not normalize this value to a percentage.

**Verification required**  Compare Manager preview, running configuration, effective unit and alert behavior under a bounded device workload. This is an alarm setting only.

### iosxe-sdwan-ptp-ordinary-sync-minus-four

**PTP and SyncE** · Catalyst SD-WAN Manager CLI template for a supported IOS XE cEdge. Ordinary clock domain 0. Verify clock hardware and the port binding. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=934)

Keep the literal clock-port operands in the qualified Manager reference. The guide illustrates interval -4. Test sync interval -4 within the documented -6 through 4 range. No SyncE or hardware timestamp capability is assumed.

**Verification required**  Confirm intended clock and port hierarchy in SD-WAN Manager preview and on an onboarded supported cEdge. Do not infer clock state or timing hardware capability from configuration acceptance.

### iosxe-sdwan-ptp-ordinary-sync-minimum

**PTP and SyncE** · Catalyst SD-WAN Manager CLI template for a supported IOS XE cEdge. Ordinary clock domain 0. Verify clock hardware and the port binding. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=934)

Keep the literal clock-port operands in the qualified Manager reference. The guide illustrates interval -4. Test sync interval -6 within the documented -6 through 4 range. No SyncE or hardware timestamp capability is assumed.

**Verification required**  Confirm intended clock and port hierarchy in SD-WAN Manager preview and on an onboarded supported cEdge. Do not infer clock state or timing hardware capability from configuration acceptance.

### iosxe-sdwan-ptp-ordinary-sync-zero

**PTP and SyncE** · Catalyst SD-WAN Manager CLI template for a supported IOS XE cEdge. Ordinary clock domain 0. Verify clock hardware and the port binding. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=934)

Keep the literal clock-port operands in the qualified Manager reference. The guide illustrates interval -4. Test sync interval 0 within the documented -6 through 4 range. No SyncE or hardware timestamp capability is assumed.

**Verification required**  Confirm intended clock and port hierarchy in SD-WAN Manager preview and on an onboarded supported cEdge. Do not infer clock state or timing hardware capability from configuration acceptance.

### iosxe-sdwan-ptp-ordinary-sync-explicit-default

**PTP and SyncE** · Catalyst SD-WAN Manager CLI template for a supported IOS XE cEdge. Ordinary clock domain 0. Verify clock hardware and the port binding. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=934)

Keep the literal clock-port operands in the qualified Manager reference. The guide illustrates interval -4. Test sync interval 1 within the documented -6 through 4 range. No SyncE or hardware timestamp capability is assumed.

**Verification required**  Confirm intended clock and port hierarchy in SD-WAN Manager preview and on an onboarded supported cEdge. Do not infer clock state or timing hardware capability from configuration acceptance.

### iosxe-sdwan-ptp-ordinary-sync-maximum

**PTP and SyncE** · Catalyst SD-WAN Manager CLI template for a supported IOS XE cEdge. Ordinary clock domain 0. Verify clock hardware and the port binding. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=934)

Keep the literal clock-port operands in the qualified Manager reference. The guide illustrates interval -4. Test sync interval 4 within the documented -6 through 4 range. No SyncE or hardware timestamp capability is assumed.

**Verification required**  Confirm intended clock and port hierarchy in SD-WAN Manager preview and on an onboarded supported cEdge. Do not infer clock state or timing hardware capability from configuration acceptance.

### iosxe-sdwan-ptp-ordinary-sync-omitted

**PTP and SyncE** · Catalyst SD-WAN Manager CLI template for a supported IOS XE cEdge. Ordinary clock domain 0. Verify clock hardware and the port binding. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=934)

Keep the literal clock-port operands in the qualified Manager reference. The guide illustrates interval -4. Omitting the interval leaves the effective default to the device. No SyncE or hardware timestamp capability is assumed.

**Verification required**  Confirm intended clock and port hierarchy in SD-WAN Manager preview and on an onboarded supported cEdge. Do not infer clock state or timing hardware capability from configuration acceptance.

### iosxe-sdwan-slp-transport-cslu

**Licensing** · Catalyst SD-WAN 17.5.1a and later, CLI template. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-smart-licensing.html)

Transport selection only. Confirm software and service compatibility, destination trust, privacy and reporting obligations. No account, server or authorization is configured.

**Verification required**  Review device template preview and the effective transport on a managed edge. Check reporting with an approved test account separately.

### iosxe-sdwan-management-line-console-minutes

**Console and VTY** · Managed IOS XE 17.10.1a and later, selected line commands. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html)

No AAA or management access authorization is implied. Timeout seconds may be explicit or omitted.

**Verification required**  Review the template and preserve a recovery channel. Check SSH restrictions, idle disconnect and out-of-band access on a lab router.

### iosxe-sdwan-management-line-console-precise

**Console and VTY** · Managed IOS XE 17.10.1a and later, selected line commands. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html)

No AAA or management access authorization is implied. Timeout seconds may be explicit or omitted.

**Verification required**  Review the template and preserve a recovery channel. Check SSH restrictions, idle disconnect and out-of-band access on a lab router.

### iosxe-sdwan-management-line-console-seconds

**Console and VTY** · Managed IOS XE 17.10.1a and later, selected line commands. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html)

No AAA or management access authorization is implied. Timeout seconds may be explicit or omitted.

**Verification required**  Review the template and preserve a recovery channel. Check SSH restrictions, idle disconnect and out-of-band access on a lab router.

### iosxe-sdwan-management-line-vty-in

**Console and VTY** · Managed IOS XE 17.10.1a and later, selected line commands. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html)

No AAA or management access authorization is implied. Timeout seconds may be explicit or omitted.

**Verification required**  Review the template and preserve a recovery channel. Check SSH restrictions, idle disconnect and out-of-band access on a lab router.

### iosxe-sdwan-management-line-vty-out

**Console and VTY** · Managed IOS XE 17.10.1a and later, selected line commands. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html)

No AAA or management access authorization is implied. Timeout seconds may be explicit or omitted.

**Verification required**  Review the template and preserve a recovery channel. Check SSH restrictions, idle disconnect and out-of-band access on a lab router.

### iosxe-sdwan-management-line-vty-both

**Console and VTY** · Managed IOS XE 17.10.1a and later, selected line commands. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html)

No AAA or management access authorization is implied. Timeout seconds may be explicit or omitted.

**Verification required**  Review the template and preserve a recovery channel. Check SSH restrictions, idle disconnect and out-of-band access on a lab router.

### iosxe-sdwan-management-line-paired

**Console and VTY** · Managed IOS XE 17.10.1a and later, selected line commands. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html)

No AAA or management access authorization is implied. Timeout seconds may be explicit or omitted.

**Verification required**  Review the template and preserve a recovery channel. Check SSH restrictions, idle disconnect and out-of-band access on a lab router.

### iosxe-sdwan-trustpoint-self

**TLS and trust** · Managed IOS XE 17.18.1a, qualified trustpoint metadata. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html)

The command syntax and the worked example differ on self-signed enrollment spelling. Disabled revocation is a negative control. No certificates are provisioned.

**Verification required**  Verify preview, supported spelling, CA policy and revocation outcomes with a lab CA and a revoked certificate.

### iosxe-sdwan-trustpoint-selfsigned

**TLS and trust** · Managed IOS XE 17.18.1a, qualified trustpoint metadata. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html)

The command syntax and the worked example differ on self-signed enrollment spelling. Disabled revocation is a negative control. No certificates are provisioned.

**Verification required**  Verify preview, supported spelling, CA policy and revocation outcomes with a lab CA and a revoked certificate.

### iosxe-sdwan-trustpoint-crl

**TLS and trust** · Managed IOS XE 17.18.1a, qualified trustpoint metadata. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html)

The command syntax and the worked example differ on self-signed enrollment spelling. Disabled revocation is a negative control. No certificates are provisioned.

**Verification required**  Verify preview, supported spelling, CA policy and revocation outcomes with a lab CA and a revoked certificate.

### iosxe-sdwan-trustpoint-revocation-off

**TLS and trust** · Managed IOS XE 17.18.1a, qualified trustpoint metadata. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html)

The command syntax and the worked example differ on self-signed enrollment spelling. Disabled revocation is a negative control. No certificates are provisioned.

**Verification required**  Verify preview, supported spelling, CA policy and revocation outcomes with a lab CA and a revoked certificate.

### iosxe-sdwan-trustpoint-strict-crl

**TLS and trust** · Managed IOS XE 17.18.1a, qualified trustpoint metadata. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html)

The command syntax and the worked example differ on self-signed enrollment spelling. Disabled revocation is a negative control. No certificates are provisioned.

**Verification required**  Verify preview, supported spelling, CA policy and revocation outcomes with a lab CA and a revoked certificate.

### iosxe-sdwan-trustpoint-strict-self

**TLS and trust** · Managed IOS XE 17.18.1a, qualified trustpoint metadata. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html)

The command syntax and the worked example differ on self-signed enrollment spelling. Disabled revocation is a negative control. No certificates are provisioned.

**Verification required**  Verify preview, supported spelling, CA policy and revocation outcomes with a lab CA and a revoked certificate.

### iosxe-sdwan-manual-notify-plain

**Event automation** · Managed IOS XE 17.7.1a and later, manual applet with syslog action. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-event-commands.html)

Literal review notification only. No automatic event trigger or command execution.

**Verification required**  Review the Manager template and check the message with a controlled manual invocation on a lab device.

### iosxe-sdwan-manual-notify-label

**Event automation** · Managed IOS XE 17.7.1a and later, manual applet with syslog action. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-event-commands.html)

Literal review notification only. No automatic event trigger or command execution.

**Verification required**  Review the Manager template and check the message with a controlled manual invocation on a lab device.

### iosxe-sdwan-managed-tags-device-min

**TrustSec** · Managed IOS XE 17.5.1a and later, host binding or device tag. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cisco-trustsec.html)

Synthetic tag boundaries include reserved values for review. The target policy and identity sources must be checked separately.

**Verification required**  Check effective bindings on an isolated edge, port behavior, tag propagation and permitted and denied traffic.

### iosxe-sdwan-managed-tags-device-max

**TrustSec** · Managed IOS XE 17.5.1a and later, host binding or device tag. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cisco-trustsec.html)

Synthetic tag boundaries include reserved values for review. The target policy and identity sources must be checked separately.

**Verification required**  Check effective bindings on an isolated edge, port behavior, tag propagation and permitted and denied traffic.

### iosxe-sdwan-managed-tags-source

**TrustSec** · Managed IOS XE 17.5.1a and later, host binding or device tag. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cisco-trustsec.html)

Synthetic tag boundaries include reserved values for review. The target policy and identity sources must be checked separately.

**Verification required**  Check effective bindings on an isolated edge, port behavior, tag propagation and permitted and denied traffic.

### iosxe-sdwan-managed-tags-limits

**TrustSec** · Managed IOS XE 17.5.1a and later, host binding or device tag. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cisco-trustsec.html)

Synthetic tag boundaries include reserved values for review. The target policy and identity sources must be checked separately.

**Verification required**  Check effective bindings on an isolated edge, port behavior, tag propagation and permitted and denied traffic.

### iosxe-sdwan-managed-tags-combined

**TrustSec** · Managed IOS XE 17.5.1a and later, host binding or device tag. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cisco-trustsec.html)

Synthetic tag boundaries include reserved values for review. The target policy and identity sources must be checked separately.

**Verification required**  Check effective bindings on an isolated edge, port behavior, tag propagation and permitted and denied traffic.

### iosxe-sdwan-edge-police-min

**Policing** · Managed IOS XE 17.2.1v and later, unattached policer definitions. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

The maximum rate depends on the actual port. Check minimum granularity and capacity. No binding or meter state is assumed.

**Verification required**  Validate the deployed meter, burst handling, drops and remark counters at an appropriate port rate.

### iosxe-sdwan-edge-police-remark

**Policing** · Managed IOS XE 17.2.1v and later, unattached policer definitions. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

The maximum rate depends on the actual port. Check minimum granularity and capacity. No binding or meter state is assumed.

**Verification required**  Validate the deployed meter, burst handling, drops and remark counters at an appropriate port rate.

### iosxe-sdwan-edge-police-gigabit

**Policing** · Managed IOS XE 17.2.1v and later, unattached policer definitions. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

The maximum rate depends on the actual port. Check minimum granularity and capacity. No binding or meter state is assumed.

**Verification required**  Validate the deployed meter, burst handling, drops and remark counters at an appropriate port rate.

### iosxe-sdwan-edge-police-ten-gigabit

**Policing** · Managed IOS XE 17.2.1v and later, unattached policer definitions. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

The maximum rate depends on the actual port. Check minimum granularity and capacity. No binding or meter state is assumed.

**Verification required**  Validate the deployed meter, burst handling, drops and remark counters at an appropriate port rate.

### iosxe-sdwan-local-filter-implicit

**Localized policy** · Managed IOS XE 17.2.1v and later, IPv4 local ACL definitions. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

Unattached local policy only. Preserve default-action omission and resolve referenced policers in the same fragment.

**Verification required**  Review effective order and implicit disposition, then attach in an isolated VPN and test positive, negative and default traffic and counters.

### iosxe-sdwan-local-filter-explicit

**Localized policy** · Managed IOS XE 17.2.1v and later, IPv4 local ACL definitions. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

Unattached local policy only. Preserve default-action omission and resolve referenced policers in the same fragment.

**Verification required**  Review effective order and implicit disposition, then attach in an isolated VPN and test positive, negative and default traffic and counters.

### iosxe-sdwan-local-filter-ref

**Localized policy** · Managed IOS XE 17.2.1v and later, IPv4 local ACL definitions. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

Unattached local policy only. Preserve default-action omission and resolve referenced policers in the same fragment.

**Verification required**  Review effective order and implicit disposition, then attach in an isolated VPN and test positive, negative and default traffic and counters.

### iosxe-sdwan-local-filter-order

**Localized policy** · Managed IOS XE 17.2.1v and later, IPv4 local ACL definitions. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)

Unattached local policy only. Preserve default-action omission and resolve referenced policers in the same fragment.

**Verification required**  Review effective order and implicit disposition, then attach in an isolated VPN and test positive, negative and default traffic and counters.

### iosxe-sdwan-proxy-disabled

**TLS inspection** · Managed IOS XE, global SSL proxy settings. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html)

Local settings only. No certificate or interception policy is installed. Open failure mode and disabled revocation are negative controls for review.

**Verification required**  Check release qualification and template ownership. Use an isolated client and lab CA to measure negotiation, rejected certificates and policy exceptions.

### iosxe-sdwan-proxy-enabled

**TLS inspection** · Managed IOS XE, global SSL proxy settings. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html)

Local settings only. No certificate or interception policy is installed. Open failure mode and disabled revocation are negative controls for review.

**Verification required**  Check release qualification and template ownership. Use an isolated client and lab CA to measure negotiation, rejected certificates and policy exceptions.

### iosxe-sdwan-proxy-closed

**TLS inspection** · Managed IOS XE, global SSL proxy settings. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html)

Local settings only. No certificate or interception policy is installed. Open failure mode and disabled revocation are negative controls for review.

**Verification required**  Check release qualification and template ownership. Use an isolated client and lab CA to measure negotiation, rejected certificates and policy exceptions.

### iosxe-sdwan-proxy-open

**TLS inspection** · Managed IOS XE, global SSL proxy settings. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html)

Local settings only. No certificate or interception policy is installed. Open failure mode and disabled revocation are negative controls for review.

**Verification required**  Check release qualification and template ownership. Use an isolated client and lab CA to measure negotiation, rejected certificates and policy exceptions.

### iosxe-sdwan-proxy-ocsp

**TLS inspection** · Managed IOS XE, global SSL proxy settings. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html)

Local settings only. No certificate or interception policy is installed. Open failure mode and disabled revocation are negative controls for review.

**Verification required**  Check release qualification and template ownership. Use an isolated client and lab CA to measure negotiation, rejected certificates and policy exceptions.

### iosxe-sdwan-proxy-no-revocation

**TLS inspection** · Managed IOS XE, global SSL proxy settings. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html)

Local settings only. No certificate or interception policy is installed. Open failure mode and disabled revocation are negative controls for review.

**Verification required**  Check release qualification and template ownership. Use an isolated client and lab CA to measure negotiation, rejected certificates and policy exceptions.

### iosxe-sdwan-proxy-strict

**TLS inspection** · Managed IOS XE, global SSL proxy settings. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html)

Local settings only. No certificate or interception policy is installed. Open failure mode and disabled revocation are negative controls for review.

**Verification required**  Check release qualification and template ownership. Use an isolated client and lab CA to measure negotiation, rejected certificates and policy exceptions.

### iosxe-sdwan-proxy-exception

**TLS inspection** · Managed IOS XE, global SSL proxy settings. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html)

Local settings only. No certificate or interception policy is installed. Open failure mode and disabled revocation are negative controls for review.

**Verification required**  Check release qualification and template ownership. Use an isolated client and lab CA to measure negotiation, rejected certificates and policy exceptions.

### iosxe-sdwan-appqoe-disable

**Application optimization** · Managed IOS XE Catalyst SD-WAN TCP optimization. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appqoe-commands.html)

Disable command only, with no service chain or controller policy.

**Verification required**  Verify the Manager preview, endpoint state and traffic policy on both peers.

### iosxe-sdwan-service-chain-type-firewall

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-intrusion-detection

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-intrusion-detection-prevention

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc1

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc10

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc2

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc3

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc4

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc5

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc6

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc7

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc8

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-type-netsvc9

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-ipv6

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-ha

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-tracked

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-four-ordered

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-service-chain-two-vpns

**Service insertion** · Managed IOS XE 17.13.1a and later. One HA pair per service, Ethernet only. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html)

The configured VPN, endpoint reachability and central policy are external. Split Ethernet type and port follows the example shape. The grammar and examples differ. No traffic is steered by this fragment alone.

**Verification required**  Confirm accepted interface spelling and Manager preview. Inspect tracking, numeric service order and actual forwarding before and after primary failure.

### iosxe-sdwan-interface-control-ingress

**Control-plane policing** · Managed IOS XE 17.9.1a and later, interface control traffic. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html)

Use the worked example spelling. The reference synopsis also shows a service-policy keyword. Policy definitions are external and punctuation needs release validation.

**Verification required**  Preview both directions and validate referenced policies, routing adjacencies and control-plane counters on the target.

### iosxe-sdwan-interface-control-egress

**Control-plane policing** · Managed IOS XE 17.9.1a and later, interface control traffic. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html)

Use the worked example spelling. The reference synopsis also shows a service-policy keyword. Policy definitions are external and punctuation needs release validation.

**Verification required**  Preview both directions and validate referenced policies, routing adjacencies and control-plane counters on the target.

### iosxe-sdwan-interface-control-subinterface

**Control-plane policing** · Managed IOS XE 17.9.1a and later, interface control traffic. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html)

Use the worked example spelling. The reference synopsis also shows a service-policy keyword. Policy definitions are external and punctuation needs release validation.

**Verification required**  Preview both directions and validate referenced policies, routing adjacencies and control-plane counters on the target.

### iosxe-sdwan-interface-control-both

**Control-plane policing** · Managed IOS XE 17.9.1a and later, interface control traffic. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html)

Use the worked example spelling. The reference synopsis also shows a service-policy keyword. Policy definitions are external and punctuation needs release validation.

**Verification required**  Preview both directions and validate referenced policies, routing adjacencies and control-plane counters on the target.

### iosxe-sdwan-interface-control-data

**Control-plane policing** · Managed IOS XE 17.9.1a and later, interface control traffic. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html)

Use the worked example spelling. The reference synopsis also shows a service-policy keyword. Policy definitions are external and punctuation needs release validation.

**Verification required**  Preview both directions and validate referenced policies, routing adjacencies and control-plane counters on the target.

### iosxe-sdwan-c8300-sfpplus

**Optics and PHY** · C8300-1N1S-4T2X with 10GE SFP+ on a 10G port, Catalyst SD-WAN 17.15.1 or later · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html)

The C8300 release gate is specific to a 10GE SFP+ module. Never infer operational negotiation from the configuration alone.

**Verification required**  Check the transceiver PID and release against Cisco compatibility data. Compare the Manager preview and push result with show running-config interface TenGigabitEthernet0/0/4, then check link type, speed, errors and successful two-way traffic with the intended peer.

### iosxe-sdwan-c8500-sfpplus-off

**Optics and PHY** · C8500-12X fitted with a 10GE SFP+, IOS XE SD-WAN 17.6.3a · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html)

An OFF value in the interface feature template is required for this optic on the specified release. The CLI fragment represents the device side of the setting.

**Verification required**  Check the transceiver PID and release against Cisco compatibility data. Compare the Manager preview and push result with show running-config interface TenGigabitEthernet0/0/0, then check link type, speed, errors and successful two-way traffic with the intended peer.

### iosxe-sdwan-c8500-sfp-fiber

**Optics and PHY** · C8500-12X running IOS XE SD-WAN 17.6.4 with a 1GE optical SFP in the 10G port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html)

The port keeps the TenGigabitEthernet name even when fitted with a supported 1GE SFP. Verify module PID and partner capability before provisioning.

**Verification required**  Check the transceiver PID and release against Cisco compatibility data. Compare the Manager preview and push result with show running-config interface TenGigabitEthernet0/0/1, then check link type, speed, errors and successful two-way traffic with the intended peer.

### iosxe-sdwan-gigabit-pause-advertise

**Ethernet pause** · Cisco IOS XE Catalyst SD-WAN qualified CLI template, 17.2.1v or supported successor with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

The spaced interface form is from the qualified example. Automatic negotiation includes pause capability. It does not specify either active direction.

**Verification required**  On an isolated physical pair, compare Manager preview and both device configuration views. Record advertised pause, active directions, speed and duplex and per-end pause counters before and after a controlled test.

### iosxe-sdwan-gigabit-pause-disabled

**Ethernet pause** · Cisco IOS XE Catalyst SD-WAN qualified CLI template, 17.2.1v or supported successor with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Explicitly disable automatic negotiation on a supported port. The peer, media, speed and duplex must be checked before a link change.

**Verification required**  On an isolated physical pair, compare Manager preview and both device configuration views. Record advertised pause, active directions, speed and duplex and per-end pause counters before and after a controlled test.

### iosxe-sdwan-gigabit-pause-disabled-short

**Ethernet pause** · Cisco IOS XE Catalyst SD-WAN qualified CLI template, 17.2.1v or supported successor with a supported Gigabit Ethernet port and isolated physical partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Short negative form from the optional auto syntax. Rosetta emits the full negative form. Confirm the Manager preview and device meaning agree.

**Verification required**  On an isolated physical pair, compare Manager preview and both device configuration views. Record advertised pause, active directions, speed and duplex and per-end pause counters before and after a controlled test.

### iosxe-sdwan-gigabit-offers-one

**Port speed and duplex** · Cisco Catalyst SD-WAN 26.2.1, Manager-controlled RJ45 Gigabit Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Check Manager 26.2.1 preview and the RJ45 port. Space-separated values follow the Catalyst 9400 spelling. Confirm the saved YANG form and the peer advertisement.

**Verification required**  Preview the generated commands in Manager and compare the deployed YANG settings. Confirm the saved speed list and reported partner capabilities. Test a peer with one common rate and a peer with no common rate.

### iosxe-sdwan-gigabit-offers-two

**Port speed and duplex** · Cisco Catalyst SD-WAN 26.2.1, Manager-controlled RJ45 Gigabit Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Check Manager 26.2.1 preview and the RJ45 port. Space-separated values follow the Catalyst 9400 spelling. Confirm the saved YANG form and the peer advertisement.

**Verification required**  Preview the generated commands in Manager and compare the deployed YANG settings. Confirm the saved speed list and reported partner capabilities. Test a peer with one common rate and a peer with no common rate.

### iosxe-sdwan-gigabit-offers-three

**Port speed and duplex** · Cisco Catalyst SD-WAN 26.2.1, Manager-controlled RJ45 Gigabit Ethernet port · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Check Manager 26.2.1 preview and the RJ45 port. Space-separated values follow the Catalyst 9400 spelling. Confirm the saved YANG form and the peer advertisement.

**Verification required**  Preview the generated commands in Manager and compare the deployed YANG settings. Confirm the saved speed list and reported partner capabilities. Test a peer with one common rate and a peer with no common rate.

### iosxe-sdwan-isolation-module-pair

**Private VLAN** · Cisco Catalyst 8300 with SM-X-16G4M2X on managed IOS XE, 17.3.1a and Manager 20.3.1 feature introduction. Verify the specific release and module support before applying in a disposable lab. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-configure-port-security.html)

Assume an existing local access VLAN 125 on one service module. Port numbers are synthetic. The third port is the ordinary uplink. Port protection has no primary or secondary VLAN mapping.

**Verification required**  Review the Manager preview and device readback. Send ordinary unicast, unknown unicast, pure Ethernet multicast and broadcast frames in both directions between ports 1 and 2. Verify no cross-delivery and positive traffic controls with port 3, then verify restoration after removing protection. Repeat after a configuration save and restart.

### iosxe-sdwan-appnav-transport-review

**Application optimization** · An onboarded Catalyst SD-WAN IOS XE edge with matching Manager release, transport tunnel, controller VRF and policy. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appnav-commands.html)

One controller and service node with an explicit service policy reference on a single transport tunnel. The controller VRF, transport and policy are external to the example.

**Verification required**  Compare the CLI template preview with the selected running configuration, confirm the policy and peer health, and verify only the intended VPN 0 tunnel intercepts traffic.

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

Egress RACL region sizes depend on the ASIC and competing allocations. Changes can require a reload. Assume static, direct region commands. Reducing the egress RACL space can affect installed filters. Exclude NFE2 and dynamic TCAM.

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

### nxos-n9k-hardware-ptp-boundary-clock

**PTP and SyncE** · Physical Cisco Nexus 9000 with supported PTP-capable line cards and interfaces. NX-OS 10.5(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/105x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-105x/m-configuring-ptp-10x.html)

Cisco Nexus 9000 NX-OS 10.5 with PTP-capable hardware and a matching external clock profile. The synthetic source address is 192.0.2.10. Confirm the exact line-card and port support before enabling PTP offload or telecom profiles.

**Verification required**  show ptp clock and show ptp port interface ethernet 1/10 display the clock and port state. Lock requires a reachable compatible grandmaster at 192.0.2.11.

### nxos-n9k-hardware-link-level-pause-receive

**Ethernet pause** · Physical Cisco Nexus 9000 supported Ethernet interface. NX-OS 10.5(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/qos/cisco-nexus-9000-series-nx-os-quality-of-service-configuration-guide-105x.pdf#page=165)

NX-OS 10.5 on a Nexus 9000 SKU and Ethernet port supporting LLFC. The receive-only option enables honoring peer PAUSE frames. Confirm platform support and account for the interface flap when applying the change.

**Verification required**  show running-config interface Ethernet1/11 confirms the LLFC receive setting. Show interface Ethernet1/11 reports pause counters. Validate behavior with a compatible peer in an isolated link.

### nxos-n9k-hardware-fex-uplink

**Fabric extenders** · Physical Cisco Nexus 9000 parent and supported Nexus 2000 FEX. NX-OS 10.5(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/fex/cisco-nexus-2000-series-nx-os-fabric-extender-configuration-guide-for-cisco-nexus-9000-series-switches--release-105x/m-configuring-fex.html)

Nexus 9000 parent with a supported Nexus 2000 Fabric Extender and a free synthetic FEX ID 101. The FEX feature set must be installed and enabled. Interface and FEX compatibility varies by parent SKU and release.

**Verification required**  show fex and show interface port-channel101 fex-intf display association and fabric-interface status after a supported FEX is cabled.

### nxos-n9k-25g-cu-negotiation

**Port speed and duplex** · Nexus 9000, NX-OS 10.5(x), native 25G copper port · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-105x/m_configuring_basic_interface_parameters_93x.html)

Both ends must support 25G negotiation. Exclude breakout and optical links.

**Verification required**  Check the link at both ends for 25 Gbit/s, duplex, FEC agreement and rising error counters after traffic.

### nxos-n9k-grid-redundancy

**Redundancy** · Modular Nexus 9500, NX-OS 10.5(x), independent input grids · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/command-reference/config/b_n9k_config_commands_1051/m_p_cmds.html)

Verify supply grouping, spare capacity and independent feeds before evaluating grid loss in a dedicated chassis lab.

**Verification required**  Compare requested and operational redundancy modes and power headroom in show environment power.

### nxos-n9k-psu-redundancy

**Redundancy** · Nexus 9000, NX-OS 10.5(x), redundant supply bank · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/command-reference/config/b_n9k_config_commands_1051/m_p_cmds.html)

N+1 capacity depends on the installed supplies and load. This fixture does not assume separated source grids.

**Verification required**  Check the reported PSU redundancy mode and remaining power capacity against installed line cards.

### nxos-n7k-linecard-power

**Chassis and stacking** · Cisco Nexus 7710, populated line card slot 3 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/hw/nexus7000/installation/guide/b_n7710_hardware_install_guide/b_n7710_hardware_install_guide_chapter_0101.pdf#page=21)

Use a lab chassis with an intentionally powered-off supported line card and enough power budget. Slot 3 is synthetic.

**Verification required**  Observe slot 3 entering the operational state and validate power budget and module health after initialization.

### nxos-n9k-entity-alerts

**Environmental alarms** · Nexus 9000, NX-OS 9.2(x), external trap collector · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/system-management/b-cisco-nexus-9000-series-nx-os-system-management-configuration-guide-92x.pdf#page=198)

Existing SNMP destination and access policy are prerequisites. Entity notifications include fan and power changes.

**Verification required**  Correlate synthetic or maintenance-window fan and supply events with received entity traps and hardware inventory.

### nxos-n9k-dual-host-scale

**Device resource behavior** · Nexus 9000, NX-OS 10.7(x), eligible forwarding ASIC · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ipv4-93x.pdf#page=21)

Check template eligibility, competing table allocations and reload requirements. Do not assume all SKUs share a limit. Check both IPv4 and IPv6 allocations. Exclude border gateways and verify save and reload requirements.

**Verification required**  Check active forwarding mode after activation and measure concurrent IPv4 ARP and IPv6 ND occupancy against the SKU scale guide.

### nxos-n7k-eoam-active

**Ethernet OAM** · Nexus 7000 Ethernet OAM capable module, routed link · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/interfaces/command/cisco_nexus7000_interfaces_command_ref.pdf#page=156)

EOAM prerequisites and compatible peer are preconfigured. The local port initiates discovery.

**Verification required**  Verify both discovery state and peer information from show ethernet oam interfaces and observe OAM counters.

### nxos-n7k-eoam-passive

**Ethernet OAM** · Nexus 7000 Ethernet OAM capable module, passive endpoint · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/interfaces/command/cisco_nexus7000_interfaces_command_ref.pdf#page=156)

The far end must be active. A passive pair cannot initiate discovery.

**Verification required**  Confirm passive mode and completed discovery against the active peer. Test a passive pair separately as a negative control.

### nxos-n7k-fabricpath-core

**TRILL and FabricPath** · Nexus 7000 NX-OS 8.x, FabricPath-capable module and VDC · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/fabricpath/config/cisco_nexus7000_fabricpath_config_guide_8x.pdf#page=72)

FabricPath is installed, enabled and licensed in this legacy lab. This port example makes no TRILL interoperation claim.

**Verification required**  Verify peer adjacency, switch ID reachability and delivery on an explicitly provisioned FabricPath VLAN.

### nxos-n5k-fcoe-map

**Storage Ethernet** · Nexus 5000 NX-OS 4.1(3)N1(1), FCoE access switch · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus5000/sw/configuration/nxos/413/b_Cisco_Nexus_5000_Series_NX-OS_Software_Configuration_Guide__Rel_413_n1_1/b_Cisco_Nexus_5000_Series_NX-OS_Software_Configuration_Guide__Rel_413_n1_1_chapter_0100000.pdf#page=3)

VSAN 20 exists and the FCoE feature and lossless transport are provisioned. Use a dedicated VLAN without a competing VSAN binding.

**Verification required**  Check the VLAN to VSAN association, virtual FC interface state and login on a separate CNA test port.

### nxos-n7k-cts-policy-tag

**TrustSec** · Nexus 7000 with TrustSec-capable module and trusted lab link · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/security/configuration/guide/b_Cisco_Nexus_7000_NX-OS_Security_Configuration_Guide/b_Cisco_Nexus_7000_NX-OS_Security_Configuration_Guide__Release_chapter_01101.pdf#page=63)

Manual link authentication and key material are external prerequisites. Keep the static tag distinct from learned identity.

**Verification required**  Confirm static SGT 33 on the intended link and compare observed tagging and enforcement at the peer.

### nxos-n93108tc-fx3p-poe-port-mode

**PoE** · Physical Nexus N9K-C93108TC-FX3P NX-OS ports 1–48. Verify model-specific commands against the release. See the separate hardware guide in the image and scope register. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/power-over-ethernet/configuration/configuring-power-over-ethernet.pdf#page=11)

Hardware and command references have different release scopes. Verify the port, available PSU budget and the supported inline mode using an isolated powered endpoint.

**Verification required**  On the specified physical SKU, inspect `show power inline ethernet 1/48` for supported/capable port state and configured auto mode. In a controlled bench setup, attach a compatible powered device and confirm detection and delivered power. remove the device and verify power returns to idle. Do not infer successful power delivery from config readback alone.

### nxos-n7k-vpls-static-pseudowire

**VPLS** · Nexus 7000 NX-OS 8.x with MPLS Services licensing. The static VFI needs a separate PE and a working MPLS/LDP underlay. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_vpls.html)

The procedure uses vpn 100 while the guide's assembled examples use vpn id 100. Confirm the accepted command, peer label, MTU and local bridge-domain attachment. This fragment includes only VFI and pseudowire configuration.

**Verification required**  On a licensed Nexus 7000 lab pair, confirm the candidate appears in `show running-config`, inspect `show l2vpn vfi lab-vpls` and the documented VFI service output, then verify the pseudowire becomes operational after matching peer, MPLS/LDP underlay and access-circuit configuration are present. Manually test L2 frame forwarding between isolated test endpoints on the two PE access circuits and check MAC learning in the bridge domain. A one-sided configuration or CLI acceptance does not establish VPLS forwarding.

### nxos-n7k-rsvp-te-dynamic-tunnel

**RSVP-TE** · Nexus 7000 NX-OS 8.x headend with MPLS TE licensing and an OSPF or IS-IS underlay supporting traffic engineering end to end. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_te_basic.html)

Loopback0 and the peer router ID must already be reachable. Enable compatible TE attributes on intermediate links. Verify actual reservable bandwidth and admission separately.

**Verification required**  On an isolated licensed Nexus 7000 multi-node lab, verify the tunnel configuration with `show running-config interface tunnel-te 100`. after configuring a matching TE-capable peer and underlay, use `show mpls traffic-eng tunnels tunnel-te 100` and confirm the operational status is up and signaling is connected. Inspect RSVP neighbor/state on each participating link and manually verify test traffic follows the signaled LSP. Config acceptance on a single node is not proof of RSVP signaling or forwarding.

### nxos-ethernet-pair-a

**Multichassis aggregation** · Two vPC-capable Nexus 9000 switches on NX-OS 10.7(x) and a downstream LACP switch. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_vpcs_9x.html)

Preconfigure an independent routed management path for keepalives. Confirm both service VLANs, STP, consistent MTU, peer attributes and LACP member compatibility on the actual Nexus hardware.

**Verification required**  Verify both member sets, peer status, control reachability and VLAN consistency. Measure forwarding under individual member loss, peer-link loss and independent control-path loss. Check safe recovery before the next fault.

### nxos-ethernet-pair-b

**Multichassis aggregation** · Two vPC-capable Nexus 9000 switches on NX-OS 10.7(x) and a downstream LACP switch. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_vpcs_9x.html)

Preconfigure an independent routed management path for keepalives. Confirm both service VLANs, STP, consistent MTU, peer attributes and LACP member compatibility on the actual Nexus hardware.

**Verification required**  Verify both member sets, peer status, control reachability and VLAN consistency. Measure forwarding under individual member loss, peer-link loss and independent control-path loss. Check safe recovery before the next fault.

### nxos-25g-auto-disabled

**Port speed and duplex** · Nexus 9000 NX-OS 10.5(x), isolated speed mismatch and restoration test. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-105x/m_configuring_basic_interface_parameters_93x.html)

Treat this as a negative control on a port that accepts 25G configuration. Copper 25G requires negotiation.

**Verification required**  Record rejected or retained syntax, both ends' negotiation and FEC states, and recovery after restoring negotiated mode.

### nxos-poe-static-reservation

**PoE** · Nexus 93108TC-FX3P powered Ethernet port, NX-OS 9.3(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/power-over-ethernet/configuration/configuring-power-over-ethernet.pdf#page=11)

Maximum in milliwatts on a suitably rated port. Static reservation affects the shared budget before a powered device connects. The policing choice requests logging.

**Verification required**  Check switch headroom with both supplies and one supply. Confirm reservation and show power inline police on an approved test port. Use a calibrated load for any enforcement test.

### nxos-poe-auto-policing

**PoE** · Nexus 93108TC-FX3P powered Ethernet port, NX-OS 9.3(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/power-over-ethernet/configuration/configuring-power-over-ethernet.pdf#page=11)

The test port can deliver at least 15400 mW. The policing action can interrupt power and data service. This fixture belongs only on an isolated load bench.

**Verification required**  Confirm administrative and negotiated limits, detection, overdraw handling and manual recovery with an approved fixture. Record downtime.

### nxos-poe-unused-port

**PoE** · Nexus 93108TC-FX3P powered Ethernet port, NX-OS 9.3(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/power-over-ethernet/configuration/configuring-power-over-ethernet.pdf#page=11)

The example targets an unused, disconnected physical port. This command cuts power and disables detection. Do not use on an attached powered endpoint.

**Verification required**  Verify administrative mode with show power inline. Inspect port state and logs on the disconnected port before restoring the test baseline.

### nxos-n9k-ptp-dynamic-unicast-peer

**PTP and SyncE** · Physical Cisco Nexus 9000 with supported PTP-capable SKU, line card, and Ethernet port, NX-OS 10.5(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/105x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-105x/m-configuring-ptp.html)

Cisco Nexus 9000 NX-OS 10.5(x), supported PTP-capable hardware and a reachable IPv4 PTP peer. Dynamic unicast uses BMCA to choose the port role. Confirm the target SKU, line card, interface, profile, peer reachability, and PTP transport support before use.

**Verification required**  Check show ptp clock and show ptp port interface ethernet 1/11. confirm dynamic role selection after the peer is reachable.

### nxos-manual-trustsec-hex-trusted

**TrustSec** · Nexus 7000 with TrustSec-capable module and trusted lab link · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/security/configuration/guide/b_Cisco_Nexus_7000_NX-OS_Security_Configuration_Guide/b_Cisco_Nexus_7000_NX-OS_Security_Configuration_Guide__Release_chapter_01101.pdf#page=63)

Only a trusted partner link should preserve a received tag. This fragment omits credentials and any dynamic authorization policy.

**Verification required**  Compare tagged and untagged traffic on an isolated pair. Verify that the observed source tag and the fallback tag match the intended policy.

### nxos-manual-trustsec-bounds

**TrustSec** · Nexus 7000 with TrustSec-capable module and trusted lab link · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/security/configuration/guide/b_Cisco_Nexus_7000_NX-OS_Security_Configuration_Guide/b_Cisco_Nexus_7000_NX-OS_Security_Configuration_Guide__Release_chapter_01101.pdf#page=63)

Separate isolated Ethernet ports use the documented numeric endpoints. Confirm tag availability and link credentials independently.

**Verification required**  Compare each configured tag with the operational tag on its own port and inspect tagged frames at the peer. Check that no policy is inherited across ports.

### nxos-n9k-entity-selected-variant

**Environmental alarms** · Nexus 9000 entity notification selection · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x.pdf#page=307)

Nexus 9000 NX-OS 10.6(x). Selects fan-state and module-inserted entity notifications. A recipient and compatible platform hardware are configured separately.

**Verification required**  Confirm the selected entity notification keywords in running configuration.

### nxos-n9k-breakout-1port-10g-variant

**Breakout and lanes** · Cisco Nexus 9300 class, NX-OS 10.7(x), one documented 40G-capable parent port · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_overview_9x.html)

Cisco Nexus 9000 NX-OS 10.7(x); per-port breakout form is documented, but port capability and 10G mode are exact chassis, line-card, port-quad, optic and release dependent. The change removes prior interface configuration on the affected 40G port.

**Verification required**  Check child interface enumeration and link state on the exact parent port and compatible four-lane cable.

### nxos-n9k-breakout-25g-variant

**Breakout and lanes** · Cisco Nexus 9000 hardware with a supported 100G-to-4x25G parent port, NX-OS 10.6(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-106x.pdf#page=140)

Cisco Nexus 9000 NX-OS 10.6(x); documentation includes the 25g-4x map form. Exact model and port support is not inferred from command syntax.

**Verification required**  Confirm the hardware capability, child interface list, compatible optics and all four lane links on an isolated port.

### nxos-n9k-pfc-dcbx-auto

**Lossless Ethernet** · Cisco Nexus 9300-FX3-class physical Ethernet port, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-priority-flow-control/configure-priority-flow-control_2.html)

NX-OS 10.7(x) on a supported Nexus 9000 port. Auto advertises the active policy's no-drop CoS and depends on successful DCBX negotiation with the peer.

**Verification required**  show interface priority-flow-control displays negotiated PFC state. Verify policy mapping and DCBX compatibility on both endpoints.

### nxos-n9k-grid-redundancy-default

**Redundancy** · Cisco Nexus 9500 modular chassis, NX-OS 10.5(x), global configuration, negation of input-source grid redundancy · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/command-reference/config/b_n9k_config_commands_1051/m_p_cmds.html)

Synthetic negated form for parser polarity coverage. It does not assert a safe or desirable resulting power mode.

**Verification required**  Parse the negated form offline and distinguish it from an active grid-redundancy selection.

### nxos-n9k-psu-redundancy-default

**Redundancy** · Cisco Nexus 9000, NX-OS 10.5(x), global configuration, negation of PSU redundancy mode · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/command-reference/config/b_n9k_config_commands_1051/m_p_cmds.html)

Synthetic negated form for parser polarity coverage. No resulting default mode is assumed.

**Verification required**  Parse the negated form offline and distinguish it from active N+1 mode selection.

### nxos-n7k-linecard-poweroff

**Chassis and stacking** · Cisco Nexus 7000, NX-OS global configuration, I/O module number 1 through 18 · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/system-management/command/reference/n7k_sm_cmd_ref/sm_cmd_p.pdf)

Synthetic offline grammar sample only. Powering off a populated module can interrupt service. Module 3 is a synthetic slot within the documented module-number range.

**Verification required**  Parse module poweroff intent offline. Do not infer that an installed module is expendable or that its dependent traffic is protected.

### nxos-resources-egr-l2-qos

**TCAM and hardware profiles** · Nexus 9300 static egress TCAM with direct region commands and matching ACL/QoS hardware, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x.pdf#page=72)

Each alternative reduces egress RACL allocation first. Assume four 256-entry egress slices. This QoS region is double wide. Static carving requires available slices. Dynamic TCAM and template-only systems are out of scope.

**Verification required**  Record all active and configured regions. Check default and reserved entries, validate slice width and remaining ACL usage, then verify hardware programming after the required lab reload. Exercise both existing filters and the intended QoS policy.

### nxos-resources-egr-l3-vlan-qos

**TCAM and hardware profiles** · Nexus 9300 static egress TCAM with direct region commands and matching ACL/QoS hardware, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x.pdf#page=72)

Each alternative reduces egress RACL allocation first. Assume four 256-entry egress slices. This QoS region is double wide. Static carving requires available slices. Dynamic TCAM and template-only systems are out of scope.

**Verification required**  Record all active and configured regions. Check default and reserved entries, validate slice width and remaining ACL usage, then verify hardware programming after the required lab reload. Exercise both existing filters and the intended QoS policy.

### nxos-resources-e-qos-lite

**TCAM and hardware profiles** · Nexus 9300 static egress TCAM with direct region commands and matching ACL/QoS hardware, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x.pdf#page=72)

Each alternative reduces egress RACL allocation first. Assume four 256-entry egress slices. Use a single slice for this lite region. Static carving requires available slices. Dynamic TCAM and template-only systems are out of scope.

**Verification required**  Record all active and configured regions. Check default and reserved entries, validate slice width and remaining ACL usage, then verify hardware programming after the required lab reload. Exercise both existing filters and the intended QoS policy.

### nxos-resources-e-qos

**TCAM and hardware profiles** · Nexus 9300 static egress TCAM with direct region commands and matching ACL/QoS hardware, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x.pdf#page=72)

Each alternative reduces egress RACL allocation first. Assume four 256-entry egress slices. This QoS region is double wide. Static carving requires available slices. Dynamic TCAM and template-only systems are out of scope.

**Verification required**  Record all active and configured regions. Check default and reserved entries, validate slice width and remaining ACL usage, then verify hardware programming after the required lab reload. Exercise both existing filters and the intended QoS policy.

### nxos-resources-e-ipv6-qos

**TCAM and hardware profiles** · Nexus 9300 static egress TCAM with direct region commands and matching ACL/QoS hardware, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x.pdf#page=72)

Each alternative reduces egress RACL allocation first. Assume four 256-entry egress slices. This QoS region is double wide. Static carving requires available slices. Dynamic TCAM and template-only systems are out of scope.

**Verification required**  Record all active and configured regions. Check default and reserved entries, validate slice width and remaining ACL usage, then verify hardware programming after the required lab reload. Exercise both existing filters and the intended QoS policy.

### nxos-resources-e-mac-qos

**TCAM and hardware profiles** · Nexus 9300 static egress TCAM with direct region commands and matching ACL/QoS hardware, NX-OS 10.7(x) · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x.pdf#page=72)

Each alternative reduces egress RACL allocation first. Assume four 256-entry egress slices. This QoS region is double wide. Static carving requires available slices. Dynamic TCAM and template-only systems are out of scope.

**Verification required**  Record all active and configured regions. Check default and reserved entries, validate slice width and remaining ACL usage, then verify hardware programming after the required lab reload. Exercise both existing filters and the intended QoS policy.

### nxos-resources-lpm-heavy

**Device resource behavior** · NX-OS 10.7(x) Nexus 9000 supporting this template, excluding 9200 for IPv4 LPM-heavy · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ipv4-93x.pdf#page=21)

Mode and hardware support vary by ASIC. This is a separate choice from dual-host scale. Verify the IPv4 and IPv6 split for the exact line card and release.

**Verification required**  Check mode eligibility, slot inventory, post-reload active profile and route, host and neighbor utilization in both families.

### nxos-resources-internet-peering

**Device resource behavior** · NX-OS 10.7(x) Nexus 9000 supporting this template, excluding 9200 for IPv4 LPM-heavy · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ipv4-93x.pdf#page=21)

Mode and hardware support vary by ASIC. This is a separate choice from dual-host scale. Verify the IPv4 and IPv6 split for the exact line card and release.

**Verification required**  Check mode eligibility, slot inventory, post-reload active profile and route, host and neighbor utilization in both families.

### nxos-fex-static-pinning-4

**Fabric extenders** · Nexus 6000 static pinning with 4 independent Ethernet links to one FEX. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus6000/sw/command/reference/fex/7x/n6k-fex-cr/n6k-fex_cmds_p.html)

Test the documented max-links value of 4 only where this parent, extender and standalone fabric-port count are supported. This is static pinning. Use the documented Nexus 6000 `feature fex` activation command for the selected release.

**Verification required**  Inspect per-port fabric status and host interface pinning. Verify redistribution and recovery when a link changes state.

### nxos-n6k-fex-ethernet-fabric-uplink

**Fabric extenders** · Nexus 6000 Release 6.x parent physical Ethernet1/28 FEX fabric interface. Host-facing FEX settings and port-channel member configuration are outside this example. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus6000/sw/layer2/6x/b_6k_Layer2_Config_6x/b_6k_Layer2_Config_602N12_chapter_01110.html)

Nexus 6000 parent with a compatible Nexus 2000 FEX and free synthetic FEX ID 103. The cited Release 6.x guide documents separate physical Ethernet fabric links. Confirm the exact parent SKU, FEX model and release support.

**Verification required**  show fex and show interface fex-intf confirm discovery and fabric status. Confirm the selected release supports the physical uplink and verify host pinning after link failure and recovery.

### nxos-n9k-fex-multiple-port-channel-associations

**Fabric extenders** · Parent global FEX feature set, FEX 104 and 105, and separate Port-Channel10/11 uplinks. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/fex/cisco-nexus-2000-series-nx-os-fabric-extender-configuration-guide-for-cisco-nexus-9000-series-switches--release-105x/m-configuring-fex.html)

Synthetic independent FEX definitions and port-channel associations. Both FEX IDs and channel numbers are free and supported by the parent.

**Verification required**  Confirm parent and extender compatibility, device discovery and fabric port status. Verify every uplink and the host pinning distribution after link failure and recovery.

### nxos-fex-static-pinning-8

**Fabric extenders** · Nexus 6000 static pinning with 8 independent Ethernet links to one FEX. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus6000/sw/command/reference/fex/7x/n6k-fex-cr/n6k-fex_cmds_p.html)

Test the documented max-links value of 8 only where this parent, extender and standalone fabric-port count are supported. This is static pinning. Use the documented Nexus 6000 `feature fex` activation command for the selected release.

**Verification required**  Inspect per-port fabric status and host interface pinning. Verify redistribution and recovery when a link changes state.

### nxos-n9k-fex-port-channel-fex-id-199

**Fabric extenders** · FEX mode and port-channel uplink association on a physical Nexus 9000 parent. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/fex/cisco-nexus-2000-series-nx-os-fabric-extender-configuration-guide-for-cisco-nexus-9000-series-switches--release-105x/m-configuring-fex.html)

Association uses the documented FEX ID upper bound 199. Port-Channel199 is a synthetic unused interface identifier.

**Verification required**  Confirm parent and extender compatibility, device discovery and fabric port status. Verify every uplink and the host pinning distribution after link failure and recovery.

### nxos-n7k-lisp-itr-ipv4

**LISP and fabric access** · Nexus 7000 NX-OS 8.2(1) with a supported F3 or M3 Ethernet module. Global ITR only. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/lisp/configuration/guide/b_NX-OS_LISP_Configuration_Guide/b_NX-OS_LISP_Configuration_Guide_chapter_01.html)

One IPv4 EID family using an IPv4 resolver. Confirm the underlay uses the intended routing table.

**Verification required**  Check exact module, release, license, resolver reachability, EID map-cache entries and encapsulated traffic. Verify failure and recovery after resolver loss.

### nxos-n7k-lisp-itr-ipv6

**LISP and fabric access** · Nexus 7000 NX-OS 8.2(1) with a supported F3 or M3 Ethernet module. Global ITR only. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/lisp/configuration/guide/b_NX-OS_LISP_Configuration_Guide/b_NX-OS_LISP_Configuration_Guide_chapter_01.html)

An IPv6 EID and IPv4 resolver are different address-family choices. Confirm IPv6 mappings separately.

**Verification required**  Check exact module, release, license, resolver reachability, EID map-cache entries and encapsulated traffic. Verify failure and recovery after resolver loss.

### nxos-n7k-lisp-itr-dual

**LISP and fabric access** · Nexus 7000 NX-OS 8.2(1) with a supported F3 or M3 Ethernet module. Global ITR only. · [Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/lisp/configuration/guide/b_NX-OS_LISP_Configuration_Guide/b_NX-OS_LISP_Configuration_Guide_chapter_01.html)

Two EID families share one resolver. Verify the families independently and account for cache state.

**Verification required**  Check exact module, release, license, resolver reachability, EID map-cache entries and encapsulated traffic. Verify failure and recovery after resolver loss.

### nxos-n9k-fec-auto-25g

**Optics and PHY** · Cisco Nexus 9300-FX family, 25G-capable Ethernet1/1 SFP28 port, NX-OS 10.7(x). Exact transceiver and peer pairing still require qualification. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_overview_9x.html)

Explicit `fec auto` candidate on a synthetic 25G SFP28 port. Cisco's 10.7(x) FEC CLI help lists auto and show interface fec exposes administrative and operational FEC. A default/auto setting may be omitted from running configuration. Do not treat this as an operational link result.

**Verification required**  show interface fec reports administrative and operational FEC for Ethernet1/1. Compare with show interface Ethernet1/1 and the matching peer. The administrative auto value can be defaulted or omitted.

### nxos-n9k-fec-fc-fec-25g

**Optics and PHY** · Cisco Nexus 9300-FX family, 25G-capable Ethernet1/1 SFP28 port, NX-OS 10.7(x), with a compatible 25G optic/cable and peer. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_overview_9x.html)

Explicit FC-FEC/Clause 74 candidate. The guide identifies FC-FEC with 3- and 5-meter passive copper and active optical 25G cables up to 10 meters. Those media descriptions do not replace exact PID and peer checks.

**Verification required**  show interface fec reports the administrative and operational FEC state. Verify the peer uses the matching mode and the selected optic/cable supports FC-FEC.

### nxos-n9k-fec-off-25g

**Optics and PHY** · Cisco Nexus 9000 standalone NX-OS Ethernet port used for a compatible 25G Intel NIC link. The deployment example does not qualify all Nexus models or optics. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nd/4x/deployment/41x/cisco-nexus-dashboard-deployment-guide-41x/nd-deploy-physical-41x.html)

The Cisco Nexus Dashboard deployment guide gives `fec off` for a Nexus 9000 switch port connected to a specified 25G Intel NIC. This candidate preserves that documented no-FEC case. Use it only when the exact NIC/optic/peer pairing requires FEC off. It is not a general recommendation to disable FEC.

**Verification required**  Check show interface fec and the connected NIC's effective FEC state. Confirm both link ends and the precise transceiver/cable support disabled FEC.

### nxos-n9k-fec-rs-cons16-25g

**Optics and PHY** · Cisco Nexus 9300-FX family, 25G-capable Ethernet1/1 SFP28 port, NX-OS 10.7(x). Not the excluded EX TOR platform/line-card class. Exact optic and peer must support Consortium 1.6. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_overview_9x.html)

RS-FEC Consortium 1.6 is an explicit `fec` CLI option and the guide identifies it as the 25G algorithm. Do not infer universal hardware support: Cisco's same guide excludes RS-FEC and CONS16-RS-FEC on Nexus 9000 EX TOR switches and line cards.

**Verification required**  show interface fec reports administrative and operational state. Verify exact chassis/line-card support, optic PID, peer FEC and link state before treating the candidate as operationally qualified.

### nxos-n9k-fec-rs-fec-100g

**Optics and PHY** · Cisco Nexus N9K-C93180YC-FX, 100G-capable QSFP28 uplink Ethernet1/49, NX-OS 10.7(x), with a 100G optic/cable and peer supporting Clause 91 RS-FEC. · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_overview_9x.html)

The NX-OS 10.7(x) FEC CLI help describes `rs-fec` as Clause 91 for 100G (and Consortium 1.5 for 25/50G). This candidate selects the 100G meaning so it does not conflate this command with `rs-cons16` or `rs-ieee`.

**Verification required**  show interface fec reports administrative and operational mode. Verify Ethernet1/49 is in the intended 100G mode and both ends agree on Clause 91 FEC.

### nxos-geneve-global-on

**GENEVE and GRETAP** · Cisco Nexus 9000 NX-OS 10.6(x), GENEVE hardware setting only · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_g_cmds.html)

The global setting controls a hardware bit. It does not define a GENEVE tunnel or GRETAP interface.

**Verification required**  Check command availability on the target ASIC and compare global running configuration with the observed packet handling.

### nxos-geneve-analytics-on

**GENEVE and GRETAP** · Cisco Nexus 9000 NX-OS 10.6(x), GENEVE hardware setting only · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_g_cmds.html)

This fragment assumes the analytics feature was enabled separately. Preserve the parent context.

**Verification required**  Inspect analytics state and read back the nested setting. Record whether a negation disappears when it selects a default.

### nxos-geneve-feature-analytics-on

**GENEVE and GRETAP** · Cisco Nexus 9000 NX-OS 10.6(x), GENEVE hardware setting only · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_g_cmds.html)

The analytics prerequisite is explicit. A saved setting alone cannot confirm GENEVE packet processing.

**Verification required**  Confirm the platform supports analytics, check the saved scope and compare counters with known GENEVE traffic.

### nxos-geneve-global-off

**GENEVE and GRETAP** · Cisco Nexus 9000 NX-OS 10.6(x), GENEVE hardware setting only · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_g_cmds.html)

The global setting controls a hardware bit. It does not define a GENEVE tunnel or GRETAP interface.

**Verification required**  Check command availability on the target ASIC and compare global running configuration with the observed packet handling.

### nxos-geneve-analytics-off

**GENEVE and GRETAP** · Cisco Nexus 9000 NX-OS 10.6(x), GENEVE hardware setting only · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_g_cmds.html)

This fragment assumes the analytics feature was enabled separately. Preserve the parent context.

**Verification required**  Inspect analytics state and read back the nested setting. Record whether a negation disappears when it selects a default.

### nxos-geneve-feature-analytics-off

**GENEVE and GRETAP** · Cisco Nexus 9000 NX-OS 10.6(x), GENEVE hardware setting only · [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_g_cmds.html)

The analytics prerequisite is explicit. A saved setting alone cannot confirm GENEVE packet processing.

**Verification required**  Confirm the platform supports analytics, check the saved scope and compare counters with known GENEVE traffic.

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

**Lossless Ethernet** · Cisco 8000 physical Ethernet interface, IOS XR 24.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/modular_qos/modular-qos-config-cisco8000/wrapper-qos-pfc/configure-pfc-on-interfaces.html)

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

### iosxr-ncs5500-hardware-cfm-continuity-check

**Ethernet OAM** · Physical Cisco NCS 5500 supported Ethernet service and line card. IOS XR 7.9.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/interfaces/79x/b-interfaces-hardware-component-cg-ncs5500-79x/configuring-ethernet-oam.html)

IOS XR 7.9 on an NCS 5500 Ethernet line card with a supported Layer 2 service and peer MEP. This config creates a synthetic CFM domain and down-MEP service. Service association and MEP operation require matching Ethernet service topology.

**Verification required**  show ethernet cfm local maintenance-points domain LAB service LAB-SVC lists local MEPs. Show ethernet cfm configuration-errors reports activation problems.

### iosxr-asr9k-hardware-cgnat-nat44-vrf-map

**Carrier-grade NAT** · Physical Cisco ASR 9000 CGv6/CGN deployment with supported ISM service card. IOS XR 7.9.x · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/configuration/guide/b-cgnat-cg-asr9k-79x.pdf#page=85)

IOS XR 7.9 on an ASR 9000 CGv6 deployment with a supported ISM service card, licensed application, and pre-existing inside and outside VRFs. The TEST-NET public pool is synthetic. Configure routing and service application interfaces separately before forwarding traffic.

**Verification required**  show running-config service cgn confirms the instance and VRF mapping. Use the release-specific CGv6 show commands to verify translations after configuring service interfaces and traffic.

### iosxr-asr9k-dscp-thresholds

**Buffers and WRED** · ASR 9000 IOS XR 7.9.x, WRED capable output queue · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=123)

Definition only. The line card, queue policy and traffic type determine effective thresholds and units.

**Verification required**  Read the installed policy and queue counters, verify units and measure early drops for marked and unmarked traffic.

### iosxr-ncs5500-tcam-ipv4-qualifiers

**TCAM and hardware profiles** · NCS 5500, compatible line card and ACL format profile · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/b-ip-addresses-cr-ncs5500/access-list-commands.html)

Line card location is illustrative. Selecting qualifiers changes which rules can be installed and may require a reload.

**Verification required**  Check the active key format and test ACL programming with one matching and one absent qualifier.

### iosxr-asr9k-ingress-pause

**Ethernet pause** · ASR 9000, eligible Ethernet interface and supported optic · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/ethernet-interface-commands.html)

Confirm ingress pause support and negotiation at both endpoints. The fixture makes no PFC assertion.

**Verification required**  Inspect negotiated settings and compare observed pause frames and transmitter response against an isolated traffic generator.

### iosxr-asr9k-unused-slice

**Chassis and stacking** · ASR 9000 IOS XR 7.4.x, admin configuration of a supported line card · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-4/system-management/configuration/guide/b-system-management-cg-asr9000-74x.pdf#page=95)

Only on a dedicated unused slice. Validate the mapping from slice to ports. Do not use the normal routing configuration context.

**Verification required**  On a spare card compare slice state, affected port inventory and measured power with the baseline and after restoration.

### iosxr-ncs5500-bgp-nsr-disabled

**Redundancy** · NCS 5500 dual RP lab with IOS XR 7.10.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/710x/b-bgp-cg-ncs5500-710x.pdf#page=152)

Negative control only. Disabling BGP NSR changes switchover behavior. Do not infer graceful restart or a system-wide redundancy change.

**Verification required**  Compare BGP state synchronization on the standby against the NSR-enabled baseline before a controlled switchover drill.

### iosxr-8k-lpm-banks

**Device resource behavior** · Cisco 8000, release and ASIC supporting LPM TCAM bank allocation · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/m-cisco-express-forwarding-commands.pdf#page=25)

Use the command syntax table for this option. The guide also names a stats command in its summary. Confirm the exact parser on hardware and plan for reload.

**Verification required**  Inspect installed forwarding profile and compare hardware IPv4 and IPv6 prefix occupancy under staged load.

### iosxr-entity-sensor-notifications

**Environmental alarms** · IOS XR platform with monitored sensor thresholds, community report · [Reference](https://community.cisco.com/t5/xr-os-and-platforms/cisco-ios-xr-device-entity-sensor-mib-response-is-not-coming/td-p/2539687)

Forum-derived candidate pending vendor and release confirmation. The relevant sensors, trap destination and SNMP policy must exist.

**Verification required**  Verify notification enablement and correlate a safe test event on a lab sensor with the received sensor threshold notification.

### iosxr-8000-loss-recovery-delay

**Link detection** · Cisco 8000 IOS XR physical Ethernet with a controlled link partner. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/ethernet-interface-commands.html)

A single command supplies both directions. A subsequent invocation replaces preceding values.

**Verification required**  Measure notification timing for short loss, persistent loss and restoration. Compare hardware state with protocol convergence.

### iosxr-8000-single-down-delay

**Link detection** · Cisco 8000 IOS XR physical Ethernet under controlled link interruptions. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/ethernet-interface-commands.html)

Only the down timer is explicit. The operational up timer depends on release defaults.

**Verification required**  Check the retained setting, obtain the effective up timer independently, and compare transitions with timestamped logs.

### iosxr-asr9k-port-mac-limit

**Port security** · ASR 9000 IOS XR 25.x Ethernet attachment circuit on a supported line card · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-25xx/implementing-multipoint-layer-2-services.html)

An access bridge port limits learned addresses to 32. This tests the limit action on an attachment circuit. Verify the service and line-card limits first. Sticky secure MAC support is outside this example.

**Verification required**  On a disposable link learn 32 distinct sources, then offer a 33rd. Inspect the learned count, unknown-unicast flooding and interface state. Confirm recovery after aging and rollback.

### iosxr-asr9k-dai-ipsg

**ARP inspection and IP source guard** · ASR 9000 IOS XR 25.x Ethernet attachment circuit on a supported line card · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-25xx/implementing-multipoint-layer-2-services.html)

Dynamic checks require DHCP snooping with valid bindings in the attachment circuit. Static clients require separate ARP ACLs or source bindings. Use only an isolated test port.

**Verification required**  Inspect per-attachment inspection and source guard state, verify a bound client and a mismatched test binding with separate ARP and IP counters. Check logging and service recovery after rollback.

### iosxr-8000-mstp-edge-bpduguard

**STP edge protection** · Cisco 8000 IOS XR physical Ethernet port participating in an MSTP instance · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/l2-bridging-loop-free-protection-w/l2-bridging-loop-free-protection.html)

Host-facing port with the supporting bridge domain, VLAN membership and MSTP instance already defined. Guard activation can disable the whole physical port and all subinterfaces.

**Verification required**  Check the forwarding transition and confirm guard state on the intended physical interface. Exercise a BPDU from a lab peer and verify the expected error state and recovery, including all affected subinterfaces.

### iosxr-8000-mab-single-host

**802.1X and MAB** · Cisco 8000 IOS XR physical Ethernet port on a release and line card supporting standalone MAB · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-security/configuration-guide/system-security-config-cisco8000/802-1x-and-mac-based-port-authentication/port-based-authentication-methods.html)

Single-host MAC authentication with a separately provisioned remote RADIUS server and authorized test identity. This example omits all keys and does not address fallback from 802.1X.

**Verification required**  Confirm profile attachment and test accepted and denied identities separately. Disconnect the isolated RADIUS peer, check the retry behavior and restore service. Verify unauthenticated traffic remains blocked.

### iosxr-asr9k-port-mac-limit-flood-trap

**Port security** · ASR 9000 IOS XR 25.x Ethernet attachment circuit on a supported line card · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-25xx/implementing-multipoint-layer-2-services.html)

Use only an isolated attachment with a lab trap receiver and synthetic addresses. Verify configured MAC capacity and the permitted flood domain.

**Verification required**  Offer a seventeenth source after the first sixteen have been learned. Check the counter, trap receipt and unknown-unicast forwarding within this bridge only. Restore the baseline.

### iosxr-asr9k-port-mac-limit-shutdown

**Port security** · ASR 9000 IOS XR 25.x Ethernet attachment circuit on a supported line card · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-25xx/implementing-multipoint-layer-2-services.html)

Potentially disruptive. A dedicated spare attachment and independent management access are prerequisites. Confirm support for both notification channels.

**Verification required**  Exercise the ninth source on the isolated attachment. Check service state and notifications. Restore the attachment and confirm traffic recovery after removing the additional source.

### iosxr-asr9k-dai-ipsg-source-only

**ARP inspection and IP source guard** · ASR 9000 IOS XR 25.x Ethernet attachment circuit on a supported line card · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-25xx/implementing-multipoint-layer-2-services.html)

Source guard on one attachment with logging. Provision DHCP snooping and the test binding separately. No inspection parameters are configured here.

**Verification required**  Compare traffic and logging for a valid binding and an unbound lab client. Ensure a neighboring attachment is unaffected, then restore the original policy.

### iosxr-asr9k-dai-ipsg-arp-only

**ARP inspection and IP source guard** · ASR 9000 IOS XR 25.x Ethernet attachment circuit on a supported line card · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-25xx/implementing-multipoint-layer-2-services.html)

An isolated Ethernet attachment uses three ARP address checks with logging. The lab must provide validated dynamic bindings or appropriate static ACL entries.

**Verification required**  Check inspection status for all three selectors. Compare accepted and denied ARP entries in the lab counters and ensure other interfaces retain their original policies.

### iosxr-8000-mstp-edge-bpduguard-root

**STP edge protection** · Cisco 8000 IOS XR physical Ethernet port participating in an MSTP instance · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/l2-bridging-loop-free-protection-w/l2-bridging-loop-free-protection.html)

Use an isolated downstream port in a defined MSTP topology. The lab must have a known root and separate path for recovery.

**Verification required**  Confirm the per-port guard flags without PortFast. Check root selection and topology notifications when the downstream lab peer changes, then restore baseline settings.

### iosxr-8000-mab-single-host-reauth

**802.1X and MAB** · Cisco 8000 IOS XR physical Ethernet port on a release and line card supporting standalone MAB · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-security/configuration-guide/system-security-config-cisco8000/802-1x-and-mac-based-port-authentication/port-based-authentication-methods.html)

Short reauthentication interval for an isolated lab with one endpoint and a dedicated RADIUS server. No server credentials or account identifiers are included.

**Verification required**  Measure reauthentication separately from retries during a controlled RADIUS outage. Confirm the short interval and restore normal timing after the test.

### iosxr-8000-mab-multi-auth

**802.1X and MAB** · Cisco 8000 IOS XR multi-auth MAB on a supported hardware variant from the 24.4.1 or later release-specific feature table · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-security/configuration-guide/system-security-config-cisco8000/802-1x-and-mac-based-port-authentication/port-based-authentication-methods.html)

Separate authentication for two test clients on a shared Ethernet port with a dedicated remote RADIUS service. Confirm multi-auth availability and per-port capacity on the selected platform.

**Verification required**  Authorize one endpoint and deny another. Confirm the outcomes independently, then remove one endpoint and verify that the remaining session follows its own authorization state.

### iosxr-8000-mstp-ethernet-region

**STP** · Cisco 8000 IOS XR MSTP over physical Ethernet and a preconfigured Ethernet bundle · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/l2-bridging-loop-free-protection-w/l2-bridging-loop-free-protection.html)

Every bridge in the test region needs the same name, revision and VLAN allocation. Preconfigure the isolated ports and the VLAN services independently.

**Verification required**  Compare region identifiers, VLAN mappings, digest and the elected root per tree. Check blocking and recovery using a controlled redundant topology.

### iosxr-ncs5500-ptp-hybrid-synce-input

**PTP and SyncE** · Cisco NCS 5500 with supported SyncE and PTP timing hardware, IOS XR 24.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/sysman/24xx/configuration/guide/b-system-management-cg-ncs5500-24xx/configuring-ptp.html)

Cisco NCS 5500 IOS XR 24.x hybrid timing configuration. Use only an Ethernet port with supported SyncE reception and a configured PTP receiver. This sets frequency selection and PTP time-of-day priorities. it does not provision a grandmaster, PTP profile, physical timing source, or port capability.

**Verification required**  Check show frequency synchronization selection and show ptp platform servo after a valid Ethernet frequency source and PTP transmitter are connected.

### iosxr-ncs5500-ptp-synce-source-affinity

**PTP and SyncE** · Cisco NCS 5500 with PTP and SyncE inputs in hybrid mode, IOS XR 24.4.1 or later · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/sysman/24xx/configuration/guide/b-system-management-cg-ncs5500-24xx/configuring-ptp.html)

Cisco IOS XR NCS 5500 Release 24.4.1 or later. This preference links SyncE source selection to the selected PTP receiver only among equal candidates. lower-quality or lower-priority SyncE sources still follow normal G.781 selection. The interface must be visible in show frequency synchronization selection.

**Verification required**  Confirm the preference in show running-config frequency synchronization and inspect selected SyncE/PTP inputs and lock state.

### iosxr-8000-entity-sensor-variant

**Environmental alarms** · Cisco 8000 IOS XR entity and sensor notification families · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-snmp-server-commands.html)

Cisco 8000 IOS XR 7.x command reference. Enables entity modification and sensor notifications. Hardware support, notification receiver, and task authorization must be checked on the target.

**Verification required**  Confirm both notification family commands in the running configuration.

### iosxr-ncs5500-breakout-4x25-pair-variant

**Breakout and lanes** · Cisco NCS 5500 with a supported line card at location 0/RP0/CPU0, IOS XR 25.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/interfaces/25xx/configuration/guide/b-interfaces-hardware-component-cg-ncs5500-25xx/preconfiguring-physical-interfaces.pdf#page=8)

Cisco NCS 5500 IOS XR 25.x; an even/odd port pair is selected for the documented 4x25 mode. Pair eligibility and optics are line-card/port-group specific and a pair cannot be treated as four software-only lanes.

**Verification required**  Verify the resulting four 25G child interfaces, disabled sibling behavior, optics and line-card state on the exact pair.

### iosxr-ncs5500-breakout-4x10-variant

**Breakout and lanes** · Cisco NCS 5500 with a supported line card at location 0/RP0/CPU0, IOS XR 25.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/interfaces/25xx/configuration/guide/b-interfaces-hardware-component-cg-ncs5500-25xx/preconfiguring-physical-interfaces.pdf#page=8)

Cisco NCS 5500 IOS XR 25.x; the source documents 4x10 mode using an even/odd pair. This model does not capture per-line-card port limits or other mode combinations.

**Verification required**  Verify the four 10G child interfaces, port-group conflicts, compatible optics and forwarding state in a lab.

### iosxr-ncs5500-pfc-100g-interface

**Lossless Ethernet** · Cisco NCS 5500 100G physical Ethernet port, IOS XR 26.x · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/interfaces/26xx/configuration/guide/b-interfaces-hardware-component-cg-ncs5500-26xx/configuring-ethernet-interfaces.html)

IOS XR 26.x NCS 5500 with a PFC-qualified 40G or 100G physical port, required 8-priority egress queueing profile, compatible line-card PFC profile, and matching peer. PFC settings must be consistent across bundle members if a bundle is present; this example deliberately uses a standalone port.

**Verification required**  show controllers HundredGigE0/0/0/1 priority-flow-control reports per-CoS state and counters. Verify line-card prerequisites separately.

### iosxr-asr9k-unused-slice-power-save-clear

**Chassis and stacking** · Cisco ASR 9000 IOS XR admin configuration, supported line-card location, slice 1 through 3 only · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/system_management/command/reference/b-system-managment-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)

Synthetic offline sample for the documented no form. Slice 3 is a synthetic target in the documented 1 through 3 range.

**Verification required**  Parse removal of the power-saving option offline. Physical port restoration and traffic recovery need separate lab evidence.

### iosxr-iccp-attachment-1

**Multichassis aggregation** · Cisco ASR 9000 pair running IOS XR 26.x with mLACP-capable Ethernet line cards · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html)

Synthetic directly connected LDP router IDs, reciprocal ICCP peers, matching system and bundle MACs, distinct nodes and one active Ethernet member per attachment point. The dual-homed partner and traffic tests are external.

**Verification required**  Compare peer LDP sessions and group state, then check DHD partner identity, selected links, packet loss on isolation and recovery.

### iosxr-iccp-attachment-2

**Multichassis aggregation** · Cisco ASR 9000 pair running IOS XR 26.x with mLACP-capable Ethernet line cards · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html)

Synthetic directly connected LDP router IDs, reciprocal ICCP peers, matching system and bundle MACs, distinct nodes and one active Ethernet member per attachment point. The dual-homed partner and traffic tests are external.

**Verification required**  Compare peer LDP sessions and group state, then check DHD partner identity, selected links, packet loss on isolation and recovery.

### iosxr-resources-wide-entries-shortened

**Device resource behavior** · Cisco 8000 IOS XR 24.1.1 or later on eligible hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/m-cisco-express-forwarding-commands.pdf#page=25)

One 8000-family LPM profile per device. Verify release and hardware support and account for competing packet classification resources. Do not assume support on the 8010.

**Verification required**  Review the pre-change FIB distribution and available ACL resources. After the lab reload verify effective mode, IPv4 and IPv6 prefix lengths, installed entries and classifier behavior.

### iosxr-resources-full-scale

**Device resource behavior** · Cisco 8700 K100 fixed platform, supported IOS XR 25.2.1 release or later · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/m-cisco-express-forwarding-commands.pdf#page=25)

One 8000-family LPM profile per device. Verify release and hardware support and account for competing packet classification resources. Do not assume support on the 8010.

**Verification required**  Review the pre-change FIB distribution and available ACL resources. After the lab reload verify effective mode, IPv4 and IPv6 prefix lengths, installed entries and classifier behavior.

### iosxr-resources-ipv6-common

**TCAM and hardware profiles** · NCS 5500 IOS XR with a compatible ingress user-defined ACL key on the selected line card · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/b-ip-addresses-cr-ncs5500/access-list-commands.html)

The selected qualifier order follows the IPv6 common ACL example. Physical line-card location is synthetic. Avoid mixing this NCS profile with Cisco 8000 route-scale controls.

**Verification required**  Confirm location and reload requirements. Verify the active key and each programmed classifier after activation. Exercise allowed and denied IPv6 traffic in the intended direction.

### iosxr-asr9k-cts-enable-enhanced-ethernet

**TrustSec** · Cisco ASR 9000 IOS XR, Enhanced Ethernet line cards · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/security/command/reference/b-system-security-cr-asr9k/b-system-security-cr-71x-asr9k_chapter_010.html)

Cisco IOS XR ASR 9000 command reference. Global configuration enables CTS for all ASR 9000 Enhanced Ethernet line cards so interfaces can propagate CTS packets. This does not configure SGT classification, policy, authentication, or enforcement. Verify exact chassis and line-card support before deployment.

**Verification required**  Check every installed line card and the documented controller readback on each test port. Confirm observed tag propagation at a peer. Verify classification and enforcement separately.

### iosxr-asr9k-admin-slice-1-save

**Chassis and stacking** · ASR 9000 admin-config only. Confirm the exact line card, release and slice-to-port map. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)

Synthetic administration body for supported Ethernet hardware. This is a configuration projection only. Power saving removes interfaces and drops their traffic.

**Verification required**  Check the saved enable or removal state and location for every slice through the dedicated administration parser. Require offline port mapping and an approved hardware maintenance plan before any physical testing.

### iosxr-asr9k-admin-slice-1-restore

**Chassis and stacking** · ASR 9000 admin-config only. Confirm the exact line card, release and slice-to-port map. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)

Synthetic administration body for supported Ethernet hardware. This is a configuration projection only. Power saving removes interfaces and drops their traffic.

**Verification required**  Check the saved enable or removal state and location for every slice through the dedicated administration parser. Require offline port mapping and an approved hardware maintenance plan before any physical testing.

### iosxr-asr9k-admin-slice-2-save

**Chassis and stacking** · ASR 9000 admin-config only. Confirm the exact line card, release and slice-to-port map. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)

Synthetic administration body for supported Ethernet hardware. This is a configuration projection only. Power saving removes interfaces and drops their traffic.

**Verification required**  Check the saved enable or removal state and location for every slice through the dedicated administration parser. Require offline port mapping and an approved hardware maintenance plan before any physical testing.

### iosxr-asr9k-admin-slice-2-restore

**Chassis and stacking** · ASR 9000 admin-config only. Confirm the exact line card, release and slice-to-port map. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)

Synthetic administration body for supported Ethernet hardware. This is a configuration projection only. Power saving removes interfaces and drops their traffic.

**Verification required**  Check the saved enable or removal state and location for every slice through the dedicated administration parser. Require offline port mapping and an approved hardware maintenance plan before any physical testing.

### iosxr-asr9k-admin-two-slices

**Chassis and stacking** · ASR 9000 admin-config only. Confirm the exact line card, release and slice-to-port map. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)

Synthetic administration body for supported Ethernet hardware. This is a configuration projection only. Power saving removes interfaces and drops their traffic.

**Verification required**  Check the saved enable or removal state and location for every slice through the dedicated administration parser. Require offline port mapping and an approved hardware maintenance plan before any physical testing.

### iosxr-asr9k-admin-different-cards

**Chassis and stacking** · ASR 9000 admin-config only. Confirm the exact line card, release and slice-to-port map. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)

Synthetic administration body for supported Ethernet hardware. This is a configuration projection only. Power saving removes interfaces and drops their traffic.

**Verification required**  Check the saved enable or removal state and location for every slice through the dedicated administration parser. Require offline port mapping and an approved hardware maintenance plan before any physical testing.

### iosxr-asr9k-nv-8011-4g24y

**Fabric extenders** · ASR 9000 host, IOS XR 26.2.1, 8011-4G24Y4H-I satellite · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=80)

Host fragment with fictional serial numbers. Verify the fifth-generation high-density Ethernet line card, compatible 100G inter-chassis link mode and actual TenGigE access port map. Timing and automatic discovery are separate.

**Verification required**  In an isolated rack verify host inventory, serial and inter-chassis link state, compare the remote port map with the intended satellite, then interrupt one link and verify affected ports and recovery.

### iosxr-asr9k-nv-8011-32y

**Fabric extenders** · ASR 9000 host, IOS XR 26.2.1, 8011-32Y8L2H2FH satellite · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=80)

Host fragment with fictional serial numbers. Verify the fifth-generation high-density Ethernet line card, compatible 100G inter-chassis link mode and actual TenGigE access port map. Timing and automatic discovery are separate.

**Verification required**  In an isolated rack verify host inventory, serial and inter-chassis link state, compare the remote port map with the intended satellite, then interrupt one link and verify affected ports and recovery.

### iosxr-asr9k-nv-8011-dual

**Fabric extenders** · ASR 9000 host, IOS XR 26.2.1, 8011-4G24Y4H-I and 8011-32Y8L2H2FH satellites · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=80)

Host fragment with fictional serial numbers. Verify the fifth-generation high-density Ethernet line card, compatible 100G inter-chassis link mode and actual TenGigE access port map. Timing and automatic discovery are separate.

**Verification required**  In an isolated rack verify host inventory, serial and inter-chassis link state, compare the remote port map with the intended satellite, then interrupt one link and verify affected ports and recovery.

### iosxr-fpd-enable

**Boot and upgrade** · Cisco 8000 on a supported IOS XR release, in global configuration. Physical firmware and power supplies required. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

Automatic firmware upgrades are explicitly enabled. No power supply default is assumed.

**Verification required**  Confirm the saved policy and the release's effective list of eligible components.

### iosxr-fpd-disable

**Boot and upgrade** · Cisco 8000 on a supported IOS XR release, in global configuration. Physical firmware and power supplies required. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

Automatic firmware upgrades are explicitly disabled without specifying a reload policy.

**Verification required**  Compare the effective policy and the version requirements of each installed component.

### iosxr-fpd-psu-included

**Boot and upgrade** · Cisco 8000 on a supported IOS XR release, in global configuration. Physical firmware and power supplies required. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

Power modules should participate in automatic firmware updates. The release and chassis must support this override.

**Verification required**  Check the effective power module policy, supply redundancy and module revisions in a maintenance lab.

### iosxr-fpd-psu-included-fragment

**Boot and upgrade** · Cisco 8000 on a supported IOS XR release, in global configuration. Physical firmware and power supplies required. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/b-setup-and-upgrade-cisco8k/m_upgrading_fpd_on_cisco_ios_xr_software-8k.pdf#page=10)

This partial input selects whether power modules should participate in automatic firmware updates. The upgrade switch is absent.

**Verification required**  Retrieve the global auto-upgrade setting before interpreting the power module override.

### iosxr-fpd-psu-included-manual-reload

**Boot and upgrade** · Cisco 8000 on a supported IOS XR release, in global configuration. Physical firmware and power supplies required. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/b-setup-and-upgrade-cisco8k/m_upgrading_fpd_on_cisco_ios_xr_software-8k.pdf#page=10)

Power modules should participate in automatic firmware updates on a compatible release. Automatic card reload is disabled separately.

**Verification required**  Check the saved override and distinguish a pending reload from an active firmware revision.

### iosxr-fpd-psu-excluded

**Boot and upgrade** · Cisco 8000 on a supported IOS XR release, in global configuration. Physical firmware and power supplies required. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

Power modules should stay outside automatic firmware updates. The release and chassis must support this override.

**Verification required**  Check the effective power module policy, supply redundancy and module revisions in a maintenance lab.

### iosxr-fpd-psu-excluded-fragment

**Boot and upgrade** · Cisco 8000 on a supported IOS XR release, in global configuration. Physical firmware and power supplies required. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/b-setup-and-upgrade-cisco8k/m_upgrading_fpd_on_cisco_ios_xr_software-8k.pdf#page=10)

This partial input selects whether power modules should stay outside automatic firmware updates. The upgrade switch is absent.

**Verification required**  Retrieve the global auto-upgrade setting before interpreting the power module override.

### iosxr-fpd-psu-excluded-manual-reload

**Boot and upgrade** · Cisco 8000 on a supported IOS XR release, in global configuration. Physical firmware and power supplies required. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/b-setup-and-upgrade-cisco8k/m_upgrading_fpd_on_cisco_ios_xr_software-8k.pdf#page=10)

Power modules should stay outside automatic firmware updates on a compatible release. Automatic card reload is disabled separately.

**Verification required**  Check the saved override and distinguish a pending reload from an active firmware revision.

### iosxr-fpd-auto-reload-enable

**Boot and upgrade** · ASR 9000 running 64-bit IOS XR with supported field-programmable devices. These are XR global settings, outside System Admin. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/system_management/command/reference/b-system-managment-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)

Automatic line card reload after a firmware upgrade is explicitly permitted. The upgrade policy is outside this fragment.

**Verification required**  Verify the complete upgrade policy and which cards are eligible for automatic reload.

### iosxr-fpd-upgrade-reload-enable

**Boot and upgrade** · ASR 9000 running 64-bit IOS XR with supported field-programmable devices. These are XR global settings, outside System Admin. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/system-setup/configuration/guide/b-system-setup-cg-asr9000-26xx/m_upgrading_fpd_on_cisco_ios_xr_software.html)

Firmware upgrade is automatic. A subsequent line card reload is permitted on supported hardware.

**Verification required**  After an approved change in an isolated rack compare running and programmed revisions and line card availability.

### iosxr-fpd-auto-reload-disable

**Boot and upgrade** · ASR 9000 running 64-bit IOS XR with supported field-programmable devices. These are XR global settings, outside System Admin. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/system_management/command/reference/b-system-managment-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)

Automatic line card reload after a firmware upgrade is explicitly suppressed. The upgrade policy is outside this fragment.

**Verification required**  Verify the complete upgrade policy and which cards are eligible for automatic reload.

### iosxr-fpd-upgrade-reload-disable

**Boot and upgrade** · ASR 9000 running 64-bit IOS XR with supported field-programmable devices. These are XR global settings, outside System Admin. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/system-setup/configuration/guide/b-system-setup-cg-asr9000-26xx/m_upgrading_fpd_on_cisco_ios_xr_software.html)

Firmware upgrade is automatic. A subsequent line card reload is suppressed on supported hardware.

**Verification required**  After an approved change in an isolated rack compare running and programmed revisions and line card availability.

### iosxr-fpd-manual-maintenance

**Boot and upgrade** · ASR 9000 running 64-bit IOS XR with supported field-programmable devices. These are XR global settings, outside System Admin. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/system-setup/configuration/guide/b-system-setup-cg-asr9000-26xx/m_upgrading_fpd_on_cisco_ios_xr_software.html)

Both automatic actions are explicitly disabled. Manual work may still be pending.

**Verification required**  Compare both saved states and inspect pending upgrades and activation requirements.

### iosxr-npu-fixed-low

**Chassis and stacking** · Cisco 8200 fixed chassis with a Q200 processor on supported IOS XR software. Physical chassis restart required to check the resulting mode. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

The router-wide low profile targets a Q200 fixed chassis without a card selector.

**Verification required**  Compare the requested mode with the effective processor mode after an approved chassis restart.

### iosxr-npu-fixed-medium

**Chassis and stacking** · Cisco 8200 fixed chassis with a Q200 processor on supported IOS XR software. Physical chassis restart required to check the resulting mode. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

The router-wide medium profile targets a Q200 fixed chassis without a card selector.

**Verification required**  Compare the requested mode with the effective processor mode after an approved chassis restart.

### iosxr-npu-fixed-high

**Chassis and stacking** · Cisco 8200 fixed chassis with a Q200 processor on supported IOS XR software. Physical chassis restart required to check the resulting mode. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

The router-wide high profile targets a Q200 fixed chassis without a card selector.

**Verification required**  Compare the requested mode with the effective processor mode after an approved chassis restart.

### iosxr-npu-fabric-low

**Chassis and stacking** · Cisco 8800 modular chassis. Verify Q200 card part numbers and release compatibility before interpreting the profile. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

The low setting selects the fabric cards as a group without a line card location.

**Verification required**  Compare fabric card mode and health after an approved chassis restart.

### iosxr-npu-line-card-low

**Chassis and stacking** · Cisco 8800 modular chassis. Verify Q200 card part numbers and release compatibility before interpreting the profile. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

The low setting targets only the line card in slot one.

**Verification required**  Verify the card part number and check effective mode on the target and an unchanged neighbor after a card reload.

### iosxr-npu-fabric-medium

**Chassis and stacking** · Cisco 8800 modular chassis. Verify Q200 card part numbers and release compatibility before interpreting the profile. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

The medium setting selects the fabric cards as a group without a line card location.

**Verification required**  Compare fabric card mode and health after an approved chassis restart.

### iosxr-npu-line-card-medium

**Chassis and stacking** · Cisco 8800 modular chassis. Verify Q200 card part numbers and release compatibility before interpreting the profile. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

The medium setting targets only the line card in slot one.

**Verification required**  Verify the card part number and check effective mode on the target and an unchanged neighbor after a card reload.

### iosxr-npu-fabric-high

**Chassis and stacking** · Cisco 8800 modular chassis. Verify Q200 card part numbers and release compatibility before interpreting the profile. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

The high setting selects the fabric cards as a group without a line card location.

**Verification required**  Compare fabric card mode and health after an approved chassis restart.

### iosxr-npu-line-card-high

**Chassis and stacking** · Cisco 8800 modular chassis. Verify Q200 card part numbers and release compatibility before interpreting the profile. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

The high setting targets only the line card in slot one. High mode excludes 88-LC0-36FH-M and 88-LC0-34H14FH.

**Verification required**  Verify the card part number and check effective mode on the target and an unchanged neighbor after a card reload.

### iosxr-npu-fabric-and-line-card

**Chassis and stacking** · Cisco 8800 modular chassis. Verify Q200 card part numbers and release compatibility before interpreting the profile. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

The common fabric profile differs from the setting for one line card. The lowercase CPU location names the same node.

**Verification required**  Verify both scopes independently after an approved restart. Check the line card by its canonical location.

### iosxr-npu-mixed-line-cards

**Chassis and stacking** · Cisco 8800 modular chassis. Verify Q200 card part numbers and release compatibility before interpreting the profile. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

Each line card has its own power profile. The second card must support high mode.

**Verification required**  Confirm both card identities, active profiles and link health after planned card reloads.

### iosxr-power-limit

**Chassis and stacking** · Cisco 8000 modular hardware on a release supporting the named XR global setting. Power feeds and module inventory must match the lab. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

The configured maximum is 20000 watts. This value is illustrative and depends on installed supplies and chassis demand.

**Verification required**  Compare the limit with installed capacity and minimum chassis demand, then inspect reservation alarms.

### iosxr-power-feed-single

**Chassis and stacking** · Cisco 8000 modular hardware on a release supporting the named XR global setting. Power feeds and module inventory must match the lab. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

The single-fault setting uses 2400 watts per feed on a compatible power supply.

**Verification required**  Verify the wiring, capacity of one feed and the reported redundancy budget against the planned failure model.

### iosxr-power-limit-feed-single

**Chassis and stacking** · Cisco 8000 modular hardware on a release supporting the named XR global setting. Power feeds and module inventory must match the lab. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

The chassis ceiling and the single-fault feed calculation specify different quantities. Their joint feasibility depends on the power system.

**Verification required**  Check both saved values and confirm the platform admits the intended load with the selected feed protection.

### iosxr-power-feed-dual

**Chassis and stacking** · Cisco 8000 modular hardware on a release supporting the named XR global setting. Power feeds and module inventory must match the lab. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

The dual-fault setting uses 2400 watts per feed on a compatible power supply.

**Verification required**  Verify the wiring, capacity of one feed and the reported redundancy budget against the planned failure model.

### iosxr-power-limit-feed-dual

**Chassis and stacking** · Cisco 8000 modular hardware on a release supporting the named XR global setting. Power feeds and module inventory must match the lab. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

The chassis ceiling and the dual-fault feed calculation specify different quantities. Their joint feasibility depends on the power system.

**Verification required**  Check both saved values and confirm the platform admits the intended load with the selected feed protection.

### iosxr-line-card-shutdown

**Chassis and stacking** · Cisco 8000 modular hardware on a release supporting the named XR global setting. Power feeds and module inventory must match the lab. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

The global setting removes power from one numbered node. It must never be applied on a live path as a test.

**Verification required**  In a disconnected rack check the target slot, service impact, power state and restoration procedure.

### iosxr-line-card-shutdown-pair

**Chassis and stacking** · Cisco 8000 modular hardware on a release supporting the named XR global setting. Power feeds and module inventory must match the lab. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

Two distinct numbered nodes have administrative shutdown configured. Other slots have no declaration here.

**Verification required**  Confirm exact slot identities and verify the unaffected cards remain available in an isolated rack.

### iosxr-fabric-fec-monitor-disabled

**Chassis and stacking** · Cisco 8000 modular hardware on a release supporting the named XR global setting. Power feeds and module inventory must match the lab. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

Disabling fabric error monitoring is distinct from configuring Ethernet port forward error correction.

**Verification required**  Check monitoring and alarm state and confirm port error correction settings are unchanged.

### iosxr-l2-ra-access-port

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

A host-facing Layer 2 port filters inbound router advertisements and explicitly permits other IPv6 traffic.

**Verification required**  Send authorized lab advertisements and normal neighbor discovery from a test host. Check drops, permitted traffic and counters.

### iosxr-l2-ra-running-view

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The running view has a separate Layer 2 transport line and a spaced Ethernet name. It describes the same ingress attachment.

**Verification required**  Compare the canonical interface identity, Layer 2 mode and ingress binding with the compact form.

### iosxr-l2-ra-bundle

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The bundle is the policy target. The configuration says nothing about individual member ports.

**Verification required**  Exercise each active member, check hardware locations and confirm attachment after a member changes state.

### iosxr-l2-ra-shared

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

Two distinct bridge attachments share one IPv6 filter. The physical port is outside the bundle.

**Verification required**  Confirm the effective list on both targets and verify removal from one leaves the other protected.

### iosxr-l2-ra-trusted-source

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

An earlier source exception permits one link-local address. The address alone cannot authenticate a router.

**Verification required**  Review whether the exception is appropriate. Test both source addresses in isolation and verify the intended entry counters.

### iosxr-l2-ra-source-prefix

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The deny selects only link-local sources. Other IPv6 sources fall through to the later permit.

**Verification required**  Test the prefix boundary and inspect whether other sources match the subsequent permit.

### iosxr-l2-ra-destination

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The multicast match leaves unicast advertisements outside this deny.

**Verification required**  Check multicast and unicast advertisements independently and record which rule counts each packet.

### iosxr-l2-ra-type-number

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

This variant combines the numeric XR IPv6 ACL form with a bridged port. Verify spelling on the target release.

**Verification required**  Check candidate acceptance and read back the actual protocol and message spelling before testing type 134.

### iosxr-l2-ra-type-and-code

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

An explicit type and code narrows the match compared with a type-only filter. This is a proposed XR variant.

**Verification required**  Verify the committed type and code and compare matching and nonmatching code values on test traffic.

### iosxr-l2-ra-deny-only

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The excerpt contains no general IPv6 permit. Treat implicit behavior and the risk of blocking other packets as unresolved.

**Verification required**  Check ordinary IPv6 traffic, neighbor discovery and any implicit rules in addition to the targeted advertisements.

### iosxr-l2-ra-early-permit

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

Negative control. An unconditional earlier permit leaves the later deny unreachable.

**Verification required**  Confirm Rosetta flags rule order. In an isolated test compare the counters with the corrected policy.

### iosxr-l2-ra-early-icmp

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

Negative control. An earlier permit allows all router advertisements before the deny.

**Verification required**  Review rule sequence and verify that an earlier matching permit defeats the intended denial.

### iosxr-l2-ra-combined-port

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

Ethernet, IPv4 and IPv6 lists can coexist on a physical main port. Each family has its own policy.

**Verification required**  Check the three bindings and include Ethernet frames that pass the MAC filter when verifying the IPv6 ACL.

### iosxr-l2-ra-stats-conflict

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

Negative control. Hardware collection of permit statistics conflicts with Layer 2 IP filtering on the documented platform.

**Verification required**  Confirm the conflicting profile is flagged offline. Do not attempt to apply this combination to a live router.

### iosxr-l2-ra-stats-disabled

**IPv6 first-hop security** · Cisco 8000 main Ethernet and bundle Layer 2 ports on a compatible line card and release. Check filter order, hardware programming and permit statistics separately. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

An explicit removal of the permit statistics profile describes intent only. A reload may still be pending.

**Verification required**  Inspect the active hardware profile and confirm the required reload in an isolated maintenance window before testing.

### iosxr-l2-ipv4-physical-ingress

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV4 list applies to the physical main interface. The ingress attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv4-physical-egress

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV4 list applies to the physical main interface. The egress attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv4-physical-paired

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV4 list applies to the physical main interface. The paired attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv4-bundle-ingress

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV4 list applies to the bundle main interface. The ingress attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv4-bundle-egress

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV4 list applies to the bundle main interface. The egress attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv4-bundle-paired

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV4 list applies to the bundle main interface. The paired attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv6-physical-ingress

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV6 list applies to the physical main interface. The ingress attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv6-physical-egress

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV6 list applies to the physical main interface. The egress attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv6-physical-paired

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV6 list applies to the physical main interface. The paired attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv6-bundle-ingress

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV6 list applies to the bundle main interface. The ingress attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv6-bundle-egress

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV6 list applies to the bundle main interface. The egress attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-ipv6-bundle-paired

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The IPV6 list applies to the bundle main interface. The paired attachment is independent of the other IP family.

**Verification required**  Confirm the active hardware list in each specified direction. Test both matching and permitted traffic through the bridge.

### iosxr-l2-bundle-mixed-directions

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

IPv4 applies on entry and IPv6 on exit. Only platforms supporting egress ACLs can realize this combination.

**Verification required**  Check each family in both directions. The reverse direction must be measured separately.

### iosxr-l2-ra-egress-only

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The advertisement rule is attached only on exit. This example cannot establish ingress protection from a host.

**Verification required**  Verify the outgoing path and confirm inbound router advertisements are outside this attachment.

### iosxr-l2-binding-fragment

**ACL bindings** · Cisco 8000 full Ethernet or bundle Layer 2 interface with compatible processor and software. Egress requires applicable 26.4.1 or later support. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The interface excerpt lacks an IPv6 ACL definition. A complete device check must report a missing reference.

**Verification required**  Retrieve the full IPv6 ACL and verify the referenced list and its order before assessing protection.

### iosxr-l2-mac-port-ingress

**MAC ACLs** · Cisco 8000 Layer 2 main port, on a qualified processor and release. Egress MAC filtering requires compatible 26.4.1 or later hardware. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The port carries an explicit ingress Ethernet binding. The specific EtherType precedes a broader host-pair rule.

**Verification required**  Read back bindings and verify host-pair counters for IPv4 and other EtherTypes in both directions.

### iosxr-l2-mac-port-egress

**MAC ACLs** · Cisco 8000 Layer 2 main port, on a qualified processor and release. Egress MAC filtering requires compatible 26.4.1 or later hardware. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The port carries an explicit egress Ethernet binding. The specific EtherType precedes a broader host-pair rule.

**Verification required**  Read back bindings and verify host-pair counters for IPv4 and other EtherTypes in both directions.

### iosxr-l2-mac-port-both

**MAC ACLs** · Cisco 8000 Layer 2 main port, on a qualified processor and release. Egress MAC filtering requires compatible 26.4.1 or later hardware. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The port carries an explicit both Ethernet binding. The specific EtherType precedes a broader host-pair rule.

**Verification required**  Read back bindings and verify host-pair counters for IPv4 and other EtherTypes in both directions.

### iosxr-l2-mac-bundle-ingress

**MAC ACLs** · Cisco 8000 Layer 2 main port, on a qualified processor and release. Egress MAC filtering requires compatible 26.4.1 or later hardware. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The bundle carries an explicit ingress Ethernet binding. The specific EtherType precedes a broader host-pair rule.

**Verification required**  Read back bindings and verify host-pair counters for IPv4 and other EtherTypes in both directions.

### iosxr-l2-mac-bundle-egress

**MAC ACLs** · Cisco 8000 Layer 2 main port, on a qualified processor and release. Egress MAC filtering requires compatible 26.4.1 or later hardware. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The bundle carries an explicit egress Ethernet binding. The specific EtherType precedes a broader host-pair rule.

**Verification required**  Read back bindings and verify host-pair counters for IPv4 and other EtherTypes in both directions.

### iosxr-l2-mac-bundle-both

**MAC ACLs** · Cisco 8000 Layer 2 main port, on a qualified processor and release. Egress MAC filtering requires compatible 26.4.1 or later hardware. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

The bundle carries an explicit both Ethernet binding. The specific EtherType precedes a broader host-pair rule.

**Verification required**  Read back bindings and verify host-pair counters for IPv4 and other EtherTypes in both directions.

### iosxr-acl-stats-enabled

**TCAM and hardware profiles** · Cisco 8000 global ACL permit statistics selection on supported XR software. Hardware activation can require a card or router reload. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/access-list-commands.pdf#page=30)

Permit counters are requested. The profile may interfere with other hardware accounting features.

**Verification required**  Inspect the active profile and supported counters including the documented FlowSpec and MPLS limitations.

### iosxr-acl-stats-disabled

**TCAM and hardware profiles** · Cisco 8000 global ACL permit statistics selection on supported XR software. Hardware activation can require a card or router reload. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/access-list-commands.pdf#page=30)

The explicit removal command differs from an omitted hardware profile.

**Verification required**  Check the active hardware state and verify any card or router restart requirement before attaching a bridge filter.

### iosxr-asr9k-cgn-firewall-session

**Firewall** · Cisco ASR 9000, IOS XR 26.x CGv6 guide, NAT44 on a physical VSM. Requires an isolated service and inside VRF. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=132)

The bare check has no explicit difference window. Service setup and the VRF mapping are external.

**Verification required**  Check the running configuration for a bare command and compare NAT44 sequence counters before and after a controlled TCP session.

### iosxr-asr9k-cgn-firewall-window-zero

**Firewall** · Cisco ASR 9000, IOS XR 26.x CGv6 guide, NAT44 on a physical VSM. Requires an isolated service and inside VRF. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=54)

Zero is the documented lower bound. The device may normalize it on readback.

**Verification required**  Check whether zero survives a commit and readback. Compare session counters and TCP delivery with the bare form.

### iosxr-asr9k-cgn-firewall-window-maximum

**Firewall** · Cisco ASR 9000, IOS XR 26.x CGv6 guide, NAT44 on a physical VSM. Requires an isolated service and inside VRF. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=54)

The upper bound comes from the procedure. The value is synthetic and is not an operating recommendation.

**Verification required**  Record acceptance, readback and session counters at the upper bound. Restore the lab baseline before the next check.

### iosxr-asr9k-cgn-firewall-endpoint

**Firewall** · Cisco ASR 9000, IOS XR 26.x CGv6 guide, NAT44 on a physical VSM. Requires an isolated service and inside VRF. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=56)

The service has an existing translation. The remote address and port both participate in return filtering.

**Verification required**  Compare replies from the original endpoint and a different port on that same address. Record accepted and dropped counts per VRF.

### iosxr-asr9k-cgn-firewall-address-only

**Firewall** · Cisco ASR 9000, IOS XR 26.x CGv6 guide, NAT44 on a physical VSM. Requires an isolated service and inside VRF. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=56)

The remote address still matters when matching the remote port is disabled.

**Verification required**  Compare replies from the original endpoint, another port on the same host and a separate host with the same port. Check counters and delivery.

### iosxr-asr9k-cgn-firewall-mapped

**Firewall** · Cisco ASR 9000, IOS XR 26.x CGv6 guide, NAT44 on a physical VSM. Requires an isolated service and inside VRF. · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=54)

Combines separate mapping, filter and sequence examples. Verify compatibility on the exact build with an existing service application and isolated Ethernet peers.

**Verification required**  Read back the complete VRF hierarchy. Match NAT44 session entries, return-filter counters and TCP delivery to each VRF and confirm removal restores the lab baseline.

### iosxr-gigabit-negotiation-enable

**Port speed and duplex** · Cisco ASR 9000 IOS XR Gigabit Ethernet with compatible hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/ethernet-interface-commands.html)

Confirm support for the installed 1GE optic and check the actual negotiated rate at both ends.

**Verification required**  Compare the saved negotiation state and actual port speed on both ends. Test the link after a restart with compatible media.

### iosxr-gigabit-negotiation-disable

**Port speed and duplex** · Cisco ASR 9000 IOS XR Gigabit Ethernet with compatible hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/ethernet-interface-commands.html)

Check that the installed module supports disabling negotiation and that the peer has a compatible manual mode.

**Verification required**  Compare the saved negotiation state and actual port speed on both ends. Test the link after a restart with compatible media.

### iosxr-gigabit-negotiation-fixed-100

**Port speed and duplex** · Cisco ASR 9000 IOS XR Gigabit Ethernet with compatible hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/ethernet-interface-commands.html)

Assume a supported 1GE copper SFP and speed command. Confirm the card, PHY, port type, forced rate and matching peer. Do not apply to an optical port.

**Verification required**  Compare the saved negotiation state and actual port speed on both ends. Test the link after a restart with compatible media.

### iosxr-gigabit-negotiation-fixed-10

**Port speed and duplex** · Cisco ASR 9000 IOS XR Gigabit Ethernet with compatible hardware · [Reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/ethernet-interface-commands.html)

Requires a compatible copper SFP and low-speed partner. Confirm speed support on the line card before trying this combination.

**Verification required**  Compare the saved negotiation state and actual port speed on both ends. Test the link after a restart with compatible media.

### iosxr-etree-traffic-hub

**Private VLAN** · Cisco 8000 with a supported line card and release for split-horizon groups. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/split-horizon-groups.html)

Three spokes use one optional split-horizon group and a fourth attachment reaches an unrestricted gateway.

**Verification required**  Confirm three group 2 attachments and one group 0 port. Send known unicast, unknown unicast, multicast and broadcast from each attachment. Verify the gateway control and all six blocked spoke directions.

### iosxr-etree-traffic-remote

**EVPN** · Cisco IOS XR 8000 EVPN E-Tree per-attachment mode on supported line cards and software. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/evpn/evpn-config-cisco8000/wrapper-evpn-e-tree-for-evpn-e-lan/e-tree-implementation-scenarios.html)

The local EVI mixes leaf and root sites. Send from both local and remote origins using a compatible peer that advertises E-Tree leaf labels.

**Verification required**  Confirm advertised leaf attributes and labels. Verify two-way delivery to roots, blocked local and remote leaf pairs, then remove one leaf assignment and check restored delivery.

### iosxr-etree-traffic-irb

**EVPN** · NCS 5500 IOS XR 25.x with supported IRB and Ethernet Tree hardware. Exclude NCS57 line cards. · [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/25xx/configuration/guide/b-l2vpn-cg-ncs5500-25xx/m-configure-evpn-irb-ncs5500.html)

Routed service with two subscriber ports in a leaf EVI. The BVI remains a root. Confirm the release supports the selected IRB design.

**Verification required**  Confirm the EVI leaf label and both subscriber MAC advertisements. Verify ARP for the BVI, routed connectivity and blocked switched traffic between subscribers.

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

**Breakout and lanes** · Arista DCS-7050Q-16 group 1, EOS 4.15.0F command example · [Reference](https://www.arista.com/assets/data/docs/Manuals/EOS-4.15.0F-Manual.pdf#page=437)

Available profiles depend on SKU and port group. A profile change can rename interfaces and disrupt dependent configuration.

**Verification required**  show hardware port-group reports the selected port group mode and corresponding active ports after the forwarding agent restarts.

### eos-7280-fec-capability

**Optics and PHY** · Arista DCS-7280CR3-36S 400GBASE-ZR coherent port, EOS 4.37.1F · [Reference](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=1247)

Open FEC is only applicable to supported 400GBASE-ZR coherent optics. Both ends need a compatible mode and the interface must support the option.

**Verification required**  show interfaces Ethernet4/1 hardware reports O-FEC capability and active encoding with a compatible coherent optic installed.

### eos-hw-macsec-l2-forwarding

**MACsec forwarding** · Arista EOS 4.37.1F on a platform supporting L2 protocol forwarding and the required TCAM profile. Ethernet1/1 is a lab bridge port. · [Reference](https://www.arista.com/en/um-eos/eos-layer-2-protocol-forwarding)

This config forwards tagged MACsec L2 protocol frames across the selected Ethernet port. It does not encrypt traffic or establish MKA. L2 protocol forwarding requires a compatible platform and TCAM profile, and the profile must be applied in the correct L2 protocol configuration context. The native fragment starts in the EOS L2 protocol configuration mode, then exits to global mode before binding the profile.

**Verification required**  show l2-protocol forwarding interface Ethernet1/1 detail reports LAB-MACSEC-FWD and tagged MACSEC forwarding. Confirm the required TCAM system profile and test with a controlled tagged MACsec frame source and destination.

### eos-hw-ethernet-pause-negotiation

**Ethernet pause** · Arista EOS 4.37.1F on a physical Ethernet port whose MAC/PHY and link partner support pause-frame negotiation. · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Ethernet data ports accept explicit on/off flow-control settings, not desired. The peer must use a compatible send/receive setting for negotiation. This lab example enables both directions and must be coordinated at both ends.

**Verification required**  show flow-control interface ethernet 1/1 reports configured and operational receive/send settings. Show interfaces ethernet 1/1 hardware reports link properties. Confirm RxPause/TxPause counters change only during controlled congestion tests.

### eos-hw-ethernet-oam-symbol-lfs

**Ethernet OAM** · Arista EOS 4.37.1F on a physical Ethernet port supporting EOAM Link Fault Signaling. · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

This profile configures Link Fault Signaling on supported physical ports. The low-impact log action is chosen instead of errdisable/linkfault. Threshold and frame period are synthetic and require platform/optics baseline review.

**Verification required**  show monitor ethernet oam profile LAB-LFS displays the configured link-error values. Validate actual symbol error counters and resulting syslog behavior using a controlled optics/link fault test.

### eos-hw-qsfp-forced-40g

**Port speed and duplex** · Arista EOS 4.37.1F on a QSFP+ port/SKU that supports a single 40GbE lane group. · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

The forced 40G mode is documented for compatible QSFP+ ports and disables auto-negotiation. Port lane mode, optic/cable, peer speed and platform-specific forwarding-agent impact must be checked before applying. This can interrupt connectivity.

**Verification required**  show interfaces status and show interfaces ethernet 1/1 hardware report a 40G full-duplex operational link when compatible optics/cable and peer are installed. Confirm lane status and error counters.

### eos-macsec-endpoint-a

**MACsec forwarding** · Two isolated Arista EOS endpoints with MACsec-capable hardware ports and matching XPN support. · [Reference](https://www.arista.com/en/um-eos/eos-data-plane-security)

The named profile already has securely provisioned matching keys on both switches. Check ASIC, port and transceiver restrictions before changing the profile. Apply each endpoint case to a separate lab switch.

**Verification required**  Verify elected MKA roles, session status and packet counters in both directions. Test rekey and peer failure. Confirm whether any unprotected data traverses the link with no valid association.

### eos-macsec-endpoint-b

**MACsec forwarding** · Two isolated Arista EOS endpoints with MACsec-capable hardware ports and matching XPN support. · [Reference](https://www.arista.com/en/um-eos/eos-data-plane-security)

The named profile already has securely provisioned matching keys on both switches. Check ASIC, port and transceiver restrictions before changing the profile. Apply each endpoint case to a separate lab switch.

**Verification required**  Verify elected MKA roles, session status and packet counters in both directions. Test rekey and peer failure. Confirm whether any unprotected data traverses the link with no valid association.

### eos-hw-mlag-peer-a-redundancy

**Redundancy** · Arista EOS 4.37.x fixed or modular platform that supports MLAG; peer A configuration for a lab pair · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

This is one side of a two-switch MLAG domain. The peer must use the same domain ID, peer-link Port-Channel, VLAN, compatible platform/EOS, and reciprocal SVI address; physical links and dual-homed downstream LACP are required.

**Verification required**  show mlag detail reports an active peer and peer-link; show port-channel 10 verifies the peer link. Validate the paired device and downstream dual-homed LACP links on physical hardware.

### eos-hw-mlag-peer-b-redundancy

**Redundancy** · Arista EOS 4.37.x fixed or modular platform that supports MLAG; peer B configuration for a lab pair · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

This is one side of a two-switch MLAG domain. The peer must use the same domain ID, peer-link Port-Channel, VLAN, compatible platform/EOS, and reciprocal SVI address; physical links and dual-homed downstream LACP are required.

**Verification required**  show mlag detail reports an active peer and peer-link; show port-channel 10 verifies the peer link. Validate the paired device and downstream dual-homed LACP links on physical hardware.

### eos-hw-tcam-ifp-alert-threshold

**TCAM and hardware profiles** · EOS Strata ASIC platform with IFP TCAM capacity alerts, EOS 4.37.x · [Reference](https://www.arista.com/en/um-eos/eos-system-event-logging)

The IFP/Slice-5 resource label applies only to supported Strata platforms and actual slice naming differs by ASIC. The 95 percent warning threshold is a lab value; it changes warning logging and does not increase hardware capacity.

**Verification required**  show running-config shows the capacity alert setting; generate no deliberate resource exhaustion. Confirm applicable slice/resource names with show hardware capacity and platform documentation.

### eos-hw-egress-queue-ecn-delay-threshold

**Buffers and WRED** · EOS platform supporting latency-based ECN on an Ethernet transmit queue, EOS 4.37.1F · [Reference](https://www.arista.com/en/um-eos/eos-quality-of-service)

Latency-based ECN uses hardware transmit queue support and chipset-specific queue mapping. The threshold is synthetic and must be selected with a congestion-control design; it is not a generic WRED profile.

**Verification required**  show qos interfaces Ethernet1 and platform queue/ECN counters confirm the queue feature is programmed; validate marking with an ECN-capable traffic peer.

### eos-hw-resource-capacity-efp-alert

**Device resource behavior** · EOS Strata ASIC platform exposing EFP per-slice capacity alerts, EOS 4.37.x · [Reference](https://www.arista.com/en/um-eos/eos-system-event-logging)

The documented EFP/Slice-2 resource name applies only to supported Strata platforms and slice labels vary by ASIC. This 99 percent setting adjusts warning notification only; it does not change forwarding capacity.

**Verification required**  show running-config confirms the alert setting; show hardware capacity identifies the target table and slice on the actual platform.

### eos-chassis-linecard-power

**Chassis and stacking** · Modular Arista EOS chassis with a compatible line card in slot 4 · [Reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)

Use an isolated spare chassis with sufficient power and cooling. Line card slot numbers and available module types depend on the chassis.

**Verification required**  Check the module inventory, actual power draw and port initialization against the installed lab line card.

### eos-dual-supervisor-sso

**Failure and upgrade behavior** · EOS modular dual-supervisor system, subject to release-specific feature support · [Reference](https://www.arista.com/en/um-eos/eos-switch-booting-commands)

Requires a chassis and pair of supervisor modules supporting stateful switchover. Review software compatibility and state synchronization before a switchover.

**Verification required**  Confirm both roles and standby readiness. Compare control sessions, routes, forwarding loss and recovery under a controlled switchover with continuous test traffic.

### eos-mirror-to-cpu

**Packet capture** · Arista EOS switch with CPU mirror support and an isolated Ethernet3 · [Reference](https://www.arista.com/en/um-eos/eos-data-transfer)

Mirror only synthetic lab traffic. Mirroring to the CPU can exhaust resources or expose packet data on a busy system. Capture tools and their outputs stay outside the configuration.

**Verification required**  Verify direction, CPU mirror destination and packet counts using low-rate synthetic frames. Observe CPU load and dropped frames and remove the session after testing.

### eos-ethernet-pair-a

**Multichassis aggregation** · Two EOS switches with matching software and isolated Ethernet ports, plus a separate dual-homed downstream switch. · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

Keep the peer VLAN isolated to the inter-switch trunk. Confirm VLAN, STP, SVI autostate and peer reachability. These selected statements assume service VLANs and platform safeguards are provisioned separately.

**Verification required**  Verify both member sets, peer status, control reachability and VLAN consistency. Measure forwarding under individual member loss, peer-link loss and independent control-path loss. Check safe recovery before the next fault.

### eos-ethernet-pair-b

**Multichassis aggregation** · Two EOS switches with matching software and isolated Ethernet ports, plus a separate dual-homed downstream switch. · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

Keep the peer VLAN isolated to the inter-switch trunk. Confirm VLAN, STP, SVI autostate and peer reachability. These selected statements assume service VLANs and platform safeguards are provisioned separately.

**Verification required**  Verify both member sets, peer status, control reachability and VLAN consistency. Measure forwarding under individual member loss, peer-link loss and independent control-path loss. Check safe recovery before the next fault.

### eos-qsfp-auto-40g

**Port speed and duplex** · EOS QSFP+ primary lane with a compatible 40G peer and spare adjacent lanes. · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Combining lanes can take sibling ports out of service. Use an isolated module with no live attachments.

**Verification required**  Verify sibling state, both peers' advertised capabilities and effective 40G operation. Test restoration of the breakout plan.

### eos-independent-pause-direction

**Ethernet pause** · Arista Ethernet data port with directional flow control and an instrumented peer. · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Set the two directions independently. Pause support depends on port, platform and negotiation.

**Verification required**  Compare advertised and operational pause state. Confirm one-way behavior under controlled congestion and read both endpoints' counters.

### eos-poe-class-limit

**PoE** · Arista 720XP PoE-capable Ethernet port. Check EOS release and port wattage. · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

A class setting is retained as a class. An explicit limit can suppress LLDP power TLVs.

**Verification required**  Check the selected class, negotiated draw and LLDP advertisements with an independent powered endpoint on a test bench.

### eos-poe-zero-watt-limit

**PoE** · Arista 720XP PoE-capable Ethernet port. Check EOS release and port wattage. · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Zero watts prevents power delivery. Use an unoccupied lab port.

**Verification required**  Inspect configured limit, power state and restoration after removal on an isolated port.

### eos-poe-disabled

**PoE** · Arista 720XP PoE-capable Ethernet port. Check EOS release and port wattage. · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Inline power is disabled explicitly on a disconnected lab port.

**Verification required**  Check administrative state and event logs before restoring the original port configuration.

### eos-7050-ptp-gptp-ethernet

**PTP and SyncE** · Arista DCS-7050X3 PTP-capable physical Ethernet port, EOS 4.37.1F. Verify gPTP support for the exact SKU and port. · [Reference](https://www.arista.com/en/um-eos/eos-precision-time-protocol-ptp-commands)

Arista EOS 4.37.1F PTP configuration only. The physical port, ASIC, optics, timestamping path, and connected peer must support this gPTP mode. This does not configure SyncE or set the system clock.

**Verification required**  Use show ptp and show ptp interface Ethernet2 to check configured mode and port state. Hardware lock and timing accuracy require a compatible physical gPTP peer and must be measured on target hardware.

### eos-7050-ptp-boundary-p2p-delay

**PTP and SyncE** · Arista DCS-7050X3 PTP-capable physical Ethernet port, EOS 4.37.1F. check model and link-partner capabilities. · [Reference](https://www.arista.com/en/um-eos/eos-precision-time-protocol-ptp-commands)

Arista EOS 4.37.1F boundary-clock configuration with per-port peer-to-peer delay measurement. PTP mode and interface enablement are both explicit. Confirm the selected boundary profile, transport, ASIC support, and peer delay mechanism for the target deployment. This does not configure SyncE or set the system clock.

**Verification required**  Use show ptp and show ptp interface Ethernet3 to check boundary mode, interface enablement, and configured delay mechanism. A synchronized clock requires a physical timing peer.

### eos-ptp-boundary-one-step

**PTP and SyncE** · Physical EOS one-step boundary clock, EOS 4.37.1F command guide · [Reference](https://www.arista.com/en/um-eos/eos-precision-time-protocol-ptp-commands)

This example assumes EOS support for a one-step boundary clock on the selected Ethernet port. Port capabilities and the time distribution profile must agree.

**Verification required**  Check the domain and port role with show ptp, confirm one-step timestamps on the wire and measure offset with an independent time reference.

### eos-7050q-port-group-sfp-variant

**Breakout and lanes** · Arista DCS-7050Q-16 group 1, EOS 4.37 Ethernet Ports guide · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

On DCS-7050Q-16, Et17-20 selects four SFP+ ports in group 1. A forwarding agent restart can interrupt service.

**Verification required**  After an isolated mode change check the active SFP+ group, inactive QSFP+ group, and forwarding on each active port.

### eos-entity-trap-variant

**Environmental alarms** · EOS global entity notification generation · [Reference](https://www.arista.com/en/um-eos/eos-snmp)

EOS 4.37.x. Enables global entity SNMP notification generation. A receiver and SNMP-enabled delivery VRF are separate prerequisites.

**Verification required**  Confirm the trap-family setting in running configuration and verify receiver reachability independently.

### eos-dcs7050-pfc-priority5

**Lossless Ethernet** · Arista DCS-7050X3-class physical Ethernet port, EOS 4.37.1F · [Reference](https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control)

EOS 4.37.1F on an ASIC and Ethernet port that support PFC. Priority 5 and the no-drop setting are synthetic and must agree with QoS classification, buffer allocation, and the peer.

**Verification required**  show interfaces priority-flow-control reports the selected PFC priority and state. Hardware support and counters require a qualified port and PFC peer.

### eos-chassis-linecard-power-off

**Chassis and stacking** · Modular Arista EOS, global configuration, line-card module number 4 as a synthetic example · [Reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)

Synthetic offline sample for the documented negated polarity. Powering down a populated line card can interrupt service.

**Verification required**  Parse the no form as powering down the specified module. Do not infer supported module-number bounds from this syntax example.

### eos-modular-linecard-default

**Chassis and stacking** · Modular Arista EOS chassis equipped with the selected linecard in a compatible slot · [Reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)

Arista documents this command family. Module class, slot, load and dependencies are chassis specific. A power change may interrupt service. This is an offline polarity example.

**Verification required**  Compare effective module power, redundancy and link state with the lab baseline. Verify restoration and module health separately.

### eos-modular-fabric-power-cycle-start

**Chassis and stacking** · Modular Arista EOS chassis equipped with the selected fabric in a compatible slot · [Reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)

Arista documents this command family. Module class, slot, load and dependencies are chassis specific. A power change may interrupt service. This is an offline polarity example.

**Verification required**  Compare effective module power, redundancy and link state with the lab baseline. Verify restoration and module health separately.

### eos-modular-fabric-power-cycle-end

**Chassis and stacking** · Modular Arista EOS chassis equipped with the selected fabric in a compatible slot · [Reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)

Arista documents this command family. Module class, slot, load and dependencies are chassis specific. A power change may interrupt service. This is an offline polarity example.

**Verification required**  Compare effective module power, redundancy and link state with the lab baseline. Verify restoration and module health separately.

### eos-modular-supervisor-default

**Chassis and stacking** · Modular Arista EOS chassis equipped with the selected supervisor in a compatible slot · [Reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)

Arista documents this command family. Module class, slot, load and dependencies are chassis specific. A power change may interrupt service. This is an offline polarity example.

**Verification required**  Compare effective module power, redundancy and link state with the lab baseline. Verify restoration and module health separately.

### eos-modular-switchcard-enable

**Chassis and stacking** · Modular Arista EOS chassis equipped with the selected switchcard in a compatible slot · [Reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)

Arista documents this command family. Module class, slot, load and dependencies are chassis specific. A power change may interrupt service. This is an offline polarity example.

**Verification required**  Compare effective module power, redundancy and link state with the lab baseline. Verify restoration and module health separately.

### eos-mlag-heartbeat-peer-a

**Redundancy** · Arista EOS 4.37.x fixed configuration switch with Ethernet peer-link members and a separate routed Ethernet heartbeat path · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

Synthetic peer A in a two-switch MLAG pair. The Ethernet3 point-to-point address is a separate default-VRF path for dual-primary heartbeat messages. The reciprocal peer uses the corresponding peer B values. The sample assumes the VLAN, ports and physical links exist on compatible hardware.

**Verification required**  Confirm the exact platform supports the selected ports and that both peers reach the reciprocal heartbeat address over the separate Ethernet path. Inspect MLAG state in an isolated lab after a controlled peer-link fault.

### eos-mlag-heartbeat-peer-b

**Redundancy** · Arista EOS 4.37.x fixed configuration switch with Ethernet peer-link members and a separate routed Ethernet heartbeat path · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

Synthetic peer B complementary to peer A. The Ethernet3 point-to-point address is a separate default-VRF path for dual-primary heartbeat messages. The peer address and heartbeat destination are reciprocal. The sample assumes the VLAN, ports and physical links exist on compatible hardware.

**Verification required**  Confirm the exact platform supports the selected ports and that both peers reach the reciprocal heartbeat address over the separate Ethernet path. Inspect MLAG state in an isolated lab after a controlled peer-link fault.

### eos-mlag-reload-delay-peer-a

**Redundancy** · Arista EOS fixed configuration MLAG peer with Ethernet peer-link members and Ethernet downstream ports · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

Synthetic fixed-configuration peer A. EOS documents 300 seconds as the fixed-platform default reload-delay. The explicit peer link and reciprocal domain configuration are required on peer B. The holdoff intentionally delays downstream Ethernet links after a reboot while topology state stabilizes.

**Verification required**  Confirm the platform-specific effective reload-delay on both peers. Check that non-peer links remain held until topology convergence after a planned isolated reboot test.

### eos-mlag-reload-delay-peer-b

**Redundancy** · Arista EOS fixed configuration MLAG peer with Ethernet peer-link members and Ethernet downstream ports · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

Synthetic fixed-configuration peer B complementary to peer A. EOS documents 300 seconds as the fixed-platform default reload-delay. This example applies the same MLAG and non-MLAG holdoff values on both peers.

**Verification required**  Confirm the platform-specific effective reload-delay on both peers. Check that non-peer links remain held until topology convergence after a planned isolated reboot test.

### eos-mlag-routed-heartbeat-a

**Redundancy** · Arista EOS, direct routed Ethernet heartbeat, peer trunk and one MLAG service · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

Independent IPv4 heartbeat subnet. A synthetic 300-second MLAG holdoff, 320-second non-MLAG holdoff and LACP standby mode need platform verification. The peer trunk explicitly carries the service VLANs and the isolated SVI.

**Verification required**  Verify reciprocal control and heartbeat reachability, active LACP negotiation, VLAN isolation, dual-primary behavior and recovery after a supervised reload with test traffic.

### eos-mlag-routed-heartbeat-b

**Redundancy** · Arista EOS, direct routed Ethernet heartbeat, peer trunk and one MLAG service · [Reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation)

Independent IPv4 heartbeat subnet. A synthetic 300-second MLAG holdoff, 320-second non-MLAG holdoff and LACP standby mode need platform verification. The peer trunk explicitly carries the service VLANs and the isolated SVI.

**Verification required**  Verify reciprocal control and heartbeat reachability, active LACP negotiation, VLAN isolation, dual-primary behavior and recovery after a supervised reload with test traffic.

### eos-resources-ifp-0

**TCAM and hardware profiles** · EOS on supported Strata-based 7050X hardware with matching slice inventory · [Reference](https://www.arista.com/en/um-eos/eos-system-event-logging)

This affects notification behavior only. Zero suppresses warnings and lower severity for this slice. Use separate monitoring during the lab check.

**Verification required**  Compare configured thresholds and per-slice warning delivery before and after the test. Confirm other slices continue to report. Restore alerting after the test.

### eos-resources-efp-95

**TCAM and hardware profiles** · EOS on supported Strata-based 7050X hardware with matching slice inventory · [Reference](https://www.arista.com/en/um-eos/eos-system-event-logging)

This affects notification behavior only. The threshold is synthetic and assumes a supported slice on this Strata ASIC.

**Verification required**  Compare configured thresholds and per-slice warning delivery before and after the test. Confirm other slices continue to report. Restore alerting after the test.

### eos-synce-network-option1-interface-priority

**PTP and SyncE** · Arista EOS 4.37.0F, SyncE-capable physical Ethernet1 · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Arista EOS 4.37.0F SyncE configuration on a model and physical port that support synchronous Ethernet. Network option must match every device in the synchronization trail. Priority 1 is the highest source-selection priority. This does not prove clock lock, holdover, or external reference availability.

**Verification required**  Use show sync-e and show sync-e selection for operational state. Confirm frequency lock, quality level, source selection, and failover using compatible physical timing peers on the target hardware.

### eos-synce-network-option2-default-interface-priority

**PTP and SyncE** · Arista EOS 4.37.0F, SyncE-capable physical Ethernet2 · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Arista EOS 4.37.0F SyncE configuration on a model and physical port that support synchronous Ethernet. Network option 2 must match every device in the synchronization trail. Omitted interface priority uses the documented default of 127. This does not prove clock lock, holdover, or external reference availability.

**Verification required**  Use show sync-e and show sync-e selection for operational state. Confirm frequency lock, quality level, source selection, and failover using compatible physical timing peers on the target hardware.

### eos-synce-disabled-source-candidate

**PTP and SyncE** · Arista EOS 4.37.0F, SyncE-capable physical Ethernet3 · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Arista EOS 4.37.0F SyncE configuration on a model and physical port that support synchronous Ethernet. The documented disabled priority keeps Ethernet3 from participating in source selection and can prevent a timing loop in an intentionally designed topology. This is not a global SyncE disable and does not establish a live clock state.

**Verification required**  Use show sync-e selection to check the configured candidate state. Confirm the source topology and loop prevention with physical timing peers.

### eos-synce-dual-reference-priorities

**PTP and SyncE** · EOS 4.37.0F on three SyncE-capable Ethernet ports with independent timing sources. · [Reference](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Two candidates at opposite priority bounds and one excluded port. Control quality levels and check selected input during loss and restoration of each reference.

**Verification required**  Use show sync-e and show sync-e selection for operational state. Confirm frequency lock, quality level, source selection, and failover using compatible physical timing peers on the target hardware.

### eos-avd-speed-1-6t-8

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 1.6t-8 choice. Check EOS release and port capabilities first. Confirm this connector supports 8 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-100full

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact 100full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-100g

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 100g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-100g-1

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 100g-1 choice. Check EOS release and port capabilities first. Confirm this connector supports 1 lane for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-100g-2

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 100g-2 choice. Check EOS release and port capabilities first. Confirm this connector supports 2 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-100g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 100g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-100half

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact 100half choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-100mfull

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact 100mfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-100mhalf

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact 100mhalf choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-10full

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact 10full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-10g

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 10g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-10half

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact 10half choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-10mfull

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact 10mfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-10mhalf

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact 10mhalf choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-1g

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact 1g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-200g

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 200g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-200g-1

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 200g-1 choice. Check EOS release and port capabilities first. Confirm this connector supports 1 lane for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-200g-2

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 200g-2 choice. Check EOS release and port capabilities first. Confirm this connector supports 2 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-200g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 200g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-25g

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 25g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-400g

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 400g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-400g-2

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 400g-2 choice. Check EOS release and port capabilities first. Confirm this connector supports 2 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-400g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 400g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-400g-8

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 400g-8 choice. Check EOS release and port capabilities first. Confirm this connector supports 8 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-40g

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 40g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-40g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 40g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-50g

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 50g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-50g-1

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 50g-1 choice. Check EOS release and port capabilities first. Confirm this connector supports 1 lane for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-50g-2

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 50g-2 choice. Check EOS release and port capabilities first. Confirm this connector supports 2 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-800g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 800g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-800g-8

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact 800g-8 choice. Check EOS release and port capabilities first. Confirm this connector supports 8 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Keep the rate spelling intact. Confirm the actual negotiation state for this medium. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-1-6t-8

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 1.6t-8 choice. Check EOS release and port capabilities first. Confirm this connector supports 8 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-10000full

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 10000full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-1000full

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 1000full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-100full

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 100full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-100g-1

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 100g-1 choice. Check EOS release and port capabilities first. Confirm this connector supports 1 lane for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-100g-2

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 100g-2 choice. Check EOS release and port capabilities first. Confirm this connector supports 2 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-100g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 100g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-100gfull

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 100gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-100half

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 100half choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-100mfull

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 100mfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-100mhalf

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 100mhalf choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-10full

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 10full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-10g

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 10g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-10gfull

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 10gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-10half

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 10half choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-10mfull

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 10mfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-10mhalf

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 10mhalf choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-1g

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 1g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-1gfull

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 1gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-2-5g

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 2.5g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-2-5gfull

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 2.5gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-200g-1

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 200g-1 choice. Check EOS release and port capabilities first. Confirm this connector supports 1 lane for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-200g-2

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 200g-2 choice. Check EOS release and port capabilities first. Confirm this connector supports 2 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-200g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 200g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-25g

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 25g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-25gfull

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 25gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-400g-2

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 400g-2 choice. Check EOS release and port capabilities first. Confirm this connector supports 2 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-400g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 400g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-400g-8

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 400g-8 choice. Check EOS release and port capabilities first. Confirm this connector supports 8 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-40g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 40g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-50g-1

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 50g-1 choice. Check EOS release and port capabilities first. Confirm this connector supports 1 lane for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-50g-2

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 50g-2 choice. Check EOS release and port capabilities first. Confirm this connector supports 2 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-50gfull

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 50gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-5g

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 5g choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-5gfull

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact auto 5gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-800g-4

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 800g-4 choice. Check EOS release and port capabilities first. Confirm this connector supports 4 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-auto-800g-8

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact auto 800g-8 choice. Check EOS release and port capabilities first. Confirm this connector supports 8 lanes for the selected rate. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command. Check other lanes in the same speed group for impact.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Inspect show interfaces Ethernet1/1 interactions for inactive or limited sibling ports. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-10000full

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact forced 10000full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-1000full

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact forced 1000full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-1000half

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact forced 1000half choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-100full

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact forced 100full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-100gfull

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact forced 100gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-100half

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact forced 100half choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-10full

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact forced 10full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-10half

**Port speed and duplex** · EOS lab port with a compatible copper medium exposing the exact forced 10half choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation. Only test on a PHY supporting half duplex.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-25gfull

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact forced 25gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-forced-50gfull

**Port speed and duplex** · EOS lab port with a compatible transceiver and peer exposing the exact forced 50gfull choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Match fixed peer settings before testing. Check the port for restrictions on forced operation.

**Verification required**  Check show interfaces Ethernet1/1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-avd-speed-sfp-1000baset-auto-100full

**Port speed and duplex** · EOS lab port with a compatible copper PHY and SFP module exposing the exact sfp-1000baset auto 100full choice. Check EOS release and port capabilities first. · [Reference](https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html)

The AVD 6.1 interface model lists this spelling. Verify the advertised modes and the common mode the peer selects. No speed is inferred from an unrestricted auto command.

**Verification required**  Check show interfaces Ethernet1 hardware before changing the isolated port. Compare the retained command, link status, duplex, error counters and operational rate on both ends, then restore the prior settings.

### eos-directflow-masked-source

**DirectFlow** · A masked source and a tagged ingress select a single egress port. · [Reference](https://www.arista.com/en/um-eos/eos-directflow)

EOS 4.37.1F. Both switch ports and VLANs are reserved for the lab. Confirm the MAC mask convention for this ASIC.

**Verification required**  After approval in an isolated lab, compare a packet from the test range with one outside it and one on a different VLAN. Verify egress tag, packet counts and restoration.

### eos-directflow-ordered-icmp

**DirectFlow** · Higher priority echo-request discard and lower priority ICMP output. · [Reference](https://www.arista.com/en/um-eos/eos-directflow)

EOS 4.37.1F. Two overlapping policies have different priorities and separate counters. No other policies share these dedicated ports.

**Verification required**  Observe hardware entries and counter deltas for requests, replies and a non-ICMP control. Confirm that disabling the rules restores normal forwarding.

### eos-directflow-ingress-rewrite

**DirectFlow** · Check pre-rewrite observation against the forwarded packet. · [Reference](https://www.arista.com/en/um-eos/eos-directflow)

EOS 4.37.1F. The aggregate and an isolated mirror destination are available. The selected switch must support all three actions together.

**Verification required**  On synthetic traffic only, compare ToS at the mirror and egress. Verify traffic-class counters and a packet with a different incoming ToS.

### eos-directflow-persistent-timeouts

**DirectFlow** · Measure idle versus absolute lifetime and handling of the saved entry. · [Reference](https://www.arista.com/en/um-eos/eos-directflow)

EOS 4.37.1F. The next hop is reachable in the default routing table. Confirm timer support for persistent flows on this exact release.

**Verification required**  Observe the rule in running configuration, compare continuous and idle traffic, inspect counters through expiry and check the effect of an isolated reload.

### eos-directflow-ip-port-mirror

**DirectFlow** · An IPv4 endpoint with post-rewrite mirroring. · [Reference](https://www.arista.com/en/um-eos/eos-directflow)

EOS 4.37.1F. Use a capture-only Ethernet port and documentation addresses. The guide illustrates egress mirroring combined with a destination rewrite.

**Verification required**  Compare a synthetic source and a nearby address on each ingress. Check the mirrored destination MAC, unmirrored control and packet and byte counts.

### eos-storage-iscsi-pfc

**Storage Ethernet** · An EOS switch and a storage adapter with documented IEEE DCBX and PFC support. Confirm the exact hardware and release first. · [Reference](https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control)

Assume a DCBX-capable Ethernet storage peer and matching class-to-queue mappings. Validate buffer headroom before generating isolated test traffic.

**Verification required**  Inspect the advertised and learned priorities for both iSCSI ports. Measure pause frames, per-priority drops, queue occupancy and recovery at both ends with a separate best-effort control.

### eos-storage-fcoe-ethertypes

**Storage Ethernet** · A compatible EOS Ethernet port in an isolated test rack, with a DCBX analyzer and a peer supporting these EtherTypes. · [Reference](https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control)

RFC 8519 assigns EtherTypes 35078 and 35092 to FCoE and FIP. Priority 3 is illustrative. These selectors do not enable FCoE switching or FIP snooping.

**Verification required**  Verify the two distinct EtherType application entries and PFC priority at the peer. Test the intended queue and pause counters independently. Do not infer VSAN or zoning support.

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

### sonic-hw-macsec-forwarding-profile

**MACsec forwarding** · SONiC upstream MACsec CONFIG_DB model on a physical, MACsec-capable single-ASIC or gearbox platform with a vendor MACsec SAI implementation. Profile fields and feature packaging can vary by release. · [Reference](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md)

This is a non-deployable schema example: both key fields are explicit placeholders and must be replaced with securely provisioned matching CAK/CKN values before use. MACsec must be built/enabled in the image, and the HWSKU/SAI plus port ASIC or gearbox must support MACsec. The upstream HLD documents CONFIG_DB profile and PORT binding. Actual hardware dataplane behavior is vendor-specific.

**Verification required**  show macsec Ethernet0 reports the selected profile and enabled encrypted port state after provisioning valid peer-matched keys. Confirm MKA/secure association state and protected traffic counters on both physical peers. The placeholder fixture itself must not be applied.

### sonic-hw-mclag-peer-a-redundancy

**Redundancy** · Upstream SONiC CONFIG_DB MCLAG peer A, pinned sonic-buildimage YANG model at 07b0b1a0c25e · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mclag.yang)

One node of a two-switch MCLAG pair on an upstream SONiC image with MCLAG/ICCP components enabled. Matching domain ID, peer-link, reciprocal peer addressing, identical MCLAG PortChannel number, ASIC support, and physical member ports must be configured on the other peer. Ethernet port identities are HWSKU-specific.

**Verification required**  show mclag brief and show mclag interfaces report an established domain and PortChannel0002 member after both peers and physical links are configured.

### sonic-hw-mclag-peer-b-redundancy

**Redundancy** · Upstream SONiC CONFIG_DB MCLAG peer B, pinned sonic-buildimage YANG model at 07b0b1a0c25e · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mclag.yang)

One node of a two-switch MCLAG pair on an upstream SONiC image with MCLAG/ICCP components enabled. Matching domain ID, peer-link, reciprocal peer addressing, identical MCLAG PortChannel number, ASIC support, and physical member ports must be configured on the other peer. Ethernet port identities are HWSKU-specific.

**Verification required**  show mclag brief and show mclag interfaces report an established domain and PortChannel0002 member after both peers and physical links are configured.

### sonic-hw-crm-acl-tcam-thresholds

**TCAM and hardware profiles** · Upstream SONiC CONFIG_DB ACL resource monitor on a supported ASIC, pinned sonic-buildimage model at 07b0b1a0c25e · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang)

CRM threshold configuration monitors ASIC resource utilization and is not a capacity change. Percentage thresholds must remain below 100, with high greater than low. ASIC resource categories and event behavior are platform-specific.

**Verification required**  show crm resources and CRM threshold events expose ACL table/entry utilization and threshold transitions on an ASIC-backed switch.

### sonic-hw-asic-temperature-poller

**Environmental alarms** · Upstream SONiC ASIC internal thermal sensor poller, pinned sonic-buildimage model at 07b0b1a0c25e · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-asic-sensors.yang)

This config controls ASIC thermal sensor polling only; it does not alter alarm thresholds or replace chassis sensor monitoring. ASIC sensor support and the poller service must exist on the platform. The interval is a synthetic 30 seconds.

**Verification required**  show platform temperature or the platform sensor command reports ASIC thermal readings; confirm poller status and cadence on a supported device.

### sonic-hw-chassis-switch-host-power-policy

**Chassis and stacking** · Upstream SONiC chassis CONFIG_DB switch-host module policy, pinned sonic-buildimage model at 07b0b1a0c25e · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-chassis-module.yang)

This is only valid on a SONiC chassis platform exposing the SWITCH-HOST module and BMC integration. Delays are synthetic values and require confirmation against chassis and BMC power sequencing policy.

**Verification required**  Inspect chassis module state and BMC power-event logs; confirm the switch host honors the configured startup delay and graceful shutdown timeout.

### sonic-hw-voq-system-port-asic-namespace

**SONiC ASIC namespaces** · Upstream SONiC VoQ system-port CONFIG_DB row using ASIC namespace fields, pinned sonic-buildimage model at 07b0b1a0c25e · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-port.yang)

This table is for VoQ-based distributed chassis only. Hostname, ASIC namespace, core/port indices, VOQ count, speed, switch ID, and system-port ID must come from the deployed chassis topology and vendor HWSKU; these synthetic values are schema examples, not portable assignments.

**Verification required**  On a VOQ chassis, compare show system-port and per-ASIC port inventory with the approved topology; verify the system-port ID and queue mapping are unique and match all chassis members.

### sonic-hw-crm-ipv4-route-scale-thresholds

**Device resource behavior** · Upstream SONiC CONFIG_DB IPv4 route resource monitoring on a supported ASIC, pinned sonic-buildimage model at 07b0b1a0c25e · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang)

CRM thresholds report route-resource utilization and do not increase route scale. Percentage values must be under 100 and high greater than low; the IPv4 route resource and alert support depend on the ASIC/SAI implementation.

**Verification required**  show crm resources and CRM threshold events report route use and crossing/clearing of configured thresholds on the target ASIC.

### sonic-hw-pfc-priorities

**Lossless Ethernet** · An ASIC-backed SONiC Ethernet port with priorities 3 and 5 and suitable ingress headroom. · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port-qos-map.yang)

The software watchdog mask and pause mask are distinct. Check buffer profiles, queue mapping and watchdog prerequisites on the target.

**Verification required**  Use an isolated link and traffic source. Verify per-priority pause counters, paused queues and watchdog action and recovery without affecting the management path.

### sonic-hw-pfc-disable-masks

**Lossless Ethernet** · SONiC on a lab switch with a reversible per-port PFC test configuration. · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port-qos-map.yang)

An explicit empty string disables every priority for that property. Omission means no setting was supplied and must survive a merge.

**Verification required**  Compare CONFIG_DB before and after the change. Verify the hardware mask, loss counters and watchdog recovery before restoring the previous masks.

### sonic-hw-tc-queue-high

**Shaping and scheduling** · SONiC model syntax at upper class and queue bounds on a release-matched lab switch. · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port-qos-map.yang)

The model allows traffic class 15 and queue index 9. Hardware queues may have lower limits, different capabilities or reserved roles.

**Verification required**  Verify the queue exists on this ASIC before applying anything. Record the programmed classifier and compare per-queue counters under bounded traffic.

### sonic-autoneg-link-training

**Port speed and duplex** · SONiC Ethernet16 with HWSKU lane map and supported link-training driver. · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port.yang)

The pinned port schema encodes negotiation and training as string switches. The partner supports the requested physical modes.

**Verification required**  Read CONFIG_DB and operational port state. Verify training completion and effective negotiated speed, then test partner mismatch recovery.

### sonic-disable-fast-link-up

**Link detection** · SONiC with the pinned SWITCH_FAST_LINKUP and PORT schemas and supported platform services. · [Reference](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-fast-linkup.yang)

Explicitly disable the port while retaining global settings. Synthetic thresholds need ASIC-specific review.

**Verification required**  Confirm that the port does not enter fast-linkup mode and that the global values stay configured for other ports.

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

### vyos-recovery-hardware-watchdog

**Failure and upgrade behavior** · VyOS rolling on a compatible physical x86 router with out-of-band recovery · [Reference](https://docs.vyos.io/en/rolling/configuration/system/watchdog.html)

This example assumes an iTCO-capable board with firmware support, a verified kernel driver, and no competing watchdog owner. A reset can interrupt all forwarding.

**Verification required**  Verify the device node, driver and active runtime interval. Exercise shutdown and boot limits, reset cause and restoration of service only in a disposable hardware lab.

### vyos-ethernet-autoneg-both

**Port speed and duplex** · VyOS rolling on a copper NIC and driver supporting partner negotiation. · [Reference](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

The CLI records administrative intent. Driver, media and peer determine the effective mode.

**Verification required**  Verify operational speed, duplex and partner capability, then compare traffic errors with a known-good negotiated link.

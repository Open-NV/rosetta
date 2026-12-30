# IOS XE Catalyst SD-WAN coverage notes

These findings apply to controller-managed IOS XE Catalyst SD-WAN edge devices (cEdge). Each native sample is scoped to this profile and its stated integration.

## Telemetry

The research fixtures contain cEdge `policy` examples for the qualified `app-visibility` and `ip visibility features` commands. The two commands are siblings under `policy`. CXP and SaaS probe features appear beneath `ip visibility features`. Cisco documents the qualified syntax in the [Catalyst SD-WAN policy command guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) and the Cloud OnRamp for SaaS integration in the [IOS XE Catalyst SD-WAN Cloud OnRamp guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/cloudonramp/ios-xe-17/cloud-onramp-book-xe/cor-saas.html). Verify release, supported device, feature integration, and manager template handling before deployment.

Cisco describes SD-WAN telemetry collection and its management controls in the [Catalyst SD-WAN Monitor and Maintain guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book/m-network.html). It documents Manager-side data collection settings and collection methods, including Manager REST APIs, SNMP, and Flexible NetFlow for BFD metrics. It does not establish generic cEdge model-driven telemetry subscription configuration. Generic IOS XE telemetry command references do not establish managed cEdge qualification.

## Reverse path validation

The [omitted-command example](managed-urpf.md) records a reported failure. We have no qualified positive cEdge example. Cisco documents `ip verify unicast source reachable-via` for IOS XE routing platforms, but the command does not appear in Cisco's current [cEdge qualified IP command chapter](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html). Generic IOS XE syntax alone does not establish managed template qualification or cEdge release support.

## Route reflection

No BGP route-reflector-client fixture is included. Cisco's [cEdge qualified BGP command chapter](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) has no `route-reflector-client` configuration entry. Cisco SD-WAN architecture uses the SD-WAN Controller to reflect overlay routing information. That control-plane function is separate from configuring a customer BGP route reflector on a cEdge.

## Multicast snooping

No cEdge snooping fixture is included. The [multicast overlay guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide/multicast-overlay/multicast-overlay-routing-for-sd-wan.html) documents multicast roles and platform-specific behavior. For example, Cisco notes that Cisco 1000 Series ISR devices can flood multicast within a VLAN when IGMP snooping is enabled and no local receivers exist. This hardware behavior does not supply a persistent cEdge snooping configuration example.

## Interface monitoring on industrial routers

The [Cisco Catalyst SD-WAN integrations guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/integrations/integrations-guide.pdf#page=8)
describes a Cyber Vision workflow. In a configuration group the operator
selects the monitored interfaces under **Other** and **Cyber Vision**.
Manager supplies a monitoring session. The guide also lists VLAN 2340 for
Layer 2 monitoring. Check for an existing VLAN or session conflict before
previewing the change.

Cisco lists these minimum Control Components releases in the
[Cyber Vision platform table](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/integrations/integrations-guide.pdf#page=11).

| Router | Control Components | Documented monitoring |
|---|---|---|
| IR1101 | 20.15.1 | Layer 3 |
| IR1821, IR1831, IR1833 and IR1835 | 20.16.1 | Layer 3 |
| IR8340 | 26.1.1.1 | Layer 2, Layer 3 or both |

The [offline context check](cybervision.md#platform-prerequisites) checks
a declared role against those minimums. Check the exact
device, Manager and sensor combination. Use synthetic traffic in an
isolated lab. Record the redacted preview, attachment result, running
session, sensor counters, detachment and restored state.

The guide does not give the generated session commands. The inventory leaves
the native sample open. Generic SPAN, ERSPAN and arbitrary autonomous XE
monitor commands still need their own managed-mode references.


## Controller-mode onboarding

The [saved bootstrap and transaction examples](managed-bootstrap.md) cover an Ethernet handoff, tunnel binding and Validator settings. The inventory groups onboarding under zero-touch provisioning. The controller-managed workflow uses PnP or a Manager bootstrap. Cisco's [17.2.1r and later installation guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html) explicitly excludes classic AutoInstall and ZTP in controller mode. DHCP discovery of those workflows can switch the device to autonomous mode. Keep an isolated controller lab for enrollment and verify the operating mode before applying policy.

The [managed troubleshooting reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) documents three read-only [operational examples](../fixtures/operations/iosxe_sdwan.json). Check certificate validity and local control properties against the expected authorized WAN edge before inspecting control connections. Keep the identity, serial numbers, addresses and raw output private. The chassis inventory command can identify installed modules. Compare them with the [supported controller-mode hardware](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/device-info.html) for the exact image. These checks do not claim the device in Manager or establish stack or failover behavior. The offline tests reject all three commands as configuration input.

## Packet capture

Cisco lists [embedded packet capture commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) as privileged EXEC operations. The [read-only example](../fixtures/operations/iosxe_sdwan.json) checks existing state. A capture definition is operational and should stay out of Manager template rendering. Interface and direction, match criteria, authorized scope, bounded retention and removal all need separate verification. The existence of a capture command does not establish persistent SPAN support on a given router.

## Ethernet L2VPN

The [qualified L2VPN commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-l2vpn-sdwan-commands.html) and the
[17.x configuration guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/layer2-vpn.html) describe CLI templates
and CLI add-ons. The `sdwan-l2vpn` subtree records the service mode, optional
control-packet action and any complete local bridge attachments.
The [fixtures](../fixtures/hardware/iosxe_sdwan.json) are synthetic. The
[regression cases](../tests/opennv/test_sdwan_l2vpn.py) use both native
running configuration and balanced CLI add-on modes.

| Scope | Offline checks | Required lab evidence |
| --- | --- | --- |
| 17.16.1a instance IDs | 1–511 or 513–65527, distinct instances | Manager accepts the ID and mode on both edges |
| Packet treatment from 17.18.1a | Point-to-point accepts `peer`, multipoint accepts `forward`. Omission leaves defaults unspecified. | Verify the protocol-specific packet path on both Ethernet handoffs |
| Bridge membership | A single tagged Ethernet service on a GigabitEthernet port or matching SVI and one overlay circuit. Domain, attachment, VLAN on that port and virtual circuit keys must be unambiguous. | Check port capabilities, VLAN provisioning, MTU and isolation |
| Site and redundancy | Point-to-point fixtures require the example form `remote-site`. Multipoint omits it. Single and dual homing are distinct. | Match instance and circuit IDs across peers. Verify topology restrictions, site IDs and active/standby transition on real endpoints |

For bridge members, the command synopsis and the configuration examples
spell the remote-site keyword differently. Rosetta accepts the spelling in
the full device examples. The model currently limits service instance IDs
to positive 16-bit integers, one tagged encapsulation per attachment and one
control statement per instance. These are parser bounds. Verify release
and device limits during Manager preview. Treat VTP and DTP packet handling
as an overlay setting. Local VLAN distribution and trunk negotiation remain
unqualified. No Manager transaction or forwarding test ran for these cases.

Use the [paired site example](examples/sdwan-pair/) to compare two single-homed
endpoints with `rosetta check-sdwan-pair`. The check takes independently
supplied site IDs and compares remote references, service sets, control
packets and VLAN tags without disclosing the site or service values.

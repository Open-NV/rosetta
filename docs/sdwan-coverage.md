# IOS XE Catalyst SD-WAN coverage notes

These findings apply to controller-managed IOS XE Catalyst SD-WAN edge devices (cEdge). Each native sample is scoped to this profile and its stated integration.

## Telemetry

The research fixtures contain cEdge `policy` examples for the qualified `app-visibility` and `ip visibility features` commands. The two commands are siblings under `policy`. CXP and SaaS probe features appear beneath `ip visibility features`. Cisco documents the qualified syntax in the [Catalyst SD-WAN policy command guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) and the Cloud OnRamp for SaaS integration in the [IOS XE Catalyst SD-WAN Cloud OnRamp guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/cloudonramp/ios-xe-17/cloud-onramp-book-xe/cor-saas.html). Verify release, supported device, feature integration, and manager template handling before deployment.

Cisco describes SD-WAN telemetry collection and its management controls in the [Catalyst SD-WAN Monitor and Maintain guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book/m-network.html). It documents Manager-side data collection settings and collection methods, including Manager REST APIs, SNMP, and Flexible NetFlow for BFD metrics. It does not establish generic cEdge model-driven telemetry subscription configuration. Generic IOS XE telemetry command references do not establish managed cEdge qualification.

## Reverse path validation

No cEdge fixture is included. Cisco documents `ip verify unicast source reachable-via` for IOS XE routing platforms, but the command does not appear in Cisco's current [cEdge qualified IP command chapter](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html). Generic IOS XE syntax alone does not establish managed template qualification or cEdge release support.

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

The platform table lists the IR1101, selected IR1800 models and the IR8340.
Only the IR8340 entry covers simultaneous Layer 2 and Layer 3 monitoring.
The table specifies different minimum controller releases. Check the exact
device, Manager and sensor combination. Use synthetic traffic in an
isolated lab. Record the redacted preview, attachment result, running
session, sensor counters, detachment and restored state.

The guide does not give the generated session commands. The inventory leaves
the native sample open. Generic SPAN, ERSPAN and arbitrary autonomous XE
monitor commands still need their own managed-mode references.


## Controller-mode onboarding

The inventory groups onboarding under zero-touch provisioning. The controller-managed workflow uses PnP or a Manager bootstrap. Cisco's [17.2.1r and later installation guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html) explicitly excludes classic AutoInstall and ZTP in controller mode. DHCP discovery of those workflows can switch the device to autonomous mode. Keep an isolated controller lab for enrollment and verify the operating mode before applying policy.

## Packet capture

Cisco lists [embedded packet capture commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) as privileged EXEC operations. The [read-only example](../fixtures/operations/iosxe_sdwan.json) checks existing state. A capture definition is operational and should stay out of Manager template rendering. Interface and direction, match criteria, authorized scope, bounded retention and removal all need separate verification. The existence of a capture command does not establish persistent SPAN support on a given router.

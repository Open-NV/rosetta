# Catalyst SD-WAN applicability and test limits

Each row ties a lab plan to a specific feature and software family. None of
these rows is a live Manager deployment result. The CLI examples in the
[managed corpus](../fixtures/research/iosxe_sdwan.json) are inputs to
offline parsing and configuration review. Keep the Manager template, device
model, release pair and attachment history with any future sanitized trial.

| Inventory feature | Lab | Evidence and boundary |
| --- | --- | --- |
| Chassis and stacking | Physical | [ASR 1006-X with RP3](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/device-info.html) has specific component and onboarding restrictions in 17.5.1a to 17.12.x. Check RP3, ESP, MIP and EPA inventory. No switch stacking inference. |
| RESTCONF | Partial | [Unified SRST](https://www.cisco.com/c/en/us/td/docs/voice_ip_comm/cusrst/requirements/guide/Unified_SRST_Platform_Protocol_Compatibility_Matrix.html) documents controller-mode configuration and monitoring from 12.8 / 17.2.1r. Verify the voice platform and YANG paths. Other resources and general write access remain unqualified. |
| NAT64 and NPTv6 | Manager | [NAT64](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html) separates service pools from DIA overload. Check DNS64, flow direction, session expiry, service routing and translated replies. The companion NAT66 example does not establish general NPTv6 conformance. |
| MSDP and anycast RP | Manager | [MSDP interworking](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/multicast-source-discovery-protocol-ref/support-for-msdp.html) needs 17.11.1a / 20.11.1 or a compatible later pair, a CLI template and external multicast peers. Validate OMP source-active propagation. Anycast RP remains open. |
| VPN multicast | Manager | [Multicast overlay routing](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/multicast-overlay/configure-multicast-overlay-routing.html) supports a service-VPN replicator test with IGMP, PIM and OMP. Provider multicast VPN tunnels need independent evidence. |
| MPLS forwarding | Manager | [CSC-CE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/csc.html) requires an eligible edge and provider BGP peer. See [label checks](mpls.md#managed-ios-xe-carrier-attachment). |
| L3VPN | Manager | [Service-side BGP MPLS](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/vManage-Help/xe-17-vedge-20/b-vmanage-help/m-help-configuration.html) covers Option B, with global VRF carrier interfaces and IPv4 eBGP route-target restrictions. Verify both directions and isolate route leaks. |

## Device location

The [qualified system command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html)
documents static coordinates in decimal degrees. The [managed test cases](../tests/opennv/test_iosxe_sdwan_gps_location.py)
cover either field order, separate lines, six fractional digits and both
geographic limits. The renderer normalizes trailing zeros. A sign change
must remain visible. The model requires a complete pair and rejects
duplicates, automatic detection, geofence and notification options.

The [source configurations](../fixtures/research/iosxe_sdwan.json) use
synthetic coordinates. Keep real site locations private. The model always
requests privacy and Manager review, even after an equivalent round trip.
Confirm the source template, preview, attachment and device readback on a
matching Manager and edge pair.

## What still needs a managed edge test

The following questions remain open in the [managed profile](../inventory/platforms/iosxe_sdwan.md). A feature can be available in autonomous IOS XE or on a separate Ethernet switch. To resolve a managed case, record the cEdge model, installed modules, IOS XE and Manager releases, configuration group or template, generated preview and scoped post-deployment readback. Keep credentials, keys and raw exports out of the repository.

| Question | What the documentation establishes | What to verify on an isolated cEdge |
| --- | --- | --- |
| Can Manager provision local IS-IS and fast reroute? | The [qualified CLI appendix](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html) lists IS-IS advertisement under both OMP address families. The [OMP redistribution guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/OMP-routing-protocol-ref/omp-route-redistribution.html) requires explicit redistribution. The [offline inputs](../fixtures/research/iosxe_sdwan.json) include both advertisement forms. | Independently verify the local IS-IS process, Ethernet circuit and adjacency. Test repair selection and link failure separately from the routes sent to OMP. |
| Do those BGP controls include route reflection, RPKI, BMP or FlowSpec? | The [overlay guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/bgp-protocol-sd-wan.html) covers unicast service routing. The [qualified BGP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) give a baseline for the service-side test. These sources leave the four requested capabilities unresolved. | Check each feature independently in the service VPN. Capture the specific client relationship, validated route state, monitoring session or negotiated FlowSpec family that demonstrates its behavior. |
| Does a routed ACL or DHCP helper establish Layer 2 enforcement? | The [global profile](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/config-groups/configuration-group-guide/m-global-profile-config-group.html) describes IP ACLs. The [service profile](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/config-groups/configuration-group-guide/m-service-profile-config-group.html) covers helper addresses and ACL direction. | Identify the switchport owner and VLAN before testing MAC ACLs, DHCP snooping, source guard, ARP inspection and storm control. Check the binding table and counters against controlled Ethernet traffic for each feature. |

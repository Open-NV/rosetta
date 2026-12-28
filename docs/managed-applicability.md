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

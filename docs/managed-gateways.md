# Managed Catalyst SD-WAN cEdge LAN IP services

This bounded model covers global IPv6 unicast routing, IPv6 ND prefix advertisements and the two ND flags, local DNS server and domain proxy toggles, a PIM candidate RP scoped to a numeric service VPN, and BFD state-change syslog. It applies only to the `iosxe_sdwan` controller-managed profile, never autonomous IOS XE.

The command forms follow Cisco's [IOS XE Catalyst SD-WAN qualified IP command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html). It qualifies `ipv6 nd prefix`, the ND flags and `ip pim [vrf] rp-candidate`. Prefix `no-advertise` is distinct from deleting the prefix. RP interval and priority ranges are 1–16383 seconds and 0–255. `ip dns server` and `ip domain proxy` retain IOS XE semantics and do not promise resolver operation. The [qualified BFD command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bfd-commands.html) documents `alarms alarm bfd-state-change syslog` in system mode from IOS XE 17.6.3, emitting a message per state-change event/session.

All cases are synthetic. Confirm target release and Manager CLI template preview, feature ownership and resulting device configuration. Check service VPN existence and reserved IDs, routed Ethernet interface/address, DNS resolver/client settings, and multicast RP/BSR/ACL/topology. IPv6 routing is only a prerequisite. ND flags do not create DHCPv6 service. RP candidate configuration does not create a BSR or multicast path. BFD syslog is a device log toggle. Manager alarm configuration is separate. Omitted PIM intervals and priorities stay absent through translation. The closed-world check flags missing interfaces and service VPNs.

Find the [native cases](../fixtures/research/iosxe_sdwan.json) by their `iosxe-sdwan-lan-` IDs in the [research map](../inventory/research-map.psv).

## Explicit global IPv6 forwarding

The [Cisco qualified CLI reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html) lists both forms under RIP commands beginning in 17.8.1a. They apply in global configuration mode independently of RIP. The model preserves enabled, explicitly disabled and omitted settings separately. The guide describes forwarding as disabled by default. A Manager preview or readback that omits a default still requires review. The device check flags forwarding changes, including removal, for Manager and service review. Confirm the Ethernet attachment, VPN, routes, failover and both directions of traffic in an isolated fabric.

See [global routing scope](global-routing.md) for release and platform differences.

# RPKI cache configuration

`opennv_rosetta.rpki` models the router-to-cache endpoint configuration for IOS, IOS XE, IOS XR, NX-OS, EOS, and VyOS. The NX-OS profile also preserves selected inbound origin-state matches. The projection does not implement a validator, signaling protocol or policy engine. The projection never opens a connection to a cache.

The typed root is `rpki`, with a profile and an ordered list of cache entries. Each entry records an identifier and literal address. Platform-specific fields preserve only documented endpoint settings. IOS XE requires TCP port and refresh interval. IOS XR supports TCP port and optional preference or bind-source interface. NX-OS supports the documented cache description, TCP port, VRF, and cache intervals. EOS requires a named cache and host. VyOS requires port and preference for each cache and can set a polling period.

Only literal IP addresses are accepted, including loopback addresses for a cache running locally. This excludes the documented FQDN option available on VyOS and hostname cache identifiers available on IOS XR. No DNS lookup or network request occurs during parsing or validation, so this projection has no URL or hostname fetch path. No SSH transport, SSH username, password, key, or private-key material is modeled. Unknown or malformed RPKI cache commands fail closed.

The [classic IOS reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-a1.html) lists the TCP cache command for 15.2(1)S and the Cisco 7200 in 15.2(4)S. The [classic IOS examples](../fixtures/research/ios.json) use literal IPv4 or IPv6 addresses with explicit ports and refresh intervals of 1 through 65535 seconds. Cache configuration can affect BGP route selection. Confirm the image and test loss of a validator in isolation. IOSv behavior remains open.

The IOS XE example includes a 600 second refresh interval. An earlier example omitted that argument. The regression suite checks that the incomplete form fails. The IOS XE adapter currently accepts 1 through 86400 seconds as a conservative modeling limit. The [Cisco BGP command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-a1.html) shows the syntax and requires a separate validator. Loopback literals in syntax tests require a separately provisioned local service. They do not show that the device hosts one.

Rosetta keeps CLI cache settings under a single BGP process on output, even when EVPN peers are present. VyOS cache settings are independent of the BGP process. A manual review must check the source interface, VRF reachability, transport protection, validator trust, policy, loss of service and stale-record behavior. No sessions are initiated by the parser.

## NX-OS inbound origin policy

The [Nexus 9000 NX-OS 10.6 BGP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html)
distinguishes `valid`, `invalid` and `not-found`. Rosetta keeps the configured
state, route-map sequence and permit or deny action. The three independent
test vectors are single clauses. A single permit clause can implicitly deny
unmatched routes. Review the entire map before attachment.

The [documented example](../fixtures/research/nxos.json) pairs a denial for
invalid origins with an explicit final permit. A definition can exist before
it has a consumer. The modeled attachment is to an inbound IPv4 or IPv6
unicast neighbor. A conflicting outbound, EVPN or forwarding-policy attachment
is rejected. Test the source of validation state, loss of all caches, stale
entries and resulting advertisements with peers before deployment.

## Syntax and scope references

- IOS XE 17.x describes the router-mode command and required port and refresh arguments in the [BGP origin-AS validation guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=1547).
- IOS XR 26.x documents `rpki server`, TCP transport, preference, and optional bind-source in the [ASR 9000 BGP configuration guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-bgp.html).
- NX-OS 10.6 documents cache configuration under router BGP, default TCP port 323, transport port, VRF, and intervals in the [Nexus 9000 BGP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html).
- EOS shows a named cache and host in its [RPKI security advisory](https://www.arista.com/en/support/advisories-notices/security-advisory/25044-security-advisory-0222). The adapter limits EOS to that documented shape and does not infer transport defaults.
- VyOS rolling documents cache address, TCP port, preference, and polling interval in its [RPKI configuration guide](https://docs.vyos.io/en/rolling/configuration/protocols/rpki.html).

Vendor syntax varies by platform and release. Consult the matching command reference and feature support for the deployed hardware before applying a candidate. A parse or render round trip proves only that this modeled subset is internally representable.

IOS XE documentation describes the refresh argument as seconds without giving a numeric range; the projection stores a positive uint32 value. IOS XR documents cache preference values from 1 through 10. VyOS documents preference values from 1 through 255, unique among configured caches, and requires both port and preference for each cache. NX-OS documents a default RTR port of 323 and interval semantics but does not state interval numeric bounds in the referenced guide; the projection uses positive uint32 representation bounds rather than claiming those are vendor command limits. VyOS polling period is documented from 1 through 86400 seconds.

## IOS XE readback

On autonomous Catalyst 8000V 17.18.5, the [combined trial](c8000v-servers.md)
returned the configured BGP cache address, TCP port and refresh interval.
The earlier BGP-only readback did not pass verification. No cache connection
or effect on routing has been established.

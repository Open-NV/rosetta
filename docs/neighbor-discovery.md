# IPv6 neighbor discovery

`interfaces/interface/config/neighbor-discovery` preserves the explicitly
supplied settings. It does not infer routing state, interface capabilities,
addressing, DHCPv6 service, or timer defaults.

| Item | Typed coverage |
|---|---|
| Router advertisements | `max-interval-s` in 4–1800 seconds. An explicit `min-interval-s` requires a maximum, starts at 3 seconds, and cannot exceed three quarters of that maximum. |
| Router lifetime | `router-lifetime-s` in 0–9000 seconds. Zero removes the default-router indication while advertisements can continue. An explicit nonzero lifetime must cover the configured maximum interval. |
| Other timers | `reachable-ms` in 0–3,600,000 ms and `solicitation-interval-ms` in 1–3,600,000 ms. This is a conservative subset. EOS requires a solicitation interval of at least 1,000 ms. |
| DHCPv6 signaling | `managed-address` and `other-configuration` preserve both affirmative and explicit negative forms. Omitted fields remain unspecified. |

Review [RFC 4861 section 6.2.1](https://www.rfc-editor.org/rfc/rfc4861.html#section-6.2.1)
and the target release. [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i3.html),
[autonomous IOS XE](../fixtures/research/iosxe.json) and
[EOS](https://www.arista.com/en/um-eos/eos-ipv6) use spaced RA commands.
[NX-OS](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/7-x/command_references/configuration_commands/b_Using_N9K_Config_Commands/b_N9K_Bookmap_chapter_010101.html)
uses a hyphen and the `min` keyword.
[IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.html)
also uses a hyphen. This XR profile accepts only the maximum interval.
Millisecond RA modes, retry counts, preference and prefix lifetime options
remain outside this typed subset. No managed XE support is inferred.

SONiC VLAN router advertisements are covered separately on the `sonic` profile
in the `config/sonic-ra` container. Its `interval-s` leaf maps to `VLAN_INTERFACE.nd_ra_interval`
(1–1800 seconds), and `other-configuration` maps to
`nd_other_config_flag`. Omitted flags and timers stay absent. See the [SONiC switching guide](sonic-switching.md) for the upstream constraints.

For qualification use an isolated IPv6 segment. Observe periodic and
solicited advertisements, lifetimes, M/O flags and host routing state.
After changing the lifetime to zero, verify that the host withdraws the
default route and retains any independently valid on-link prefixes.
Check the resulting configuration and host recovery after rollback.
The [offline tests](../tests/opennv/test_neighbor_discovery.py) compare
syntax and timer constraints only.

## IOS XR router advertisements on Cisco 8000

The [Cisco 8000 guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-stack-traffic-control-and-address-management/ipv6-neighbor-discovery.html) documents separate controls for periodic advertisements and replies to hosts beginning with IOS XR 25.4.1. Rosetta keeps them on the individual interface.

```text
interface FourHundredGigE0/0/0/1
 ipv6 address 2001:db8:1::1/64
 ipv6 nd unsolicited-ra disable
 ipv6 nd solicited-ra unicast
!
```

This example stops periodic advertisements and requests unicast responses to eligible solicitations. The setting `xr-unsolicited-ra-disabled` records the first command. The field `xr-solicited-ra` records either `unicast` or `disable`. Omission leaves each option unspecified. Disabling both on one interface produces an extra warning because hosts may lose their default router.

These commands affect what the router sends. They provide no evidence of protection against incoming rogue advertisements. The [examples](../fixtures/research/iosxr.json) exclude older command spellings and subscriber templates. Check platform support, active gateway role and reply destination on an isolated Ethernet link. Capture periodic traffic and host requests separately, including recovery after rollback. The [offline tests](../tests/opennv/test_xr_ra_response.py) cannot confirm packet delivery.

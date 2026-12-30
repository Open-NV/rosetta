# IOS XE carrier-grade NAT and port allocation

Autonomous IOS XE can explicitly select `ip nat settings mode cgn` or request a return to traditional operation with `ip nat settings mode default`. The `ios-cgn` subtree records the mode only when supplied. Omission leaves the mode unspecified. Duplicate or conflicting commands fail validation. A merge that changes an existing explicit mode requires separate review.

Selecting the mode does not configure an inside/outside topology, NAT pools, subscriber matches, mappings, logging, or translations. Cisco documents that no NAT outside mappings can be configured in CGN mode, a mode change on an active NAT device is not allowed, and switching from traditional NAT requires removing existing outside mappings. The transition can disrupt NAT. Review the complete current NAT configuration and the target image’s procedure before changing mode. Do not treat adding this one line as an atomic live migration or deploy it as a standalone CGN service.

The hardware fixture ties this native fragment to an ASR 1000 and IOS XE 16 CGN guide. Cisco’s feature history dates CGN to IOS XE 3.6S and explicitly says the feature is unsupported on ISR 4000. This projection has no SKU field, so a parsed IOS XE profile does not imply that a particular router supports the feature. Confirm platform/SKU and software support first. The cited IOS XE guide also excludes CGN with asymmetric box-to-box redundancy, disallows outside mappings and some NAT options, and states CGN operates on IPv4 traffic.

## Public addresses, port allocation and logging

[Paired-address pooling](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-pool.html) keeps a subscriber on the same public address. Changing the setting can clear active translations. The [command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-i3.html) associates these options with IOS XE. Rosetta keeps them on the standalone IOS XE profile.

```text
ip nat settings mode cgn
ip nat settings pap limit 120 bpa set-size 512 step-size 8
ip nat log translations flow-export v9 udp destination 192.0.2.90 2055
```

The [full example](../fixtures/hardware/iosxe.json) named `iosxe-cgn-bpa-pool-export` adds two Ethernet interfaces, a subscriber access list and a public pool. The collector address is for documentation. Check logging permissions, reachability and the events received.

| Command option | What Rosetta records |
|---|---|
| `pap` or `no ip nat settings pap` | Explicit pairing on or off. A disabled setting cannot carry extra options. |
| `limit` | Subscriber limit of 30, 60, 120, 250, 500 or 1000 per public address. |
| `bpa` | Request bulk port allocation. Rosetta preserves missing options without choosing defaults. |
| `set-size` | Block of 64, 128, 256, 512, 1024 or 2048 ports. |
| `step-size` | Port spacing of 1, 2, 4 or 8. The maximum is 2 at limit 30 and 4 at limits 60 and 250. |
| `single-set` | Limit each subscriber to one block. |
| `flow-export v9 udp destination` | One IPv4 collector and UDP port. |

Cisco’s [bulk port allocation guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html) requires CGN mode. Rosetta flags an omitted mode for review and rejects explicit default mode with bulk allocation. The guide lists an upper bound of 16 for limit 1000, while the command reference lists literal steps only up to 8. The parser follows the narrower command syntax. Verify release-specific combinations on the target.

Rosetta rejects interface overload and static public addresses overlapping an explicitly referenced bulk pool. Check for additional mappings outside the fragment. Account for reserved ports, application gateways that require a step of 1 and limits on destination logging. In isolation, compare allocated and released port blocks against collector events, verify exhaustion behavior, then restore the previous configuration.

## Verification boundary

Offline tests check the modeled settings through parsing and rendering. Command order may change. They do not show that a router accepts the command, that an existing deployment can safely change modes, or that CGN is operational. Before a planned change, inventory outside mappings, active translations, redundancy mode, and dependent timeout settings. After an approved device-specific change, verify the running mode and NAT statistics, then validate intended translation behavior with controlled subscribers and public pool addresses. Preserve before/after configuration and translation evidence separately.

## Source

- [Cisco IOS XE 16 Carrier Grade NAT guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-16/nat-xe-16-book/iadnat-cgn.html) documents the exact mode command, CGN restrictions and transition requirements, example workflow, and ISR 4000 limitation.
- [Cisco IOS XE 17 Carrier Grade NAT guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-cgn.html) repeats the mode transition restrictions and CGN operating behavior for the IOS XE 17 documentation set.

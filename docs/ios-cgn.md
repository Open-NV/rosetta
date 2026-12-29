# IOS XE Carrier Grade NAT mode

Autonomous IOS XE can explicitly select `ip nat settings mode cgn` or request a return to traditional operation with `ip nat settings mode default`. The `ios-cgn` subtree records the mode as a mandatory enumeration. Omission leaves the mode unspecified. Duplicate or conflicting commands fail validation. A merge that changes an existing explicit mode requires separate review.

Selecting the mode does not configure an inside/outside topology, NAT pools, subscriber matches, mappings, logging, or translations. Cisco documents that no NAT outside mappings can be configured in CGN mode, a mode change on an active NAT device is not allowed, and switching from traditional NAT requires removing existing outside mappings. The transition can disrupt NAT. Review the complete current NAT configuration and the target image’s procedure before changing mode. Do not treat adding this one line as an atomic live migration or deploy it as a standalone CGN service.

The hardware fixture ties this native fragment to an ASR 1000 and IOS XE 16 CGN guide. Cisco’s feature history dates CGN to IOS XE 3.6S and explicitly says the feature is unsupported on ISR 4000. This projection has no SKU field, so a parsed IOS XE profile does not imply that a particular router supports the feature. Confirm platform/SKU and software support first. The cited IOS XE guide also excludes CGN with asymmetric box-to-box redundancy, disallows outside mappings and some NAT options, and states CGN operates on IPv4 traffic.

## Verification boundary

Offline parsing and rendering prove only recognition and exact text reproduction. They do not show that a router accepts the command, that an existing deployment can safely change modes, or that CGN is operational. Before a planned change, inventory outside mappings, active translations, redundancy mode, and dependent timeout settings. After an approved device-specific change, verify the running mode and NAT statistics, then validate intended translation behavior with controlled subscribers and public pool addresses. Preserve before/after configuration and translation evidence separately.

## Source

- [Cisco IOS XE 16 Carrier Grade NAT guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-16/nat-xe-16-book/iadnat-cgn.html) documents the exact mode command, CGN restrictions and transition requirements, example workflow, and ISR 4000 limitation.
- [Cisco IOS XE 17 Carrier Grade NAT guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-cgn.html) repeats the mode transition restrictions and CGN operating behavior for the IOS XE 17 documentation set.

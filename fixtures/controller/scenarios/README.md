# Controller policy scenarios for managed IOS XE

These synthetic cases are inputs for `rosetta audit-controller`. Each has its own application, site, VPN and SLA dependencies as applicable. Keep the Controller file separate from edge CLI. Test signatures, attachments, policy distribution and traffic independently on an enrolled lab fabric.

| Input file | Offline assertion | Live test still needed |
| --- | --- | --- |
| [Voice and data](aar-voice-data.cfg) | Two Ethernet branches, two VPNs, strict voice SLA, sequence ordering and explicit default SLA | Compare loss, jitter and latency to BFD measurements. Verify strict failure behavior and unmatched traffic. |
| [Application path preference](aar-path-preference.cfg) | Named applications, separate application families, multiple preferred colors, strict and backup in different sequences | Confirm signatures and TLOC colors, then degrade and restore each path. Ordering preserves the file and does not prove selection priority. |
| [DNS selection](aar-dns-direction.cfg) | Requests and responses, DNS application list and independent SLA actions | Confirm split DNS, response direction and actual classifier hits. |
| [Central data filters](central-data-voice-sig.cfg) | Port list, packet length, SIG redirection, explicit drop and unmatched accept | Verify both directions and which packets actually hit the redirection. |
| [Direct Internet access](central-nat-transport.cfg) | From-service direction and transport NAT through VPN 0 | Confirm NAT-enabled transport, route, return traffic and translations. |
| [Security fallback and marking](central-sig-fallback.cfg) | SIG fallback, DSCP rewrite, logged and counted drops, unmatched drop | **Fallback can bypass the inspection service.** Review authorization before testing a tunnel failure. Verify treatment on failure and restoration, markings and counters. |
| [Customer network tags](central-tags.cfg) | Resolve two directional tags and an application against separate Controller lists and [branch filters](../../devices/managed/partner-tags.cfg) | Check IPv4 and IPv6 counters for included and excluded clients |
| [Application routing with tags](aar-tags.cfg) | Resolve application and partner tags before selecting the SLA | Confirm application recognition and transport selection |

## Evidence and assumptions

- The [Controller tagging guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/policies/policies-configuration-guide/c-policy-configuration-tagging/c-configure-packet-tagging-using-the-cli.html) shows where to define tags. See [the comparison steps](../../../docs/controller-policy.md#check-tags-against-a-branch-router) for the limits and release assumptions.

- Cisco's [qualified policy command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) describes application membership, DNS matches, centralized data actions, NAT and DSCP. One application list uses either applications or families. The signature catalog varies by release. A spelling match in this corpus carries no catalog guarantee.
- Cisco's [application-aware routing guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/application-aware-routing.html) documents strict SLA enforcement, preferred colors and backup colors. The same action cannot request strict enforcement and a backup color. The examples assume MPLS, Internet or LTE colors are defined on the intended fabric. A color name alone provides no evidence about the underlying link.
- Cisco's [centralized policy guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/centralized-policy.html) covers application and DNS selectors, SIG actions and fallback. The documented SIG fallback release boundary is IOS XE 17.8.1a and Manager 20.8.1. Check the Controller and device releases together. Ordinary and DNS application-list selectors cannot coexist in one match.

Regression tests check each file, its canonical re-rendering, review codes and invalid combinations. These cases have no Manager preview, Controller readback or packet measurement. All addresses, policy names, identifiers, sequence values, thresholds and combinations are test choices.

# Global IPv4 BGP neighbor controls

This typed subset covers selected per-neighbor controls for direct global IPv4 BGP neighbors with an explicit `remote-as`. It keeps default-route origination, inbound soft reconfiguration, and TTL security separate from explicit address-family controls. It does not model IPv6 peers, VRF peers, peer groups, or address-family-scoped variants of these commands.

## Cisco IOS and autonomous IOS XE

The IOS and autonomous IOS XE profiles accept this router-level fragment. It references a separately defined route map.

```text
router bgp 64512
 neighbor 192.0.2.18 remote-as 64513
 neighbor 192.0.2.18 default-originate route-map DEFAULT-OUT
 neighbor 192.0.2.18 soft-reconfiguration inbound
 neighbor 192.0.2.18 ttl-security hops 1
```

`default-originate` without a route map is also modeled. The optional route map must exist in the target configuration. When merging into a neighbor with conditional origination, an explicit bare command requires separate review. It could advertise a default even when the old condition is false. An unrelated neighbor edit preserves the condition. TTL security accepts hop counts from 1 through 254. Cisco documents this control for eBGP peers, including multihop eBGP. Cisco makes this setting mutually exclusive with `ebgp-multihop` on the same peer. Configure the check on both peers for protection in both directions.

The [IOS neighbor command reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html) and [IOS XE BGP guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-bgp4.html) explain how origination and route maps interact. Confirm which prefixes satisfy the condition and verify the default at the peer before and after withdrawing the trigger. Inbound soft reconfiguration retains updates and can consume significant memory. Check actual peer capabilities and route volume separately. A route-refresh exchange alone does not prove update retention.

[Cisco IOS BGP command reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp4.html) · [Cisco IOS XE 17.x BGP neighbor session options](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-neighbor-0.html)

[Autonomous Catalyst 8000V 17.18.5](../lab/c8000v/README.md#observed-global-neighbor-settings) returned the exact global BGP process and neighbor settings in [trial 2](../fixtures/captures/iosxe/c8000v-bgp/trial-2.json). The candidate requested unconditional default origination. The conditional route map shown above, remote acceptance, actual TTL checks, saved configuration and restart behavior remain unverified. [Trial 1](../fixtures/captures/iosxe/c8000v-bgp/trial-1.json) stopped before sending the candidate.

## Arista EOS

EOS uses `ttl maximum-hops` for the Generalized TTL Security Mechanism (GTSM). The documented range is 0 through 254.

```text
router bgp 64512
 neighbor 192.0.2.18 remote-as 64513
 neighbor 192.0.2.18 ttl maximum-hops 1
```

The Arista command reference accepts an IPv4 or IPv6 neighbor or peer-group identifier. This typed subset exposes only the direct global IPv4 neighbor form. Simultaneous `ebgp-multihop` and `ttl maximum-hops` are conservatively unmodeled. The cited EOS guide does not establish whether the combination is accepted or its behavior.

The [Arista EOS BGP guide](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) describes the TTL threshold. The [cEOSarm 4.35.8M trial](../fixtures/captures/eos/gtsm/trial-1.json) retained all three global peer settings for 2, 0 and 254 hops. Reproduce it with the [isolated campaign](../lab/eos/campaign/README.md#ipv4-bgp-ttl-settings). No routing peer was attached.

## Scope and qualification

The fields belong to the global neighbor object and do not imply AF-specific policy or state. Cross-profile rendering is rejected because IOS, IOS XE, and EOS have different native command forms and TTL-security constraints. A successful render only establishes that the selected profile can express this modeled configuration.

Validate the exact software release and platform on a real device. Confirm command acceptance, route-map references, running and saved configuration, and behavior after restart. A peer trial is required to verify default-route advertisement, inbound route handling, and BGP session establishment. TTL security should be configured on both endpoints with a hop count matching the designed path. The offline device check flags origination policy, memory use and TTL assumptions for review. The [negative tests](../tests/opennv/test_bgp_session_policy.py) also cover missing route maps, wrong command scopes and contradictory hop settings.

# IOS XR VPN peers and customer VRFs

A provider edge has three distinct configuration scopes. A customer neighbor
can use the same address as a neighbor in a different VRF. The VPN address
family on the provider session is independent of the address used to reach
the peer.

| Native scope | Rosetta path under the device | Preserved intent |
|---|---|---|
| `vrf NAME` | `network-instances/network-instance/config/vpn-targets` | Import and export targets per IPv4 or IPv6 family |
| `router bgp ASN` | `routing/bgp/afi-safi` and `routing/bgp/neighbor/neighbor-afi-safi` | VPNv4 and VPNv6 activation, provider transport and policy attachment |
| `router bgp ASN / vrf NAME` | `routing/bgp/vpn-instance` | RD, customer families, per-VRF labels, connected or static redistribution and customer neighbors |

The [Cisco 8000 IOS XR 7.8.x L3VPN guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=54)
shows separate VRF targets, BGP VRF settings and provider peers. Its
[PE to CE example](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=57)
attaches the customer policies beneath the neighbor family. The
[NCS BGP reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html)
includes VRF neighbor mode for `timers`, `update-source` and
`ebgp-multihop`. Confirm the exact platform and release before combining
forms from these sources.

## What the tests check

The [XR examples](../fixtures/research/iosxr.json) include these related inputs.

- `iosxr-l3vpn-vrf-rd-route-targets` and `iosxr-l3vpn-vrf-ipv6-route-target`
  remain negative examples. They place targets under the BGP VRF.
  Use the IPv4 and IPv6 `separate-target-scope` examples for the corrected hierarchy.
- `iosxr-l3vpn-ipv4-overlap-two-ce` and `iosxr-l3vpn-ipv6-overlap-two-ce`
  each use two tagged Ethernet handoffs with overlapping customer IPs and
  prefixes. The [regressions](../tests/opennv/test_xr_l3vpn.py) check tags,
  RDs, targets, remote AS numbers, provider activation and per-peer policy.
  Using a different policy that still exists must change the comparison.
- The multihop cases distinguish a numeric TTL from bare `ebgp-multihop`.
  The timer examples preserve explicit zeros. The configured values alone
  cannot establish the timers negotiated with the peer.
- The original `iosxr-vrf-bgp` includes a commit boundary. The session
  reader preserves it separately. A VRF fragment without an RD retains
  the omission and requests review.

## Deployment checks

Confirm both customer policy directions and the exact accepted and advertised
prefixes. Inspect each customer forwarding table and isolate overlapping
prefixes. Verify provider VPN capabilities, route targets and label
transport end to end. Test filtering, path loss and recovery separately.
Review unfiltered redistribution before applying any example.

The [YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) preserves explicit
declarations. The current customer redistribution subset has no attached
redistribution policy, and provider VPN families support activation and
per-neighbor policy only. Other forms must remain outside this subset until
tested. These are offline tests. No XR guest, peer exchange or MPLS forwarding
measurement is claimed.

# IOS XR IS-IS segment identifiers

Rosetta stores SR-MPLS enablement once under `xr-segment/isis`. It renders `segment-routing mpls` and the optional `sr-prefer` in the matching IS-IS address family. The base IS-IS process needs a NET and an IPv4 unicast family. Manual assignments and mapping policy live in `xr-segment/sid`.

- Loopback prefix SIDs use an index or an absolute label. The model distinguishes an explicit algorithm 0 from omission and retains supported `n-flag-clear`, `explicit-null` and `php-disable` options.
- Manual adjacency SIDs require explicit point-to-point operation and the matching interface family. Supported names include GigabitEthernet, TenGigE, HundredGigE, FourHundredGigE and Bundle-Ether, with optional subinterfaces. The original research fragment `iosxr-sr-mpls-isis-adjacency-sid` omits point-to-point and remains a negative test.
- Mapping-server entries carry a canonical prefix, first SID index and range. Advertisement controls retain local and domain-wide scope. The model distinguishes implicit receive behavior from explicit enable or disable.

## Combined configuration

This synthetic example exercises the scopes together. The numeric values are for isolated parser tests.

```text
segment-routing global-block 16000 23999
segment-routing local-block 15000 15999
interface Loopback0
 ipv4 address 192.0.2.1 255.255.255.255
interface TenGigE0/0/0/1
 ipv4 address 198.51.100.1 255.255.255.252
router isis CORE
 net 49.0001.0000.0000.0101.00
 address-family ipv4 unicast
  metric-style wide
  segment-routing mpls sr-prefer
  segment-routing prefix-sid-map advertise-local
  segment-routing prefix-sid-map receive disable
 interface Loopback0
  address-family ipv4 unicast
   prefix-sid index 101
 interface TenGigE0/0/0/1
  point-to-point
  address-family ipv4 unicast
   adjacency-sid index 32 protected
segment-routing
 mapping-server
  prefix-sid-map
   address-family ipv4
    203.0.113.0/32 2048 range 8
```

## What the checks establish

The parser checks matching process, interface and family scopes. Reference checks report missing interface addresses and missing local maps. Rosetta rejects conflicting mapping ranges. A declared SRGB allows it to resolve prefix indexes and mapping ranges, check their bounds and detect conflicting absolute labels. Without an SRGB, some index-to-label conflicts cannot be determined. Adjacency indexes use a separate local block (SRLB). For example, index 101 means label 16101 for the prefix and 15101 for an adjacency in the displayed blocks. Equal offsets in these two disjoint blocks are valid. Rosetta rejects overlapping blocks, out-of-range local assignments and absolute adjacency labels inside the declared global block. Omitted blocks stay absent. Check device allocations, domain-wide uniqueness, the peer, label programming and forwarding separately.

The Cisco 8000 guide identifies manual adjacency SIDs for selected 8200, 8700 and 8800 variants from 24.4.1. Confirm support on each target. The ASR 9000 mapping reference covers a separate family and release range.

The [Cisco 8000 command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/b-segment-routing-cr-8k.pdf#page=64) gives the inclusive manual local label limits of 15000–1048574 and a maximum block size of 262143. A configured change can remain pending if labels are occupied. Check the active and pending allocations on the target before relying on new labels.

## Cisco sources

- [Cisco 8000 IOS XR 24.1–24.4, Configure Segment Routing for IS-IS Protocol](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/24xx/configuration/guide/b-segment-routing-cg-cisco8000-24xx/configuring-segment-routing-for-is-is-protocol.html) — activation, prefix SID syntax and semantics, P2P manual Adj-SID syntax, and platform history.
- [Cisco 8000 IOS XR 25.1–25.4, Configure Segment Routing for IS-IS Protocol](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-segment-routing-for-is-is-protocol.html) — current 25.x activation and prefix syntax, including platform/release restrictions.
- [Cisco ASR 9000 IOS XR 26.1–26.4, Configure Segment Routing Mapping Server](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/segment-routing/configuration/guide/b-segment-routing-cg-asr9000-26xx/configure-sr-mapping-server.html) — mapping entry shape, advertisement controls, and mapping-server limitations. In particular, entries learned by one IS-IS instance are not consumed by another IS-IS instance.

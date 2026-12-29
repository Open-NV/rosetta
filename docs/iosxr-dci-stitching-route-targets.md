# IOS XR DCI stitching route targets

The typed VPN route-target model now represents the IOS XR DCI `stitching`
keyword on individual VRF route-target rows. A regular target and a stitching
target can coexist under the same IPv4 or IPv6 unicast address family and
direction. Parsing and rendering retain the VRF and address-family scope.

For example, the regular `64512:170` and stitching `64512:171` targets below
remain distinct in the typed model and render back into the same native group:

```text
vrf LAB-DCI
 address-family ipv4 unicast
  import route-target
   64512:170
   64512:171 stitching
  !
  export route-target
   64512:170
   64512:171 stitching
  !
 !
!
```

Stitching targets use the separate `vpn-targets/stitching-target-set` list;
ordinary targets remain in `vpn-targets/target-set`. Both lists are keyed by
family and direction. The implementation accepts only literal route targets
and rejects duplicate values within a direction, including a value repeated
across regular and stitching sets. Stitching values are limited to IOS XR
network-instance VRF IPv4/IPv6 address families and import/export directions.
They are not accepted in IOS XR BGP VPN-instance targets or other profiles.

This models only the route-target syntax. DCI route re-origination, BGP
neighbors, route distinguishers, advertisement controls, and loop prevention
remain separate configuration and validation work. Cisco documents regular
and stitching target sets as independent and shows the `stitching` keyword on
the route-target value in its [IOS XR 26.x NCS 5500 DCI guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l3vpn-cg-ncs5500-26xx/implementing-dci-vxlan-l3gw.html).

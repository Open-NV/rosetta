# Cross-VRF route-target pair review

`check_vpn_pair()` parses two native candidates and compares the selected VRF's explicit route-target import and export intent. It returns only static issue and review codes, the requested direction, and the directions supported by matching target values. Configuration values and VRF selectors are not included in the result.

```python
from opennv_rosetta.vpn_pair import check_vpn_pair

result = check_vpn_pair(
    "iosxr", left_text, "BLUE",
    "nxos", right_text, "BLUE",
    family="ipv4", expected="bidirectional",
)
```

Expected modes are `bidirectional`, `isolated`, `left-to-right`, and `right-to-left`. A direction is present when the source VRF has an explicit export target that intersects the receiving VRF's import targets. `both` is evaluated as import plus export.

`family="ipv4"` and `family="ipv6"` select the corresponding target family. `family="vrf"` is reserved for classic IOS VRF-scoped IPv4 target configuration and is accepted only when both profiles are `ios`.

The check compares candidate intent only. It does not establish that BGP VPN address families are enabled, that a route exists or is eligible for import, that an MPLS/EVPN transport is operational, or that packets can reach a destination. Cross-profile target behavior is reported for review because syntax and defaults can differ. A successful result is not a routing or forwarding test.

The pure `compare_vpn_target_sets()` helper accepts already parsed `vpn-targets` objects for focused offline checks. The public parse-backed function expects Cisco VRF targets under `network-instances/network-instance` and EOS targets under `routing/bgp/vpn-instance`.

## Replaying the Ethernet examples

Run from the repository root with the local package installed. Change the expected direction to verify the negative path. A mismatch exits with status 1.

```sh
dir=fixtures/devices/vpn
rosetta check-vpn-pair iosxe "$dir/branch-iosxe.cfg" iosxr "$dir/hub-iosxr.cfg" --left-vrf PARTNER --right-vrf CLIENT --expected bidirectional
rosetta check-vpn-pair iosxe "$dir/branch-iosxe.cfg" eos "$dir/partner-eos.cfg" --left-vrf PARTNER --right-vrf SERVICE --expected left-to-right
rosetta check-vpn-pair iosxe "$dir/branch-iosxe.cfg" nxos "$dir/isolated-nxos.cfg" --left-vrf PARTNER --right-vrf SEPARATE --expected isolated
```

The CLI defaults to IPv4. Select `--family ipv6` for an explicit IPv6 policy. A route distinguisher identifies otherwise overlapping VPN prefixes and is excluded from the import and export comparison. Empty route-target policy, missing families, automatic derivation and route-map expressions do not establish isolation. When one direction lacks explicit policy, review the warning even if the requested one-way overlap matches.

## Platform syntax and evidence

- [Classic IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/15-s/mp-l3-vpns-15-s-book/mp-multi-vrf-vrf-lite.html) attaches the targets directly to the IPv4 VRF.
- [Autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l3_vpns/configuration/xe-17/mp-l3-vpns-xe-17-book/mpls-vpn-vrf-cli-for-ipv4-and-ipv6-vpns.html) uses a VRF definition with per-family policy. Managed XE requires a separate controller-specific review.
- [Nexus 9000 NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-106x.pdf#page=336) uses a VRF context and unicast family. Both directions are checked for a literal `both` statement.
- IOS XR separates [BGP VRF route distinguishers](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=19) from [VRF target lists](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l3vpn/78x/b-l3vpn-cg-cisco8000-78x.pdf#page=28). Two previous examples that combined these contexts remain rejection cases.
- [EOS](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn) places targets in the BGP VRF. Selectors retain the VPN IPv4 or VPN IPv6 family.
- [VyOS](vyos-vpn.md) requires a declared VRF with a table and corresponding explicit VPN action and route targets for each configured direction in the selected policy.

The examples are synthetic and omit a complete provider core. Confirm the release, labels, routing sessions, filtering, import maps and actual routes on each device. A matching intersection alone cannot establish tenant isolation.

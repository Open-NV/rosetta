# Managed cEdge BGP peer-group prefix limit

This is a narrow typed projection for Cisco IOS XE Catalyst SD-WAN. It supports IPv4 unicast prefix limits on existing BGP peer groups. The example refers to `LAB-TRANSIT` by name.

```text
router bgp 64512
 address-family ipv4 unicast
  neighbor LAB-TRANSIT maximum-prefix 500 80 restart 10
 exit-address-family
```

The model records the peer-group name, maximum prefix count, optional threshold percentage, and optional restart interval in minutes. The count must be positive; threshold is 1–100; restart is 1–65535 minutes. An omitted threshold retains Cisco’s documented 75 percent default. An omitted restart means Cisco documents the exceeded-limit session remains down. With the example, 400 prefixes reaches the warning threshold and 500 exceeds the limit; the configured restart interval is ten minutes.

Cisco’s Catalyst SD-WAN qualified BGP reference documents `neighbor maximum-prefix` in address-family configuration mode, accepts either an IP address or peer-group name, and records qualification for vManage CLI templates beginning in IOS XE Catalyst SD-WAN 17.2.1v. Its syntax has no `warning-only` option, so this projection rejects and does not render warning-only behavior. The 26.x-and-later Manager guide separately describes maximum-prefix reach policies including restart, warning-message, and disable-peer options; that broader UI does not expand this CLI projection.

A merge replaces a supplied group's entire limit command. A new bare limit drops any old threshold and automatic restart. Missing groups keep their previous settings. The same rule applies to direct CLI neighbor limit commands. Review any change between warning and enforcement before use. Other neighbor controls keep their own merge semantics.

Group names in this projection start with an ASCII letter, continue with letters, digits, underscores, dots or hyphens, and fit in 128 characters. The reserved name `all` is excluded. The model reports an unresolved external group even if the proposed and observed commands match. Verify membership independently.

## Boundaries

- `LAB-TRANSIT` is only a reference to a peer-group that must already exist and be configured appropriately. This projection does not define the group, add neighbors to it, or model inherited settings or activation.
- The local ASN `64512` and IPv4 unicast address-family scope are explicit. No IPv6, VRF, neighbor-address form, warning-only policy, peer membership, or route-policy behavior is implied.
- This does not configure Ethernet, addressing, a VRF, or a transport. Confirm the actual Ethernet interface, L3 adjacency, peer identity, and routing context independently.
- Parse/render and fixture evidence establish only that this bounded text is represented and reproduced. They do not establish a successful Manager preview, template push, device acceptance, readback, peer state, prefix count, threshold alert, restart, or forwarding result.

## Operator checks

1. Check the target cEdge model, Manager release, and IOS XE Catalyst SD-WAN release against the qualified command reference and the Manager procedure. Review release-specific BGP syntax changes before attaching a template.
2. Preview the generated device configuration. Confirm the local ASN, exact IPv4 unicast scope, existing `LAB-TRANSIT` reference, maximum 500, threshold 80, and restart 10 appear at the intended hierarchy. A preview is a controller-side rendering check, not device evidence.
3. After a controlled deployment, inspect both `show sdwan running-config` and `show running-config` on the device. Confirm the line is present under the correct address family and the group reference resolves as intended; a successful Manager status alone is insufficient.
4. Before enabling, verify the expected route count and acceptable consequences of session shutdown. Monitor threshold/maximum events, BGP session state, and received-prefix counts; separately verify the peer’s Ethernet/L3 path and recovery behavior.

## Sources

- [Cisco IOS XE Catalyst SD-WAN Qualified Command Reference: `neighbor maximum-prefix`](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) documents accepted peer selectors, AF scope, ranges, defaults, restart behavior, example, and 17.2.1v qualification history.
- [Cisco Catalyst SD-WAN Routing Configuration Guide, Release 26.x and Later: Configure BGP](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide/border-gateway-protocol/configure-bgp.html) describes Manager neighbor maximum-prefix policies, including restart, warning-message, and disable-peer options, and documents release-dependent non-VRF address-family CLI changes starting in 17.14.1a.
- [Cisco Catalyst SD-WAN Manager CLI templates for IOS XE devices](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html) documents previewing CLI template changes before deployment.

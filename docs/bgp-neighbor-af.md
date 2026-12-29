# BGP neighbor address-family configuration

The typed BGP model supports address-family activation and optional inbound or
outbound policy attachments inside an IOS XR or NX-OS neighbor address-family
submode. IOS XR neighbor AFs also accept the existing typed `maximum-prefix`
controls. IOS XR process config supports explicit `bgp graceful-restart`.
Address families are limited to IPv4 and IPv6 unicast.

## Native forms

IOS XR uses `route-policy` under the neighbor address-family. The following example attaches both directions.

```text
router bgp 64512
 neighbor 192.0.2.2
  remote-as 64513
  address-family ipv4 unicast
   route-policy EDGE-IN in
   route-policy EDGE-OUT out
   maximum-prefix 3000 90 warning-only
  !
 !
commit
```

NX-OS uses `route-map` in the corresponding submode.

```text
router bgp 64512
 neighbor 192.0.2.3
  remote-as 64513
  address-family ipv4 unicast
   route-map EDGE-IN in
   route-map EDGE-OUT out
```

Cisco documents the IOS XR neighbor and address-family submodes and the
`route-policy NAME in|out` attachment in its [IOS XR BGP neighbor submode
guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-core-bgp-configurations/r-neighbor-submode.html).
The [Nexus 9000 NX-OS BGP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.pdf#page=27)
documents entering neighbor IPv4/IPv6 unicast address-family mode. NX-OS uses
route-map attachments in this mode.

The address-family submode itself records activation. A separate `activate`
command is not accepted here. Neighbor-level `remote-as` is still required by
the typed model. Policy names are references. This feature does not validate the policy body.

## Candidate representation

Each neighbor may have a `neighbor-afi-safi` row keyed by `profile` and `name`.

```json
{
  "profile": "iosxr",
  "name": "ipv4-unicast",
  "config": {
    "activate": true,
    "route-policy-in": "EDGE-IN",
    "route-policy-out": "EDGE-OUT"
  }
}
```

For NX-OS, use `profile: "nxos"` and `route-map-in` / `route-map-out`.
Rows are bound to their native profile because the two platforms use different
policy languages. Translating a row to another profile fails instead of
changing or guessing its policy type. A global BGP address-family peer row for
the same neighbor and family conflicts with this nested representation.

Unsupported nested statements, unsupported address families, wrong policy
keywords, inactive rows, and conflicting assignments remain errors. Existing
IOS, IOS XE, EOS, and global address-family handling retain their prior forms.

## IOS XR Ethernet examples

The [source-linked candidates](../fixtures/research/iosxr.json) prefixed `iosxr-pure-bgp-af-` cover IPv4, IPv6, parallel families and an internal neighbor. The `iosxr-pure-policy-` examples exercise prefix sets, community actions, local preference and inbound or outbound policy attachments. These are configuration fragments. An external BGP neighbor with incomplete directional policies cannot be assumed to exchange routes. Verify both policies, local RIB origination, advertised prefixes and withdrawals in a router lab. See [BGP setup](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-enabling-and-setting-up-bgp/t-enable-bgp-routing.html) and [routing policy attachment](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/applying-and-managing-routing-policies-wrapper/attaching-a-routing-policy.html).

## IOS XR commit boundary

IOS XR BGP candidate changes are not active until committed. Plain `parse()`
rejects a commit line so it cannot disappear during ordinary parse/translate.
Use `parse_xr_session()` and `render_xr_session()` when a source explicitly
contains one trailing plain `commit`; the wrapper retains the exact boundary,
including its line ending. Other transaction commands and multiple commits are
rejected. `bgp graceful-restart` is represented as
`routing.bgp.config.iosxr-graceful-restart: true`; it is process-level, not a
per-neighbor AF knob. Cisco notes that it is negotiated with peers and requires
compatible peer support. Enabling it after sessions are established may require
session resets for the capability to take effect.

Cisco documents the [IOS XR BGP neighbor address-family submode and route-policy
attachment](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-core-bgp-configurations/r-neighbor-submode.html),
the [NCS 5500/540/560 maximum-prefix command and its warning/restart
options](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html),
and the [Cisco 8000 graceful-restart command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/cumulative/command/reference/b-bgp-cr-cisco8000/m-bgp-commands-8k.html).
Graceful restart requires compatible peer behavior and forwarding-state
retention; verify negotiated capability, timers and recovery on the target.

## Scope

This models neighbor activation, one named in/out policy reference per
direction, and the bounded maximum-prefix controls described in
[BGP prefix limits](bgp-prefix-limits.md). See [peer groups and templates](bgp-templates.md)
for the separate inheritance checks. Validate policy bodies and effective
address-family settings on the target platform and release before deployment.

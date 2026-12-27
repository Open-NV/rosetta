# BGP neighbor address-family configuration

The typed BGP model supports address-family activation and optional inbound or
outbound policy attachments inside an IOS XR or NX-OS neighbor address-family
submode. It accepts only IPv4 and IPv6 unicast.

## Native forms

IOS XR uses `route-policy` under the neighbor address-family. The following example attaches both directions.

```text
router bgp 64512
 neighbor 192.0.2.2
  remote-as 64513
  address-family ipv4 unicast
   route-policy EDGE-IN in
   route-policy EDGE-OUT out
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

## Scope

This models only neighbor activation and one named in/out policy reference per
direction. It does not model neighbor inheritance, peer-groups, policy bodies,
additional BGP neighbor AF controls, or device-specific release differences.
Validate the rendered candidate on the target platform and release before
deployment.

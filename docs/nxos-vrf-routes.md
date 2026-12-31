# NX-OS static routes in a VRF

## Named routing tables

Rosetta reads and writes plain IPv4 and IPv6 gateway routes inside a named VRF. Keep the declaration with the routes.

```text
vrf context VrfRED
 ip route 203.0.113.0/24 198.51.100.10
 ipv6 route 2001:db8:99::/64 2001:db8:3::2
```

The [Nexus 9000 10.7(x) guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_static_routing.pdf#page=7) describes these commands. The [OpenConfig example](static-routes.md) keeps the named and global routes separate. Preferences, tracking, route names, exit interfaces and lookups in another VRF remain outside this mapping.

## Built-in management table

The native model uses `routing.vrf-static-route` with the NX-OS profile to identify the built-in management table. This form supports IPv4 gateways only.

```text
vrf context management
 ip route 0.0.0.0/0 192.0.2.1
```

The management VRF exists on NX-OS, so a route reference can resolve without a separate declaration. Rosetta rejects cross-platform conversion of these management routes.

Cisco's Nexus 9000 NX-OS 10.5(x) Label Switching Configuration Guide includes
this route form in a `vrf context management` configuration example. The same
guide shows `interface mgmt0` with `vrf member management`, supporting the
relationship between the management interface and this route context. See
[Cisco NX-OS 10.5(x) configuration example](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-105x.pdf#page=160).

This is syntax projection and closed-world reference validation. It does not
verify gateway reachability, hardware behavior, or a target device's installed
NX-OS release.

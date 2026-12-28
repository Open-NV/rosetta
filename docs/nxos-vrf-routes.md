# NX-OS management VRF static routes

The typed route model reuses `routing.vrf-static-route`. For an NX-OS
candidate, it accepts IPv4 routes only in the built-in `management` VRF and
renders them beneath `vrf context management`:

```text
vrf context management
 ip route 0.0.0.0/0 192.0.2.1
```

The `management` VRF is intrinsic to NX-OS. A fragment does not need to model
its declaration separately for a route reference to resolve. This support does
not model IPv6 management routes, route preferences, tracking, names, or
interface-qualified next hops. Other VRF contexts and cross-profile rendering
are rejected so the route is not silently changed into a different platform's
VRF behavior.

Cisco's Nexus 9000 NX-OS 10.5(x) Label Switching Configuration Guide includes
this route form in a `vrf context management` configuration example. The same
guide shows `interface mgmt0` with `vrf member management`, supporting the
relationship between the management interface and this route context. See
[Cisco NX-OS 10.5(x) configuration example](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-105x.pdf#page=160).

This is syntax projection and closed-world reference validation. It does not
verify gateway reachability, hardware behavior, or a target device's installed
NX-OS release.

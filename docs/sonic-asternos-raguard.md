# AsterNOS Routing & Gateway IPv6 RA Guard

This adapter covers the documented IPv6 Router Advertisement Guard CLI in
AsterNOS **Routing & Gateway**, the AsterNOS-VPP software routing and virtual
gateway line. It is separate from the AsterNOS Enterprise v6 switch model and
from community SONiC CONFIG_DB. The Routing & Gateway documentation calls out
SONiC and VPP gateway hardware including ET2508-4S4M8, ET2700-2P2S,
ET3608-2P2S, and ET3616-4P4S. The AsterNOS-VPP V6.1R0101P02 release notes
list RA Guard protection and name ET2508-4S4M8, ET3608-2P2S, ET3616-4P4S, and
an x86 VM image. The command reference itself does not pin an exact build or
claim that every listed platform supports every feature.

The typed subset models these documented rules under a VLAN and one of the
documented `user`, `router`, or `hybrid` interface roles.

- RA source IPv6 address (`src-ip`) and source MAC address (`src-mac`)
- Hop limit high and low values, each from 0 through 255
- Managed and Other configuration flag values (`on` or `off`)
- IPv6 advertised prefix matches
- Maximum router preference (`low`, `medium`, or `high`)

The guide says a user role discards RAs, a router role forwards them, and a
hybrid role uses its RA Guard policy. Hybrid policies require all configured
rules to match for an RA to be forwarded. A hybrid role with no rules drops
all RAs. The guide also says an interface with no configured role forwards
RAs. This adapter requires an explicit role in each modeled interface entry
and a non-empty rule set in each modeled VLAN entry, so it cannot express an
unconfigured-role or intentionally empty-policy state.

This example assigns the hybrid role and supplies three policy conditions.

```text
vlan 100
 raguard policy src-ip fe80::1a17:25ff:fe37:6722
 raguard policy hop-limit-high 255
 raguard policy router-pref-max medium
interface ethernet 2
 raguard role hybrid
```

VLAN membership that connects a policy to an interface is outside this
adapter. Configure and verify that relationship separately. The reference
shows `raguard policy prefix A::B/M` in its command synopsis, but its worked
example omits the required prefix argument. This model accepts only explicit,
valid IPv6 prefixes. This snapshot model rejects the documented
`no raguard ...` edit commands. It does not
interpret policy evaluation, generate or inspect packets, or claim tested
hardware behavior.

Check `show raguard policy` and `show raguard role` on the exact target. Then
verify RA forwarding and drops per VLAN, role, and policy rule using controlled
traffic. Do not read RA Guard support as proof of DHCPv6 guard, ND inspection,
IP source guard, SAVI, or a complete IPv6 first-hop-security suite.

## Sources

- [AsterNOS IPv6 RA Guard command reference](https://docs.asternos.com/routing/command-line-reference/security/ipv6-ra-guard-configuration/)
- [AsterNOS Routing & Gateway product line](https://docs.asternos.com/routing/)
- [AsterNOS Routing & Gateway applicable hardware](https://docs.asternos.com/routing/command-line-reference/applicable-hardware-models/)
- [AsterNOS-VPP V6.1R0101P02 release notes](https://cloudswit.ch/sonic-software-updates/asternos-vpp-v61-r0101p02/)

## Offline replay

Save the example as `switch.cfg` and run these commands with Rosetta installed.

```sh
rosetta parse-asternos-raguard switch.cfg > switch.json
rosetta translate-asternos-raguard switch.json > rendered.cfg
```

# VyOS BGP VPN route policy

This typed extension models the BGP VPN SAFI controls within one named VyOS
VRF and address family. It retains IPv4-unicast and IPv6-unicast families,
`import vpn` and `export vpn`, route distinguishers, import and export route
targets, the `both` route-target form, and the VPN export label selector.

The official VyOS VRF reference documents L3VPN support for IPv4 and IPv6 and
places these settings under `set vrf name ... protocols bgp address-family ...`.
Exported routes require an RD and at least one export RT. Import and export
route-target values may be a space-separated list. The `auto` export label
requests an automatically assigned label. Label distribution, MPLS transport,
the default-instance VPN SAFI peers, VRF creation, interface membership,
customer BGP, and route origination remain separate configuration concerns.

The supported command forms are documented in the [VyOS VRF reference](https://docs.vyos.io/en/rolling/configuration/vrf/)
and illustrated by the [VyOS L3VPN hub-and-spoke guide](https://docs.vyos.io/en/rolling/configexamples/l3vpn-hub-and-spoke.html).
The reference explicitly lists both `ipv4-unicast` and `ipv6-unicast` for RD,
route-target, label, and VPN import/export settings. Deployments need a
compatible VyOS release with the required FRR BGP L3VPN support and an MPLS or
other documented label transport design.

## Typed projection

`vpn-family` is keyed by `vrf` and `family`. Each route-target leaf-list keeps
the configured order. A `route-target vpn both` statement populates the import
and export lists with the same values. Rendering emits the two explicit forms,
which preserve the modeled import/export behavior.

The renderer emits commands under the VRF BGP address-family subtree. VRF
creation, routing-table assignment, peers, and prefix origination remain in
their corresponding typed areas.

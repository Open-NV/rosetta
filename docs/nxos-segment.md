# Nexus segment routing typed coverage

The `nxos-segment` profile covers selected Nexus 9000 commands including MPLS SRGB, SRv6 locator prefixes, a PCC source and PCE addresses, explicit SRTE policy segment stacks, dynamic PCEP on-demand color entries, and a narrow BGP Link-State peer address-family form. It rejects unknown child commands. Policy segment-list names are retained independently of policy names. Segments are literal MPLS label values with contiguous indices. Only one dynamic PCEP preference is modeled per on-demand color. The endpoint substitution form, dynamic path constraints, affinity/disjoint features, and route steering are outside this model.

## Cisco references

- [Nexus 9000 NX-OS Label Switching Configuration Guide 10.7(x), segment routing configurations](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/segment-routing-configuration/segment-routing-configurations.html) documents SR-MPLS, SRGB range `16000..471804`, and MPLS interface forwarding.
- [Nexus 9000 NX-OS Label Switching Configuration Guide 10.7(x), SRTE](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/ospf-segment-routing-configuration/segment-routing-for-traffic-engineering-configurations.html) documents PCC/PCE and explicit/dynamic policies, and release/platform restrictions.
- [Nexus 9000 NX-OS Label Switching Configuration Guide 10.7(x), BGP Link-State address family](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/segment-routing-with-bgp-egress-peer-engineering/configure-the-bgp-link-state-address-family.html) documents the controller-facing link-state AF.
- [Nexus 9000 NX-OS SRv6 Configuration Guide 10.5(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/srv6/cisco-nexus-9000-series-nx-os-srv6-configuration-guide-105x.pdf) documents locator setup and the limited supported platforms.

## Review before deployment

The profile targets Nexus 9000. For Nexus 7000, qualify the platform independently. The SRv6 guide describes platform restrictions and incompatible MPLS SR-TE combinations. Rosetta rejects a locator alongside the modeled SR-MPLS enable, label block and MPLS TE/PCC settings. Check the complete device configuration, software train and hardware. Confirm that labels are available, that PCEs are reachable and that forwarding follows the intended path. The examples have only offline coverage.

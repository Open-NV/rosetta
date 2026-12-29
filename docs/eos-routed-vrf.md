# EOS routed VRF and VPNv4 configuration

The [fixed campaign plan](../lab/eos/campaign/routed-vrf-v1.json) covers two configuration cases on the same isolated cEOSarm-lab 4.35.8M guest. The routed Ethernet case assigns IPv4 and IPv6 addresses to Ethernet1 in `ROSETTA-L3VPN-LAB`. The BGP/MPLS case creates `ROSETTA-L3VPN`, enables VRF routing and MPLS, and configures RD `192.0.2.33:33` with matching VPN-IPv4 import and export route targets `64512:33`.

EOS documents VRF, RD and route-target configuration as components of BGP/MPLS L3 VPNs. Its deployment procedure also depends on MPLS core and BGP peer setup for route exchange. This campaign checks the syntax and retained configuration lines only. It does not configure peers, customer routes, labels or a transport path. See the [Arista EOS BGP/MPLS L3 VPN guide](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn).

## Captured trial

[Trial 1](../fixtures/captures/eos/routed-vrf/trial-1.json) reports `passed` for both cases. Every recorded command, including the final `end`, was accepted on its first attempt. The capture has no missing lines, and each readback contains exactly the lines in its plan (the device returned them in a different order).

- The routed Ethernet case retained `ip routing`, the VRF instance and VRF routing enablement, plus the Ethernet1 routed mode, VRF assignment, and the configured IPv4 and IPv6 addresses.
- The BGP/MPLS case retained `ip routing`, `mpls ip`, the VRF instance and VRF routing enablement, and the BGP VRF with its RD and both VPN-IPv4 route targets.

The replay test checks the capture against the manifest, verifies all command and case statuses, and exercises rejected mutations for a missing or changed readback line, a rejected command, and a false case status. This is configuration retention evidence from an isolated guest. It does not establish reachability, VPN route exchange, forwarding, or VRF isolation.

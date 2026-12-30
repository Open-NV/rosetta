# Layer 2 DHCP protection subset

This module models a deliberately small persistent CLI subset for autonomous Cisco IOS, IOS XE, NX-OS, and Arista EOS. It covers DHCP snooping enablement and VLAN scope, supported interface trust/rate settings, DAI VLAN scope and interface trust/rate settings, and IPv4 IP source guard.

The candidate is profile-bound. Translation to another profile fails. VLAN lists accept comma-separated VLAN IDs and ranges, expand to sorted IDs in the typed model, and reject overlaps, malformed ranges, VLAN 0, and values above 4094.

## Modeled dependencies

- DHCP VLAN selection requires global DHCP snooping.
- The [static client protection guide](static-source-protection.md) covers ARP inspection with Catalyst ARP ACLs, static IPv4 bindings and guarded trunks. Unmatched clients on a static ARP filter encounter an implicit deny. Without the static modifier, this model requires DHCP snooping for fallback.
- IP source guard requires an untrusted switchport and a defined source of bindings for its protected VLANs. Confirm TCAM capacity, actual client learning and restart behavior on the target.
- EOS snooping needs Option 82 in this model. In relay mode confirm the relay path. Bridging mode can operate without a relay and replaces the plain snooping line on the tested release.
- NX-OS requires the explicit `feature dhcp` system feature whenever DHCP snooping, DAI, or snooping-backed source guard is present. NX-OS source guard uses `ip verify source dhcp-snooping-vlan`.
- An accepted rate needs separate SKU and operational checks.

The parser rejects interface source guard when the interface is absent from the typed interface inventory or is routed. A partial DAI or source guard example needs its documented configuration context.

## Interface boundaries

Apply each port setting to an explicit standalone Ethernet switchport, with
one additional scope for NX-OS DHCP snooping trust. The
[Nexus 9000 10.7(x) DHCP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html)
also permits trust on a Layer 2 port-channel. The model accepts
`interface port-channel 12` and `interface port-channel12` with
`switchport` and `ip dhcp snooping trust` on the logical interface.
It rejects trust on a physical member and excludes source guard and ARP
inspection from this aggregate scope. VLAN admission, LACP negotiation
and the upstream DHCP server path still need independent checks.

For a hardware trial, start with the trusted port-channel and untrusted
access client in VLAN 120. Record `show ip dhcp snooping binding` and
`show ip dhcp snooping statistics` before and after lease allocation.
Check that the server reply on the aggregate creates the intended binding,
a server reply on the untrusted client port is dropped and a lease release
removes the binding. Repeat after a member failure. For vPC, also compare
binding synchronization on both peers. The stored cases exercise CLI translation. The EOS lab also measured static
binding readback and withdrawal. Client enforcement remains unverified.

The guard path requires an untrusted access port with an explicit VLAN or
a trunk with an explicit allowed list. A trusted uplink and a guarded client use separate
ports. Inherited switchport defaults and port-channel members are excluded.
DAI port options require a nonempty inspection VLAN set. The model permits
DHCP interface trust on IOS, autonomous XE and NX-OS. DHCP rates are limited
to IOS and autonomous XE. DAI rates are supported on those two and EOS.
Rate values of 1–2048 and bursts of 1–15 are conservative model limits.
Changing a complete protection policy by partial merge is refused.

Each mixed example in the research corpus is a configuration fragment.
Check the physical trunk, actual server and relay path, Option 82 handling,
binding acquisition, reload recovery and static endpoints before deploying.
A complete intended scope can still isolate clients if those assumptions fail.

## Vendor references

- [Nexus 9000 DAI configuration](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dai.html) covers VLAN enablement and trusted interfaces.
- [Catalyst 2960 binding filters](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_1_e/configuration/guide/2960_scg/swdhcp82.html) and the [Catalyst 9500 security command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/command_reference/b_1717_9500_cr/security_commands.html) document source guard variants.


- Cisco IOS XE Catalyst 9500 17.17 DHCP snooping, VLANs, interface trust, and binding database: [Configuring DHCP](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/ip/b_1717_ip_9500_cg/configuring_dhcp.html).
- Cisco IOS XE Catalyst 9500 17.17 DAI, including snooping binding dependency and interface trust/rate controls: [Configuring Dynamic ARP Inspection](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/sec/b_1717_sec_9500_cg/configuring_dynamic_arp_inspection.html).
- Cisco Nexus 9000 NX-OS 10.7 DHCP snooping and trusted interfaces: [Configuring DHCP](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html).
- Cisco Nexus 9000 NX-OS 10.7 source guard syntax and prerequisites: [Configuring IPSG](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ipsg.html).
- Arista EOS 4.37 IPv4 DHCP snooping, DAI, and IPSG: [IPv4](https://www.arista.com/en/um-eos/eos-ipv4).
- Cisco IOS 15.2(2)E Catalyst 2960-XR DHCP trust, snooping limits, and VLAN range example: [Configuring DHCP](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15-2_2_e/consolidated_guide/configuration_guide/b_1522e_consolidated_2960xr_cg/b_1522e_consolidated_2960xr_cg_chapter_0101001.pdf#page=15).

These references establish CLI forms and documented dependencies only. The offline parser and tests make no device acceptance, data-plane, security efficacy, or hardware-support claims. IOS XR, managed IOS XE SD-WAN, SONiC, and VyOS are excluded because this subset has no sufficiently grounded matching representation in the existing fixture/profile model.

## Trust and binding checks

The IOS, autonomous IOS XE and NX-OS examples for trusted trunks and
source-guarded access ports include explicit VLAN definitions. Removing a
protected VLAN produces an unresolved reference. A trusted port requires a
review of the actual server or relay path regardless of the switchport mode.
The trusted state is never inferred from trunk mode. For source guard,
verify that the expected endpoints have valid DHCP or static bindings and
that the bindings survive the intended restart sequence. These checks remain
open after a successful configuration comparison.

For an explicitly trusted port the offline check looks for overlap between
its access VLAN or allowed trunk list and the applicable DHCP or DAI scope.
For guarded Cisco clients it also checks for a modeled DHCP-trusted path
carrying the client VLAN. DAI trust alone does not satisfy this check.
The EOS subset models Option 82 and explicit trunk VLANs. It cannot establish
DHCP trust. A complete configuration can pass the offline checks while the
server remains unreachable or a client lacks a live binding.

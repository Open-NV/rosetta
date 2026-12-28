# IPv6 first-hop security subset

This typed subset represents Cisco IPv6 Router Advertisement Guard policy
objects and interface attachments on IOS, IOS XE, and NX-OS. It also
represents EOS per-interface IPv6 address locking. The model preserves policy
role, policy reference, target Ethernet interface, and the explicit IPv6
address-locking family.

The Cisco form accepts one `device-role host` or `device-role router` child
under each named `ipv6 nd raguard policy`, plus one named
`ipv6 nd raguard attach-policy` per Ethernet interface. It rejects incomplete
policy objects, unsupported roles, duplicate settings, and attachment
references to undeclared policy objects. Interface existence is a closed-world
check available through `check_references`. Test packet handling on the intended switch hardware.

NX-OS also accepts the [documented monitor and switch roles](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-92x.pdf#page=392). The vendor describes distinct handling of router solicitation, advertisement and redirect messages for each role.

EOS is limited to the documented interface form `address locking` followed by
`address-family ipv6`. EOS address locking has DHCP and Layer 3 reachability
prerequisites and is platform/release dependent. The model does not represent
those prerequisites, VLAN-scoped locking, DHCP operation, address deny lists,
or runtime address authorization. Review those prerequisites separately.

VyOS `service router-advert ... default-lifetime 0` changes the router
lifetime advertised to hosts. It does not filter received advertisements or
validate source addresses, so it is intentionally not represented as a
first-hop security control here. IOS XE SISF device tracking is retained only
for the exact named-policy stub `device-tracking policy NAME`, without policy
attributes or attachment. That form records a declaration and does not enable
tracking on an interface. DHCPv6 Guard, ND inspection, source guard, prefix
guard, and configured SISF policy attributes are outside this subset because
they have distinct policies, attachment scopes, and dependencies that should
not be collapsed into RA Guard.

## References

- [Cisco IOS IPv6 command reference: RA Guard](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_07.html) documents policy definition and interface attachment.
- [Cisco IOS XE 17.17 Catalyst 9500 IPv6 RA Guard configuration](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/ip/b_1717_ip_9500_cg.pdf#page=31) documents policy role and attachment procedure for that Catalyst release.
- [Cisco IOS XE 17.17 Catalyst 9300 IPv6 first-hop security guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-17/configuration_guide/sec/b_1717_sec_9300_cg/configuring_ipv6_first_hop_security.html) describes RA Guard and the separate SISF/device-tracking feature family.
- [Cisco IOS XE 17.14 Catalyst 9300 SISF device tracking guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-14/configuration_guide/sec/b_1714_sec_9300_cg/configuring_sisf_based_device_tracking.html) documents named device-tracking policy configuration and separate attachment to an interface or VLAN.
- [Cisco Nexus 9000 NX-OS 10.7 IPv6 first-hop security guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ipv6-first-hop-security.html) documents RA Guard policy, interface attachment, and the host/router/monitor/switch roles. Model support still depends on the specific Nexus platform and release.
- [Arista EOS 4.37 IP Address Locking](https://www.arista.com/en/um-eos/eos-ip-address-locking) documents interface `address locking` and IPv6 address-family syntax, with DHCP/Layer 3 requirements.

Passing parsing and rendering tests proves only that the native fragment maps
to this model and back. It does not verify hardware support, policy
effectiveness, DHCP prerequisites, or packet filtering.

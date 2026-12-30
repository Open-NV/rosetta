# Ethernet MAC ACLs

`mac_acl.py` models ordered Ethernet MAC access control lists for IOS, autonomous IOS XE, NX-OS, EOS, and IOS XR. The projection keeps the source profile in the typed data and rejects rendering with another profile. ACL rules retain their source order through the `mac-rule` list, which is user ordered in the packaged schema. The synthetic examples use synthetic MAC addresses.

The supported match subset is `any` and, on IOS, IOS XE, and IOS XR, `host` with a dotted MAC address. IOS and IOS XE use `mac access-list extended NAME` and unnumbered ACEs. NX-OS and EOS use `mac access-list NAME`. This subset requires sequence numbers for EOS and supports explicit sequence numbers on NX-OS. IOS XR uses the Layer 2 `ethernet-services access-list NAME` dialect with numbered entries and an optional EtherType. MAC masks, EtherType or protocol matches outside the XR subset, logging, counters, time ranges, and other vendor-specific ACE options are rejected.

Optional bindings are modeled separately from ACL definitions so the caller can place a binding in an existing interface stanza. Ingress bindings are available for all five profiles. IOS, IOS XE, and EOS use `mac access-group NAME in`. NX-OS uses `mac port access-group NAME in`. IOS XR uses `ethernet-services access-group NAME ingress` and also accepts `egress` on explicitly declared Layer 2 main ports and bundles. Binding validation requires a defined ACL and at most one binding per interface and direction. Verify [Cisco 8000 egress support](ipv6-first-hop-security.md#ios-xr-filters-on-bridged-ethernet-ports) by processor and release. Hardware availability and interface support remain platform and release dependent.

## Vendor references

- [Catalyst 2960 MAC ACL configuration](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/configuration/guide/scg2960/swacl.html) documents classic IOS extended MAC ACLs and interface application.
- [Catalyst 9500 17.17 security command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/command_reference/b_1717_9500_cr/security_commands.html) documents IOS XE MAC ACL commands.
- [Nexus 9000 NX-OS 10.7 MAC ACL guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-mac-acls.html) documents NX-OS MAC ACLs and ingress port binding.
- [Arista EOS ACLs and route maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) documents EOS MAC ACL definitions, sequence numbers, and interface application. The typed subset uses explicit sequence values and ingress application.
- [Cisco 8000 IOS XR Layer 2 ACL guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html) documents `ethernet-services access-list` and `ethernet-services access-group` syntax for the covered platform and release.

## IOS XR assumptions

The [IOS XR cases](../fixtures/research/iosxr.json) retain the original generic
`iosxr-mac-acl-interface` example as a negative parser test. The Cisco 8000
guide shows `ethernet-services`, two host addresses and four hexadecimal
digits for an optional EtherType. The two replacement cases exercise a
filtered permit and an ingress binding. The binding assumes an existing
Layer 2 port. Neither the forwarding behavior nor the port prerequisites
have been verified on hardware.

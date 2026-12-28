# Managed IOS XE TrustSec

This projection uses a separate `iosxe_sdwan` profile for commands qualified in the Cisco IOS XE Catalyst SD-WAN Qualified Command Reference Guide. It does not extend the autonomous `iosxe` monitor projection or the classic IOS and NX-OS manual SGT policy projection.

The qualified guide marks `cts manual` for vManage CLI templates starting in IOS XE Catalyst SD-WAN 17.3.1a. The existing native-only example places it under `interface GigabitEthernet0/1/2`. The model records that interface as manually enabled without implying a tag, identity, policy, authorization outcome, or encryption.

The same guide marks `cts sgt` and `cts role-based sgt-map` qualified starting in 17.5.1a. `cts sgt` assigns an SGT to packets sent from the device. `cts role-based sgt-map` maps a source IPv4 host address to an SGT. The implementation accepts only the documented host form, such as `cts role-based sgt-map 10.10.1.1 sgt 77`. It does not infer support for subnet, VRF, VLAN, IPv6, or interface mappings from the broader IOS command reference.

Each control is represented independently. Duplicate manual interface declarations, device SGT assignments, or host IP bindings fail closed. Rebinding one host address to multiple SGTs is rejected. SGT values follow the ranges in the managed guide. A device SGT is 1 through 65533. The role-based map follows its documented 0 through 65535 range.

These controls are declarative configuration only. An assigned tag or static mapping does not establish identity, authentication, enforcement, or successful data-plane tagging. Deployment through vManage and interaction with other TrustSec sources require review. Credentials, SXP keys, and authentication material are outside this projection.

## Cisco references

- [Cisco IOS XE Catalyst SD-WAN Qualified Command Reference Guide, Cisco TrustSec](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cisco-trustsec.html)
- [Cisco IOS Security Command Reference, `cts role-based sgt-map`](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/security/a1/sec-a1-cr-book/sec-a1-cr-book_chapter_0111.html)

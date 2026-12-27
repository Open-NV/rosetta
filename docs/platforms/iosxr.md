# Cisco IOS XR

## Scope and release boundaries

IOS XR examples use IOS XR 7.x-style hierarchical configuration and route-policy language. XR across ASR 9000, NCS, 8000 and virtual images has platform and release-specific feature and hardware differences.

## Lab constraints

IOS XRv 9000 can exercise substantial XR routing and control-plane CLI. Physical forwarding hardware behavior, line cards, scale, optics and platform-specific features need a corresponding physical platform. Check the image and platform release notes. XRv platform feature support must be checked separately for MACsec and other hardware-bound encryption.

## Documented syntax variations

XR configuration is candidate-based. Enter `configure`, make hierarchical edits, then `commit` or `end` and confirm. Router policy uses `route-policy`, `prefix-set`, `if/then/else`, and explicit `pass/drop`. Hardware interface names include rack/slot/module/port forms. XRv naming varies by image.

## Cisco source references

- [IOS XR 7.7 BGP guide and route-policy](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-bgp-cg-77x-ncs540/bgp-overview.html)
- [IOS XR 7.4 routing policy guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/74x/b-routing-cg-ncs5500-74x.pdf#page=177)
- [IOS XRv 9000 feature/platform overview](https://www.cisco.com/c/en/us/products/collateral/routers/ios-xrv-9000-router/datasheet-c78-734034.html)
- [IOS XRv 9000 installation/configuration guide](https://www.cisco.com/c/en/us/td/docs/routers/virtual-routers/configuration/guide/b-xrv9k-cg/b-xrv9k-cg_chapter_01010.html)


## Additional Cisco references

- [IOS XR NCS 540 OSPF configuration guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/77x/b-routing-cg-77x-ncs540/implementing-ospf.html)
- [IOS XR NCS 5500 ACL configuration guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/710x/b-ip-addresses-cg-ncs5500-710x/implementing-access-lists-and-prefix-lists.html)
- [IOS XR 7.10 NCS 5500 telemetry](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html)
- [Cisco 8000 IOS XR MACsec guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=58)
- [IOS XR NCS 5500 BFD guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/710x/configuration/guide/b-routing-cg-ncs5500-710x/configure-bfd.html)
- [IOS XR NCS 5500 IS-IS guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/710x/configuration/guide/b-routing-cg-ncs5500-710x/configure-isis.html)

## Fixture coverage

The matching `fixtures/research/iosxr.json` file contains 30 original, synthetic CLI fragments. Values use documentation/example ranges, key and community fields use explicit lab placeholders. Every record states its scope and dependencies.

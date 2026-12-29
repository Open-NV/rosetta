# IOS XE ASR1000 EVPN DCI stitching route targets

This projection covers the VRF address-family route-target form documented for autonomous IOS XE on ASR1000. The [regression examples](../fixtures/research/iosxe.json) vary the import and export directions, ordering and equality of the two target sets. This example uses a private ASN.

```text
vrf definition DC-BLUE
 rd 64512:300
 address-family ipv4
  route-target both 64512:300 stitching
 exit-address-family
```

Cisco also documents normal route targets alongside stitching route targets in the EVPN interconnect with MPLS VPN PE example. A normal RT is imported/exported through the VRF's VPN route-target list. A stitching RT is associated with EVPN processing and used when routes are exchanged between the EVPN and VPNv4 sides. The values can be equal, as in the published example, or distinct. This projection keeps those roles separate even when the string values match.

Supported native commands are `route-target import VALUE stitching`, `route-target export VALUE stitching`, and `route-target both VALUE stitching` under `address-family ipv4`. Ordinary `route-target import|export|both VALUE` commands remain in their existing representation. Ordinary and stitching commands may appear in either order and may contain multiple values. The typed representation groups each role and direction, so translation normalizes output order while retaining route-target semantics.

The typed model tags the stanza with `iosxe-evpn-dci-stitching: true`. That marker prevents the IOS XE DCI form from being confused with existing IOS XR stitching. The parser accepts this grammar only for the `iosxe` profile. IOS, IOS XE SD-WAN, IOS XR, NX-OS, and EOS retain their existing behavior. This source supports IPv4 only for this DCI example, so the new stitching projection rejects IPv6.

The implementation is an offline syntax projection. It does not prove an ASR1000 hardware/software combination, BGP neighbor setup, EVPN route exchange, route policy safety, or production DCI behavior. Device diagnosis emits `iosxe-asr1000-evpn-dci-stitching-platform-and-route-exchange-review-required` for platform and route-exchange review.

## Sources

- Cisco, [Application Services Configuration Guide, Cisco IOS XE 17.x, EVPN VXLAN L3](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m-evpn-vxlan-l3.html), EVPN DCI example and ASR1000 EVPN/MPLS VPN interconnect examples.
- Cisco, [Carrier Ethernet Configuration Guide, IOS XE 16.7.x, EVPN VXLAN L3](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cether/configuration/xe-16-7/ce-xe-16-7-book/evpn-vxlan-l3.html), earlier ASR1000 route-target stitching context and stated IPv4 interconnect limitation for that release.

The 16.7 source is historical and is not used to impose a current release-wide IPv4 limitation. The implementation's IPv4 restriction follows the IOS XE 17.x ASR1000 DCI stanza modeled here.

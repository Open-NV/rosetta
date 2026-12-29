# IOS XE SRv6 locator scope

Cisco documents global SRv6 locator configuration beginning in IOS XE 17.12.1a. The guide lists Catalyst 8000V, Catalyst 8200/8300/8500, and specified ASR 1000 platforms. The guide also says IOS XE uses the `usid-f3216` locator format and supports up to 10 uSID locators. See the [Cisco IOS XE 17 Segment Routing Configuration Guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-17/segrt-xe-17-book/m_srv6.html).

This projection models only global locator names, `usid-f3216`, and distinct canonical non-multicast IPv6 /48 prefixes. This length follows the documented examples and limits the current typed subset. It does not claim that every IOS XE device or release supports SRv6. Confirm platform, release, feature support, hardware capability, and required protocols against the device before deployment. The guide documents IS-IS as the supported IGP for SRv6 locator advertisement in its feature table.

The original example omitted both the `locators` parent and the locator format. Rosetta retains that example as a negative case. The following example follows the documented hierarchy.

```text
segment-routing srv6
 locators
  locator LAB-LOCATOR
   format usid-f3216
   prefix 2001:db8:120::/48
```

The parser rejects other locator formats, omitted format, malformed or duplicate locator fields, and unmodeled commands inside this global SRv6 context. Optional encapsulation parameters, static SIDs, IS-IS/BGP wiring, and operational state remain outside this projection.

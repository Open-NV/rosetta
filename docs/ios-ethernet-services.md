# IOS Ethernet service instances and EVC names

`ethernet-services` models a profile-bound Ethernet service instance on
classic IOS and autonomous IOS XE. The typed service instance key is local to
its interface. It can match one outer dot1q VLAN and an optional inner
`second-dot1q` VLAN, bind to a numeric bridge domain, and optionally apply the
reviewed symmetric two-tag rewrite forms. This is a narrow EFP subset. It does
not infer a service instance from a subinterface or switchport.

The target IOS 15S QinQ fixture uses `service instance 25 ethernet` followed by
`encapsulation dot1q 125 second-dot1q 25`. Cisco's [IOS 15S MPLS L2 VPN guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/15-s/mp-l2-vpns-15-s-book/mp-vpls.pdf) documents that service instance and QinQ encapsulation form. Cisco's [IOS XE 17 ASR 920 EVC guide](https://www.cisco.com/c/en/us/td/docs/routers/asr920/configuration/guide/ce/17-1-1/b-ce-xe-17-1-asr920/b-ce-xe-17-1-asr920_chapter_010.html) documents the corresponding EFP `bridge-domain` attachment and symmetric tag rewrite behavior. Verify platform, release, service-instance scale and bridge-domain support on the target device.

The managed IOS XE `ethernet evc NAME` definition reuses the existing
`ethernet-oam/cfm-evc` name registry. This avoids a second EVC namespace. The
EVC may be declared without CFM domains, and CFM services can continue to refer
to it. Cisco lists `ethernet evc` as qualified for SD-WAN Manager CLI templates
in [the IOS XE Catalyst SD-WAN qualified CFM command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cfm-commands.html).

The Ethernet service-instance adapter supports IOS and autonomous IOS XE only.
The separately managed SD-WAN service-instance bridge model remains the owner
of cEdge overlay bridge membership. This adapter does not model xconnect,
policing, broad encapsulation match sets, bridge-domain routing interfaces, or
arbitrary rewrite operations.

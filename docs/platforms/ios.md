# Cisco IOS (classic)

## Scope and release boundaries

Classic IOS spans multiple 15M&T releases. Examples use broadly established IOS 15M&T CLI forms. Verify the exact image, feature set, interface naming and command availability against the target hardware and release.

## Lab constraints

IOSv supports basic routed CLI configuration for features present in its image. Catalyst switching ASIC behavior needs a matching switch platform. VLAN/SVI, EtherChannel, full QoS, crypto/MACsec and other hardware-dependent behavior need a supported physical platform or specifically qualified virtual image. Check Cisco Feature Navigator and the platform release notes.

## Documented syntax variations

Classic IOS commonly uses `router bgp ASN` with IPv4 unicast implicit in older syntax. Later releases support explicit address-family configuration. IOS XE shares much of the CLI and follows separate release documentation. Interface names and feature support vary by model.

## Cisco source references

- [BGP and route-map guide (IOS 15M&T)](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-mt/irg-15-mt-book/irg-basic-net.html)
- [BGP route policy example](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-mt/irg-15-mt-book/irg-bgp4.html)
- [IOS XE LAN/WAN guide (syntax reference)](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan.pdf)


## Additional Cisco references

- [Flexible NetFlow guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/fnetflow/configuration/xe-16-12/fnf-xe-17-book.pdf#page=68)
- [Catalyst 9300 endpoint admission control](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112)

## Fixture coverage

The matching `fixtures/research/ios.json` file contains 30 original, synthetic CLI fragments. Values use documentation/example ranges, key and community fields use explicit lab placeholders. Every record states its scope and dependencies.

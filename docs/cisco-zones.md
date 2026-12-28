# Cisco zone-based firewall configuration

Use the [classic IOS](../fixtures/research/ios.json),
[autonomous XE](../fixtures/research/iosxe.json) and
[managed XE](../fixtures/research/iosxe_sdwan.json) research cases with
the matching profile. No example is a deployment policy. Introducing a
zone can interrupt transit traffic or management access.

## Routed Ethernet and 802.1Q

The IOS and autonomous XE projections preserve named zones, protocol
matches, ordered inspection rules, explicit default actions, directional
zone pairs and interface membership. The tagged example
`iosxe-zbf-tagged-membership` uses two routed Ethernet subinterfaces.
Zone declarations precede membership in rendered output. Confirm the
management path, routing, zone pairs for both directions, session state
and the action for unmatched traffic before applying any change.

Each member belongs to one named zone. Members of a zone must use the
same VRF within this profile. An absent zone definition stays visible
during reference checking. A zone pair may reference the built-in
`self` endpoint for traffic to or from the device. That endpoint cannot
be assigned to a port. The projection excludes bridged inspection,
user authentication and application parameters.

- The [IOS 15.1S guide](https://www.cisco.com/en/US/docs/ios-xml/ios/sec_data_zbf/configuration/15-1s/sec-zone-pol-fw.html) and
  [XE 17 guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-zone-pol-fw-xe.html) describe inspection classes,
  policy actions and zone pairs. Within this model a supplied
  `class-default` must be the final rule and use pass or drop.
- The [Fuji 16.9 application-aware example](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_zbf/configuration/xe-16-9/sec-data-zbf-xe-16-9-book/sec-data-zbf-xe-16-9-book_chapter_0100100.html)
  demonstrates an HTTPS match. Check the image and protocol classifier
  before relying on it. HTTPS classification establishes no payload
  visibility. Rosetta excludes that application-aware form on a self-zone
  pair and declines generic GTP matches pending version-specific coverage.
  The [base guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_zbf/configuration/xe-16-9/sec-data-zbf-xe-16-9-book/sec-zone-pol-fw.html)
  describes interface binding and router-directed traffic.
- The [Cisco design guide](https://www.cisco.com/c/en/us/support/docs/security/ios-firewall/98628-zone-design-guide.html)
  shows an SSH match. The exact autonomous XE self-zone configuration
  in `iosxe-firewall-zone-self` remains a native research case.

## Managed XE

The [qualified CLI reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-zone-based-firewall-commands.html) shows zone declarations
and VPN association. This subset accepts one explicit VPN per zone,
including the transport VPN 0. A service VPN must resolve in the complete
candidate. The tests reject duplicate VPN ownership, management VPN 512
and importing an autonomous policy into a managed profile. Confirm the
generated policy, controller attachment and affected service paths with
Manager before deployment.

The [projection tests](../tests/opennv/test_zones.py) and
[integration tests](../tests/opennv/test_monitoring_and_zones.py)
exercise the command hierarchy, ordering, membership and failure cases.

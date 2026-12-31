# How a DHCP relay chooses a client subnet

A DHCP server uses the relay's gateway address to decide which IPv4 address pool to use. This matters when a single Ethernet interface serves more than one subnet. The helper address tells the relay **where to send requests**. Smart relay controls **which client subnet the server sees**.

## Example on an Arista access port

```text
ip dhcp relay all-subnets default
interface Ethernet2
 no switchport
 ip address 192.0.2.1/24
 ip address 198.51.100.1/24 secondary
 ip helper-address 203.0.113.2
!
```

The server stays at `203.0.113.2`. Look for `192.0.2.1` and `198.51.100.1` in the DHCP gateway field (`giaddr`). A packet's outer source IP alone cannot tell you which pool the server would select.

## Which settings Rosetta preserves

| Platform | Router or switch default | Interface setting |
| --- | --- | --- |
| [Cisco IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-i2.html) and [standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/xe-16-9/dhcp-xe-16-9-book/dhcp-relay-agent-xe.html) | `ip dhcp smart-relay` | Set one or more IPv4 helpers on each client interface. |
| [Managed IOS XE](managed-smart-relay.md) | `ip dhcp smart-relay` | Use a service VPN. Verify the Manager preview and the enrolled edge separately. |
| [Arista EOS](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2209) | `ip dhcp relay all-subnets default` | `ip dhcp relay all-subnets` enables the port. An explicit `no` overrides the global setting. Omission inherits it. |
| [Nexus 9000 NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-dhcp.pdf#page=35) | `ip dhcp smart-relay global` and `ipv6 dhcp smart-relay global` | Omit `global` for the interface form. IPv4 and IPv6 are independent. Enable `feature dhcp`. |

On NX-OS, `ip dhcp relay subnet-selection 198.51.100.1` pins an IPv4 address configured on that interface. This setting overrides global smart relay. Rosetta rejects a fixed address combined with an interface IPv4 smart relay setting. The same interface can still have a separate DHCPv6 setting.

Use [the device parser](dhcp-relay.md#api) for complete interface examples. The OpenNV [YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) stores defaults under `dhcp-relay/global` and interface choices under `dhcp-relay/address-selection`, keyed by interface and address family. Each selection belongs to its original platform. Cross-platform conversion of these settings stops for review.

## What the checks cover

The [20 saved configurations](../fixtures/supplements/dhcp-address-selection.json) include their sources, assumptions and expected warnings. The [offline tests](../tests/opennv/test_relay_address_selection.py) parse each example, regenerate native commands, and compare the settings. They also check for missing helpers, a missing alternate subnet and a fixed address absent from the interface. Supply a complete configuration when investigating a warning.

On EOS, `default ip dhcp relay all-subnets` clears a port override. It is a change to apply in a lab. A saved configuration represents that state by omitting the override. Keep the order of secondary addresses for interfaces using smart relay.

## What we observed

On [standalone IOS XE 17.18.05](../lab/c8000v/README.md#ipv4-address-roles-and-smart-relay), the switch to smart relay appeared in both configuration reads. Only one read included the full tagged helper configuration. We checked connected routes separately and did not send client traffic through this router. The managed profile still needs an enrolled device.

On [Arista cEOS 4.35.8M](../lab/eos/smart_relay/README.md) we observed all 35 forwarded client requests. With smart relay active, requests 1–3 used the primary gateway, 4–6 used the secondary, and 7 used the primary again. A port override disabled that behavior even with smart relay enabled globally. No server offered a lease.

## What still needs testing

Test the intended release with a real server and separate pools. Check the offered address, renewals, overlapping and exhausted pools, multiple helpers, failover, restart and rollback. On a managed edge, compare the Manager preview and deployed configuration in the intended service VPN. Share only [sanitized production examples](../CONTRIBUTING.md#share-a-production-example).

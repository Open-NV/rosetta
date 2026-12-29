# IOS XR DHCP snooping on L2VPN bridge domains

The typed subset models Cisco 8000 IOS XR DHCPv4 snooping profiles and their
assignment to L2VPN bridge domains and physical Ethernet attachment circuits.
It represents named profiles with the optional `trusted` property, one
untrusted default profile per bridge domain, and explicit port profile
overrides. Port overrides can select either role. Every modeled bridge domain
must have at least one port explicitly assigned a trusted profile.

The projection checks that each referenced profile is defined, trust roles are
consistent, profile names and bridge names are unique, and every defined
profile is referenced. It accepts physical GigabitEthernet, TenGigE, and
HundredGigE four-part interface paths. It does not model `dhcp ipv4 none`,
relay-information options, DHCP relay/server behavior, DHCPv6, EVPN bridge
ports, pseudowires, bundles, subinterfaces, BVIs, or profile options beyond
`trusted`.

The [Cisco 8000 release table](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/implement-dhcp-overview/dhcp-snooping.html)
lists select variants at 24.4.1 with additional SKUs in subsequent releases.
Check the chassis, ASIC, line card and release together before using the syntax.
The bridge-domain profile applies an untrusted default to its bridge ports.
Trusted server-facing ports need explicit trusted profile assignment. The
device check flags missing `l2transport` interfaces. Review the
L2VPN topology, DHCP server direction, client direction, and platform/release
support before applying a candidate. Trusted-port selection has a direct
security impact and always requires manual review.

## Bridge-domain fragment

```text
dhcp ipv4
 profile CLIENT snoop
 profile SERVER snoop
  trusted
l2vpn
 bridge group CAMPUS
  bridge-domain USERS
   dhcp ipv4 snoop profile CLIENT
   interface GigabitEthernet0/0/0/1
    dhcp ipv4 snoop profile CLIENT
   interface GigabitEthernet0/0/0/2
    dhcp ipv4 snoop profile SERVER
```

## Additional command references

- [Cisco 8000 IOS XR 26.1.x DHCP snooping guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/26xx/configuration/guide/b-ip-addresses-cg-8k-26xx.pdf#page=92) documents profile creation, the `trusted` profile setting, and bridge-domain/port assignments.
- [Cisco 8000 IOS XR 7.8.x DHCP snooping guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/78x/b-ip-addresses-cg-8k-78x.pdf#page=72) is a historical syntax reference. Hardware and release support require separate confirmation.

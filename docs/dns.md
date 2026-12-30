# DNS service settings

This adapter handles DNS settings that are distinct from the existing management resolver projection. The shared management projection owns `ip name-server`, EOS VRF name servers, and VyOS system resolver entries. This adapter owns lookup and local DNS service settings on IOS and autonomous IOS XE, EOS proxy state, IOS XE static `ip host` mappings and VyOS DNS forwarding service settings.

On autonomous IOS XE, `ip dns server` and `no ip dns server` set the local service state. A configured upstream name server or static host entry alone leaves that state unspecified. Confirm which clients may send queries before enabling the service.

The IOS XE static mapping subset accepts one IPv4 or IPv6 address per hostname. It does not model DNS views, domain search lists, spoofing, or service access controls. EOS proxy enablement is a service exposure decision and requires separate reachability and access-control review.

VyOS forwarding includes listener addresses, allowed client prefixes, upstream name servers, and `no-serve-rfc1918`. The projection requires at least one listener, one client prefix, and one upstream. Listener addresses must be assigned locally; this model cannot establish that interface prerequisite. It does not cover DNS-over-TLS, per-domain forwarding, source routing, or operational status.

## References

- [Cisco IOS DNS configuration guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dns/configuration/15-mt/dns-15-mt-book/dns-config-dns.html) documents `ip dns server` and lookup commands.
- [Cisco IOS XE 17.x IP addressing guide, DNS configuration](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_configuring_dns.html) documents static host mappings and resolver settings.
- [Arista EOS security advisory 61](https://www.arista.com/en/support/advisories-notices/security-advisory/12135-security-advisory-61) identifies `ip domain proxy` as the EOS DNS proxy control.
- [VyOS rolling DNS configuration](https://docs.vyos.io/en/rolling/configuration/service/dns.html) documents listener, allowed client, upstream server, and private-address filtering settings.

This is configuration syntax validation. It does not test DNS resolution, packet reachability, service ACLs, local listener ownership, or target-release behavior.

[VyOS rolling guest evidence](../fixtures/captures/vyos/edge-services/) confirms a committed listener, client prefix and upstream alongside OSPF settings. The isolated guest has no path to the upstream server. An exact readback still requires a review of DNS listeners and allowed client networks.

## Isolated VyOS forwarding trial

The [separate DNS probe](../lab/vyos/dns_probe/) used a local Ethernet
bridge with a guest-only client and a fixed upstream server. In
[trial 1](../fixtures/captures/vyos/dns-probe/trial-1/) VyOS rolling
2026.12.24-0014 committed all five settings. It returned the client
prefix before the listener, preserving the same typed model. Two allowed
UDP A requests received the synthetic answer. A request from outside the
permitted prefix between them did not reach the upstream.

The archived projection deliberately omits boot configuration, so offline
review still flags the pre-existing eth0 member. A real deployment also
needs review of the listener, allowed networks, routing and bridge topology.

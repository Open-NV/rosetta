# FlexVPN local address pools

The bounded FlexVPN model covers local IPv4 and IPv6 address pools and the
pool references in IKEv2 authorization policies on classic IOS and autonomous
IOS XE. Review the VPN profile, AAA method list, certificate map, trustpoint,
IPsec profile and virtual template separately. The managed profile has a
different configuration surface.

The `flexvpn` container below corresponds to [the dual-stack candidate](../lab/c8000v/flex.cfg).

```json
{
  "profile": "iosxe",
  "pool": [
    {"name": "LAB-RA", "family": "ipv4", "start": "192.0.2.65", "end": "192.0.2.110"},
    {"name": "LAB-V6", "family": "ipv6", "prefix": "2001:db8:400::/56", "assigned-prefix-length": 64}
  ],
  "authorization-policy": [
    {"name": "LAB-REMOTE", "ipv4-pool": "LAB-RA", "ipv6-pool": "LAB-V6"}
  ]
}
```

## Image result

On the autonomous Catalyst 8000V 17.18.5, [trial 1](../fixtures/captures/iosxe/c8000v-flex/trial-1.json)
accepted and returned both address pools. The policy header returned invalid
input. Consequently, the two binding commands ran outside the policy. Both
were rejected and their validity in the intended submode remains untested.
Keep the [five per-command results](../fixtures/captures/iosxe/c8000v-flex/readback.txt)
with the candidate. Verify image capabilities, boot level, license and
prerequisites before retesting. No failure cause has been established.

## CLI mapping

* `ip local pool NAME FIRST LAST` maps to an IPv4 range.
* `ipv6 local pool NAME PREFIX/POOL-LENGTH ASSIGNED-LENGTH` maps to
  an IPv6 prefix and the address length given to each client.
* Under `crypto ikev2 authorization policy NAME`, `pool NAME` and
  `ipv6 pool NAME` bind IPv4 and IPv6 pools. A single policy can bind both.

Validation rejects reversed or malformed ranges, noncanonical IPv6 prefixes,
overlapping allocations, duplicate bindings, unresolved pool names,
and cross-family bindings. It does not infer client reachability, routing,
address exhaustion, or authentication safety. Cisco recommends assigned
prefix length 128 for IPv6 local pools. Rosetta also accepts other
syntactically valid assigned lengths because the documented IOS XE syntax
supports that parameter and the Cisco example uses 48.

See the FlexVPN server guides for [IOS 15M&T](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_conn_ike2vpn/configuration/15-mt/sec-flex-vpn-15-mt-book/sec-cfg-flex-serv.html)
and [IOS XE 17.x](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-flex-serv-0.html).
The XE guide specifies that authorization policies are referenced from IKEv2
profiles, that the pool must already exist, and provides IPv4 and IPv6 pool
examples. Pool allocation and session setup require a client and are outside
these parser and renderer checks.

# IOS and IOS XE IP SLA ICMP echo VRFs

The strict active-probe subset now retains an optional VRF and numeric IPv4
source address for autonomous IOS and IOS XE ICMP echo operations. The native
source selector remains mutually exclusive: use either `source-ip` or
`source-interface` on the `icmp-echo` command. The separate `vrf NAME` command
belongs after the operation enters ICMP echo configuration mode. Rosetta
renders it after the other retained ICMP echo settings.

Example with synthetic documentation addresses:

```text
vrf definition PROBE-VRF
 address-family ipv4
 exit-address-family
ip sla 101
 icmp-echo 203.0.113.10 source-ip 198.51.100.1
 frequency 10
 timeout 1000
 vrf PROBE-VRF
```

Autonomous IOS uses its `ip vrf PROBE-VRF` declaration spelling; IOS XE uses
`vrf definition PROBE-VRF`. Closed-world reference validation requires the
named VRF to be declared in the candidate or supplied as an implicit VRF.
Source-interface references use the existing interface checker. Other SLA
profiles do not gain this VRF or ICMP `source-ip` subset.

Cisco's [IOS XE 17.x ICMP Echo guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_sla_icmp_echo.html)
documents `icmp-echo` with either `source-ip` or `source-interface`, and the
separate `vrf vrf-name` command in ICMP echo configuration mode. It explicitly
describes that command as enabling monitoring within MPLS VPNs. Cisco's
[IOS 15.0S ICMP Echo guide](https://www.cisco.com/en/US/docs/ios-xml/ios/ipsla/configuration/15-0s/Configuring_Cisco_IOS_IP_SLAs_ICMP_Echo_Operations.html)
documents the same source-selector grammar and `vrf` option for IOS. Source IP
is intentionally limited here to a numeric IPv4 address; Cisco's grammar also
allows hostnames and IPv6 source addresses, which are not included in this
adapter.

The [focused tests](../tests/opennv/test_ios_sla_vrf.py) exercise both source
selector forms, IOS and IOS XE VRF declaration/reference checks, output order,
wrong-profile rejection, and conflicting or malformed inputs. These are
offline representation checks. No `ip sla schedule` is inferred, so they do
not start probes or claim reachability or measured performance.

A complete device check also looks for a matching interface address in the
probe's own routing context. An address on a different VRF, a neighbor on
the same subnet or an unspecified local assignment leaves the source
unconfirmed. Check the actual interface and IP SLA state on the device.
This review does not prove that an interface is up or a target responds.

# Control plane rates

This projection covers a bounded, declarative subset of IOS XR LPTS fixed-flow rates and Arista EOS CoPP class bandwidth/shape rates. It is profile-bound to `iosxr` or `eos`. It does not apply to IOS, IOS XE, NX-OS, or SD-WAN.

## IOS XR LPTS

The modeled native context is `lpts pifib hardware police` with optional `location <node-id>`, followed by `flow <flow-type> rate <pps>`. The global context applies across line cards. A location context scopes a rate to one node. A directly qualified header form is accepted where the native parser supplies it. Rates are integers from 0 through 50,000 pps in the Cisco 8000 command reference. The fixed-flow subset includes BGP-default, fragment, ICMP-default, ISIS-default, LDP-UDP, OSPF-MC-default, OSPF-UC-default, RAW-default, RSVP-default, TCP-default, UDP-default, HSRP, and VRRP. Documented aliases such as `flow ospf unicast default rate ...` normalize to `ospf-uc-default`.

```text
lpts pifib hardware police
 flow bgp default rate 4000
 flow ospf unicast default rate 3000
lpts pifib hardware police location 0/2/CPU0
 flow isis-default rate 22222
```

LPTS flow catalogs and effective limits vary by platform and release. The configured maximum alone does not establish safe CPU load or service health. Review rate, scope, ASIC/platform flow support, and current effective rates before deployment. Dynamic flow entry sizing, IP-SLA, punt-policer options, and other platform-specific flow types are outside this projection.

## Arista EOS CoPP

The only owned policy header is `policy-map type copp copp-system-policy`. The policy is fixed and always applied to the control plane. This projection does not model a policy attachment or an ACL/classifier. Within a class, `bandwidth pps N` sets the minimum and `shape pps N` sets the maximum. Each modeled value is 1 through 100,000 pps, with minimum no greater than maximum when both are present.

```text
policy-map type copp copp-system-policy
 class copp-system-lldp
  bandwidth pps 2000
  shape pps 4000
```

Static class availability and supported rates depend on EOS release and ASIC family. A custom class must have a matching supported class-map configuration outside this projection. Some hardware rounds unsupported discrete rates upward, so the effective rate can differ from the requested number. Review class existence, hardware programming state, and effective rates on the target switch.

The original LLDP example combined both rates in one command. It remains
a rejected input. The [lab plan](../lab/eos/campaign/copp-v1.json) uses
separate commands for ARP, LLDP and BPDU classes.

## Official references

- Cisco’s [LPTS command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/lpts-commands.html) lists fixed flow types and packet rate ranges.
- Cisco’s [LPTS configuration guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/local-packet-transport-services/lpts-policers.html) shows global and node-specific commands.
- Arista’s [EOS traffic management guide](https://www.arista.com/en/um-eos/eos-traffic-management) documents separate class limits and hardware rounding.

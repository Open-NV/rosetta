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
of cEdge overlay bridge membership. Xconnect, wildcard encapsulation, bridge-domain
routing interfaces and arbitrary rewrite operations remain outside this adapter.

## Autonomous IOS XE handoffs

A global `ethernet evc NAME` declaration and a port-local
`service instance ID ethernet [NAME]` have separate keys. Preserve the
case of the EVC name. The implementation accepts a conservative ASCII subset
of 1–100 characters. A missing declaration on a named instance stays visible
in the reference report. Unnamed instances do not need a declaration.
See Cisco's [ASR 900 service instance guide](https://www.cisco.com/c/en/us/td/docs/routers/asr903/software/guide/ce/17x/b-ce-xe-17-1-asr900/m_evc_900.html)
and [Ethernet virtual circuit infrastructure guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m_ce-ether-vc-infra-xe.html).

On a single outer VLAN, Rosetta also accepts symmetric 1-to-1 translation.
It renders the numeric bridge attachment as `bridge-domain`, including when
the source spells it `bridge domain`. Independent `service-policy input` and
`service-policy output` bindings belong to the exact instance on that port.
A physical port policy cannot fill in a missing EFP attachment. Check
[policy defaults and direction restrictions](qos.md#autonomous-ios-xe-ethernet-service-policies)
before using these examples.

The original `iosxe-ethernet-wan-evc-qos` example in
[the research corpus](../fixtures/research/iosxe.json) intentionally lacks a
global `evc1` declaration. The related examples vary the declaration, tags,
policy direction and attachment point. Their sources concern different router
families. Check target support, scale and packet behavior independently.

## Catalyst 8000V readbacks

Two plans use the same GigabitEthernet1 service instance, named EVC,
CoS class, symmetric VLAN 10 to 300 translation, bridge domain and input
policy attachment. The [runner](../lab/c8000v/README.md#ethernet-virtual-circuits)
records a full baseline and selects commands by exact nesting from two
subsequent reads. Each `selected.cfg` is a projection in input order.
An existing interface and its `no ip address` are baseline observations.

In the [first trial](../fixtures/captures/iosxe/c8000v-evc/trial-1/provenance.json)
on 17.18.05, nine of the remaining eleven commands appeared exactly in
both reads. The service attachment was present. The CLI rejected
`police 3000` and the exact selector `match cos 2` did not appear in
either selection. The prompt for the selector was accepted. The bounded
evidence cannot distinguish formatting from a missing setting. Rosetta
flags the short rate with `iosxe-police-3000-c8000v-lab-rejection`.
The [partial projection](../fixtures/captures/iosxe/c8000v-evc/trial-1/selected.cfg)
does not contain a complete policy and cannot be compared as a full model.
Keep the [original input](../fixtures/captures/iosxe/c8000v-evc/trial-1/candidate.cfg)
as a device regression case.

The [second trial](../fixtures/captures/iosxe/c8000v-evc/trial-2/provenance.json)
used `police cir 1000000 bc 32000` and explicit nested actions to transmit
conforming traffic and drop excess traffic. It also allowed a second,
precisely specified CoS spelling. Of 15 lines, two were present at startup,
12 appeared as entered and one appeared as `match cos  2` on both reads.
The [input](../fixtures/captures/iosxe/c8000v-evc/trial-2/candidate.cfg) and
[selection](../fixtures/captures/iosxe/c8000v-evc/trial-2/selected.cfg)
parse to equivalent models. This result is consistent with whitespace being
the first trial's selector issue. The first run did not retain that alternate
spelling, so its original grade stands.

The rate, syntax and explicit actions changed together. These runs cannot
isolate the reason for the first rejection or prove an admissible rate range.
No tagged frames were sent. Before deployment verify classification, egress
tags, bridge membership and per-class conform and exceed counters with
traffic at and above the committed rate on the intended hardware.

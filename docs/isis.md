# IS-IS typed subset

`routing.isis-process` preserves a conservative set of native IS-IS settings for classic IOS, IOS XE, NX-OS, EOS, IOS XR, and VyOS. The model stores each process with its native profile, NET values, process level, wide metric style where the profile supports it, address-family activation where required, passive-interface settings, and explicitly enabled interfaces with a small set of link attributes.

A combined interface block carries its IP, IS-IS and BFD commands together. Ambiguous interface membership in more than one process fails validation. XR link metrics require exactly one link address family to keep them in scope.

The parser uses the native statement tree, so commands are accepted only under a recognized `router isis` process, its documented address-family/interface scopes, or the exact VyOS `set protocols isis` path. Unrecognized commands under these scopes remain errors. To move a routed link between platforms, use the [OpenConfig conversion and live neighbor example](openconfig-isis.md). The native model retains the original profile.

On EOS, a passive setting can remain on an Ethernet or loopback interface after its IS-IS activation disappears. The [withdrawal capture](../fixtures/captures/extranet/isis/withdrawn.cfg) shows this on Loopback0. The native model stores `eos-isis-passive` on the interface and leaves the loopback out of the process. See the [two-router exchange](../lab/extranet/isis/) for the routing and reachability checks.

## Which port owns the setting?

A running configuration can list costs or timers above the line that enables IS-IS on a port. Rosetta holds those settings until it finds the matching activation **on the same port**. Enabling a different port cannot claim them.

| Example | What Rosetta checks |
|---|---|
| [Arista EOS](../fixtures/research/eos.json) `eos-isis-ethernet-pair` | Ethernet4 carries the IPv4 and IPv6 costs and the IPv6 topology selection. Ethernet7 stays passive. |
| [Cisco NX-OS](../fixtures/research/nxos.json) `nxos-isis-ethernet-pair` | Ethernet1/31 carries the Level 2 cost and hello settings. Ethernet1/24 has its own attachment. Startup overload lasts 60 seconds. |

The [Nexus 9000 10.7 guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) also shows a Level 2 process with a NET before any address family or port is configured. Rosetta now preserves this stage without adding a family or port. For an attached Nexus process, this profile still requires the explicit IPv4 family. The [EOS guide](https://www.arista.com/en/um-eos/eos-is-is) documents `passive ethernet 7` in router configuration and `isis passive` at interface scope. The renderer uses the interface form for attached Ethernet ports.

The [paired tests](../tests/opennv/test_isis_ethernet_pair.py) retain the short inputs as negative cases when they lack a matching process or activation, use the wrong passive syntax or leave the Nexus overload mode unspecified. These are offline configuration checks. Adjacency state and resulting route costs need separate measurements.

### IOS XR Ethernet candidates

The four [IS-IS candidates](../fixtures/research/iosxr.json) beginning `iosxr-pure-isis-` cover a level-2 point-to-point port, a dual-stack bundle with an active Ethernet member, an IPv6 attachment and a two-link transit router. They follow the [Cisco 8000 routing guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=95). The current projection includes an IPv4 process family even in the IPv6 attachment example. A dual-stack link omits per-family metrics because the model has one metric per link. Verify adjacency formation, MTUs, levels, learned routes, and recovery on the target.

## Validation

Each NET must have a 1 to 13 octet area, a six-octet system ID, and a one-octet zero selector. Multiple NETs on one process must share the system ID. The parser rejects duplicate NETs and duplicate settings. NX-OS also requires the existing explicit `feature isis` system setting. EOS, NX-OS, and IOS XR require an IPv4 unicast address family in this subset. IOS and IOS XE use their process/interface forms, while VyOS exposes one default process in its `protocols isis` hierarchy. IOS XR wide metric style is represented only when exactly one address family is configured, because the native setting belongs inside each AF. Metrics are positive. IOS and IOS XE values above the narrow range require explicit wide style, and NX-OS uses its documented lower maximum.

Interface rows are explicit attachments. IOS, IOS XE, and NX-OS use `ip router isis NAME`. EOS uses `isis enable NAME`. IOS XR and VyOS express interface membership in their process configuration. The model does not infer interface activation from a metric or other interface attribute.

The subset intentionally omits authentication/key chains, redistribution, route policies, timers, overload controls, circuit/password secrets, and platform-specific hardware behavior. Metric ranges and exact command availability can differ by hardware and software release. Successful translation checks syntax shape in this model and does not prove an adjacency or forwarding behavior.

## Documentation

- [Cisco IOS XE 17.x IP Routing Configuration Guide, IS-IS](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=2251) documents NET, process type, metric style, and interface attachment and metric forms. The [IOS command reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_isis/command/reference/irs_book/irs_is1.html) specifies interface circuit types and adjacency levels. Verify availability against the target train.
- [Cisco Nexus 9000 NX-OS 10.3 Unicast Routing Configuration Guide, Configuring IS-IS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m-n9k-configuring-is-is-101x.html) documents explicit `feature isis`, process NET/level/address-family, and interface circuit, metric, passive, and point-to-point settings.
- [Arista EOS User Manual, IS-IS](https://www.arista.com/en/um-eos/eos-is-is) documents process NET/type/address-family, passive interfaces, interface enablement, and interface metrics. The modeled EOS form is limited to the documented IPv4 family and interface settings.
- [Cisco IOS XR 26.x IS-IS Configuration Guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-is-is.html) documents process NET and level, address-family metric style, and nested interface address-family configuration.
- [VyOS rolling IS-IS reference](https://docs.vyos.io/en/rolling/configuration/protocols/isis.html) documents NET, process type, metric style, per-interface circuit type/metric/network type, and passive interface settings. Rolling documentation can change. Confirm command availability on the installed release.

## VyOS configuration readback

The [second IGP trial](../fixtures/captures/vyos/igp/#second-trial) confirmed
the level-2 NET, wide metric style, per-interface circuit types, metrics
and passive flags on the signed rolling image. Both interfaces were passive.
No adjacency, convergence or repair path was measured.

# EIGRP configuration profiles

Rosetta keeps the dialect and process ID under `routing/eigrp-process`. Families have a two-part key of address family and VRF. A family-level AS is distinct from the process identifier, including on IOS XR and NX-OS. The driver rejects cross-platform rendering. A successful round trip is offline evidence for one fragment.

| Profile | Native settings covered | Checks still needed |
|---|---|---|
| [IOS](https://www.cisco.com/en/US/docs/ios-xml/ios/iproute_eigrp/configuration/15-1s/config-eigrp.html) | Classic numbered processes, named mode, explicit or omitted wildcard, router ID, passive exceptions, stub types, variance, maximum paths and automatic summarization | Release-specific named support, redistribution, metrics, filters and stub advertisements |
| [Autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_ire-enhanced-igrp.html) | Classic and named families, VRFs, AF interfaces, topology base and selected timers | Effective defaults and interaction with existing VRF and routing policies |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-eigrp-commands.html) | Service VPNs, IPv4 network selection, interface hello and hold settings, split horizon, static and OMP redistribution | Manager preview, template qualification and loop prevention. Confirm the exact release accepts the subcommands |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-eigrp-93x.html) | Feature enablement, instance AS, IPv4 and IPv6 interface membership and passive settings, unicast family, static redistribution by route map | A named process needs an AS to come up. Verify per-family activation, L3 port and license |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-eigrp.html) | Numeric process, global and VRF IPv4 families, per-VRF AS, router ID, interface timers, passive and bandwidth percent | Validate exact release, line card, interface and process capabilities |

Classic IOS and autonomous IOS XE can exchange a [restricted set of EIGRP settings with FRR](sonic-frr-eigrp.md), including optional [path limits and variance](sonic-frr-eigrp.md#preserve-path-limits-and-variance). The virtual SONiC experiment found an unexpected neighbor and installed route on a requested passive port. Rosetta rejects cross-platform conversions of passive settings.

## Differences that matter

- An omitted wildcard and an explicit all-zero wildcard stay distinct. Rosetta records the former as `implicit` without calculating a classful prefix.
- Managed IOS XE keeps the location of the optional unicast qualifier before or after the VRF. The [26.x routing reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=99) also illustrates dual-stack service families, a table-map with or without filtering, and OMP redistribution with no explicit metric. The IPv6 subset excludes IPv4 network wildcard rules and IPv4-only metric assumptions.
- An explicit OMP metric must carry bandwidth in kb/s, delay in tens of microseconds, reliability, load and MTU in that order. The five values are validated together. An omitted metric remains omitted.
- A Nexus passive setting is attached to its interface in these examples. An earlier process-level assumption is retained as a rejected case in [the regression tests](../tests/opennv/test_eigrp.py).
- Rendering preserves configuration intent within the modeled subset. It may normalize spacing and add explicit submode exits. Use the lossless inspection API for original text.

The [two FRR peers](../lab/sonic/split/eigrp/README.md) checked adjacency and route installation. Cisco peer interoperability, authentication, convergence, split-horizon behavior, filter effects and redistribution still need live checks. Verify expected and prohibited routes in both directions with representative peers before deployment.

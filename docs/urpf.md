# Interface reverse-path validation

The typed `urpf` interface subtree stores a required source profile and explicit IPv4 or IPv6 source-validation settings on Ethernet data interfaces. It retains strict or loose mode and the documented default-route option where the source profile supports that form. VyOS additionally retains an explicit disabled setting. The renderer requires the same profile that parsed the input.

## Supported native forms

| Profile | IPv4 and IPv6 form | Scope |
| --- | --- | --- |
| IOS | `ip` or `ipv6 verify unicast source reachable-via rx\|any` | Classic IOS interface configuration. The modeled default-route option is limited to loose mode. |
| Autonomous IOS XE | Same command shape as IOS | IOS XE 17.x routing platforms. Hardware and release support can vary. |
| NX-OS | `ip` or `ipv6 verify unicast source reachable-via rx\|any [allow-default]` | Nexus 9000 9.2(1)+, excluding 9300-FXP in the cited guide. RPF may need global `no system urpf disable` plus a reload. Some hardware enables both families together. |
| IOS XR | `ipv4` or `ipv6 verify unicast source reachable-via rx\|any [allow-default]` | Cisco 8000 IOS XR 7.x. Hardware profile requirements depend on strict-mode implementation and platform. |
| EOS | `ip` or `ipv6 verify unicast source reachable-via rx\|any` | EOS supports strict-mode `rx allow-default`; verify the target release and interface type. Initial IPv4 or IPv6 enablement can briefly disrupt unicast routing. |
| VyOS | `set interfaces ethernet <name> [vif <tag>] ip\|ipv6 source-validation strict\|loose\|disable` | Per-interface Ethernet syntax. IPv6 per-interface overrides are described by the global-options guide. |

Cisco documents IOS syntax in the [IOS interface command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/command/ir-cr-book/ir-i1.html) and IOS XE behavior in the [IOS XE 17 routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_urpf-acl-sup.html). Check FIB behavior, supported ACL extensions and hardware before deployment.

Cisco's [Nexus 9000 10.7 uRPF guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-unicast-rpf.html) documents the per-interface forms, platform and line-card restrictions, global enablement, and reload requirement. The typed interface extension does not model the global switch activation or reload.

Cisco's [IOS XR 8000 command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/m-urpf-commands-8k.html) documents both address families and `allow-default`. It notes release history and hardware-profile considerations for strict mode.

Arista's [EOS IPv4](https://www.arista.com/en/um-eos/eos-ipv4) and [EOS IPv6](https://www.arista.com/en/um-eos/eos-ipv6) guides document strict and loose modes and `rx allow-default`. They call out routing interruption during initial enablement and interface restrictions such as ECMP-member FECs for IPv4.

VyOS documents interface `ip source-validation` for [Ethernet](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) and explains interface-level IPv4 and IPv6 source-validation overrides in [firewall global options](https://docs.vyos.io/en/rolling/configuration/firewall/global-options.html). Per-interface IPv6 grammar is also present in the pinned VyOS path catalog. The module restricts this surface to Ethernet and VLAN subinterfaces.

The typed extension does not model exception ACLs, counters, global system prerequisites, or non-Ethernet links. Verify routing symmetry, default-route behavior, platform hardware, and supported release before enabling strict mode.

## Observed behavior

The [VyOS trial](../fixtures/captures/vyos/links/) retained both address families after commit. Both [cEOS trials](../fixtures/captures/eos/link/) reported uRPF unavailable, first on an SVI and then on a routed physical-style port. Packet treatment still requires symmetric, asymmetric and default-only return paths with traffic and counters.

## Managed cEdge boundary

The IOS XE Catalyst SD-WAN qualified [IP command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) has no `verify unicast source reachable-via` entry. The autonomous IOS XE routing guide does not establish that this command is qualified for a managed cEdge template, so the typed extension excludes `iosxe_sdwan`.

The native-only `iosxe-sdwan-urpf-cli-addon-defect-reproducer` captures a [mirrored report for CSCwj48608](https://www.findbugzero.com/operational-defect-database/vendors/cisco/defects/CSCwj48608). It describes a successful Manager 20.15.x push to cEdge 17.12.x followed by a missing command in both the SD-WAN and running configuration views. The cited command is preserved under a synthetic Ethernet interface. The [Cisco defect record](https://quickview.cloudapps.cisco.com/quickview/bug/CSCwj48608) was not independently readable. Reproduce on an onboarded test device, compare both configuration views with the template, then check behavior against valid, asymmetric and default-only reverse paths. Keep the result separate from the autonomous XE trial.

The cEdge BGP qualified [command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) likewise has no `route-reflector-client` entry. Cisco documents the SD-WAN Controller as acting like a route reflector for OMP routes in its [SD-WAN design guide](https://www.cisco.com/c/en/us/td/docs/solutions/CVD/SDWAN/cisco-sdwan-design-guide.html?dtid=osscdc000283); that describes controller behavior and does not establish an edge BGP route-reflector configuration.

For snooping, Cisco's cEdge [multicast overlay guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide/multicast-overlay/multicast-overlay-routing-for-sd-wan.html) documents IGMPv2/v3 participation and notes that on 1000 Series ISRs, enabled IGMP snooping with no local receiver causes multicast flooding to all VLAN ports. This is a behavior caveat, not a cEdge snooping configuration example. The qualified [global command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) documents a static multicast MAC entry that can disable snooping for that particular MAC, but does not establish a general IGMP snooping template for managed cEdge. No general snooping fixture is included.

## Catalyst virtual readback

[Autonomous XE 17.18.5 trial 9](../fixtures/captures/iosxe/c8000v-trial-9/running-readback.cfg)
retained `ip verify unicast source reachable-via rx` and the Ethernet /31
in the same interface block. The guest had no remote peer. Check symmetric
and asymmetric paths, default-route treatment and actual drop counters
separately before using strict source validation.

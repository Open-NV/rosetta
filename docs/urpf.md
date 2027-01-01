# Interface reverse-path validation

The typed `urpf` interface subtree stores a required source profile and explicit IPv4 or IPv6 source-validation settings on Ethernet data interfaces. It retains strict or loose mode and the documented default-route option where the source profile supports that form. VyOS additionally retains an explicit disabled setting. The renderer requires the same profile that parsed the input.

## Supported native forms

| Profile | IPv4 and IPv6 form | Scope |
| --- | --- | --- |
| IOS | `ip` or `ipv6 verify unicast source reachable-via rx\|any` | Classic IOS interface configuration. Both modes may include `allow-default`, `allow-self-ping` and a family-specific ACL. Strict IPv4 also permits `l2-src`. |
| Autonomous IOS XE | Same command shape as IOS | The projection accepts IPv4 loose with `allow-default` and either IPv6 mode with `allow-default` or a named ACL. Check the target release. |
| NX-OS | `ip` or `ipv6 verify unicast source reachable-via rx\|any [allow-default]` | Nexus 9000 9.2(1)+, excluding 9300-FXP in the cited guide. RPF may need global `no system urpf disable` plus a reload. Some hardware enables both families together. |
| IOS XR | `ipv4` or `ipv6 verify unicast source reachable-via rx\|any [allow-default]` | Cisco 8000 IOS XR 7.x. Hardware profile requirements depend on strict-mode implementation and platform. |
| EOS | `ip` or `ipv6 verify unicast source reachable-via rx\|any` | EOS supports strict-mode `rx allow-default`; verify the target release and interface type. Initial IPv4 or IPv6 enablement can briefly disrupt unicast routing. |
| VyOS bridge | `set interfaces bridge <name> [vif <tag>] ip\|ipv6 source-validation strict\|loose\|disable` | [Bridge IP settings](port-isolation.md#vyos-bridge-ip-settings) are checked against the pinned path index. Confirm the address family and forwarding result on your build. |
| VyOS | `set interfaces ethernet <name> [vif <tag>] ip\|ipv6 source-validation strict\|loose\|disable` | Per-interface Ethernet syntax. IPv6 per-interface overrides are described by the global-options guide. |

Cisco documents IOS syntax in the [IOS interface command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/command/ir-cr-book/ir-i1.html) and IOS XE behavior in the [IOS XE 17 routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_urpf-acl-sup.html). Check FIB behavior, supported ACL extensions and hardware before deployment.

Cisco's [Nexus 9000 10.7 uRPF guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-unicast-rpf.html) documents the per-interface forms, platform and line-card restrictions, global enablement, and reload requirement. The typed interface extension does not model the global switch activation or reload.

Cisco's [IOS XR 8000 command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/m-urpf-commands-8k.html) documents both address families and `allow-default`. It notes release history and hardware-profile considerations for strict mode.

Arista's [EOS IPv4](https://www.arista.com/en/um-eos/eos-ipv4) and [EOS IPv6](https://www.arista.com/en/um-eos/eos-ipv6) guides document strict and loose modes and `rx allow-default`. They call out routing interruption during initial enablement and interface restrictions such as ECMP-member FECs for IPv4.

VyOS documents interface `ip source-validation` for [Ethernet](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) and explains interface-level IPv4 and IPv6 source-validation overrides in [firewall global options](https://docs.vyos.io/en/rolling/configuration/firewall/global-options.html). Per-interface IPv6 grammar is also present in the pinned VyOS path catalog. The module restricts this surface to Ethernet and VLAN subinterfaces.

Counters and global forwarding prerequisites need independent validation. Verify routing symmetry, default-route behavior, platform hardware, and supported release before enabling strict mode.

## Observed behavior

The [VyOS trial](../fixtures/captures/vyos/links/) retained both address families after commit. Both [cEOS trials](../fixtures/captures/eos/link/) reported uRPF unavailable, first on an SVI and then on a routed physical-style port. Packet treatment still requires symmetric, asymmetric and default-only return paths with traffic and counters.

## Dual-stack transit trial

The [saved VyOS trial](../fixtures/captures/vyos/urpf/trial.json) used one
rolling 2026.12.24-0014 ISO, four Ethernet adapters on two guest-only hubs,
and a sender and receiver in separate namespaces. The router had a connected
source prefix and one reverse host route through the receiver side per
family. There was no default route. Each cell gives datagrams received out of
three sent, independently for IPv4 **and** IPv6.

| Ingress setting | Connected before | Return via other interface | No return route | Connected after |
| --- | ---: | ---: | ---: | ---: |
| [Strict](../fixtures/captures/vyos/urpf/1-strict.set) | 3 | 0 | 0 | 3 |
| [Loose](../fixtures/captures/vyos/urpf/2-loose.set) | 3 | 3 | 0 | 3 |
| [Disabled](../fixtures/captures/vyos/urpf/3-disable.set) | 3 | 3 | 3 | 3 |
| [Restored strict](../fixtures/captures/vyos/urpf/4-strict.set) | 3 | 0 | 0 | 3 |

The sender and receiver controls bracket each set of probes. The on-device
readback was checked after every commit. The four files preserve the matching
tokens and observed quote positions, arranged in candidate order. The
[provenance record](../fixtures/captures/vyos/urpf/provenance.json) binds
them to a specific run. Missing datagrams establish receiver non-delivery
within this sample. They do not identify a kernel drop point. Default-only
routes, ECMP, VRFs and offload remain separate tests.

The global VyOS container `vyos-source-validation` stores the two families
independently. An omitted setting stays absent. Explicit `disable` round
trips as a configured value. The rolling guide specifies that a per-port
strict or loose setting overrides the global choice. Check the actual
result of combining a global policy with explicit local disable on the
target image.

## Global and interface precedence

A [second isolated transit run](../fixtures/captures/vyos/rpfpolicy/trial.json)
used the same rolling ISO and network layout. It committed four combinations
of **explicit** global and ingress-port values. Each result is a receiver
count out of three. Every connected control arrived before and after the
two test sources, in both address families.

| Commit | Global IPv4 / IPv6 | Ingress IPv4 / IPv6 | Asymmetric IPv4 / IPv6 | No return route IPv4 / IPv6 |
| --- | --- | --- | --- | --- |
| [Global strict](../fixtures/captures/vyos/rpfpolicy/1-global.set) | strict / strict | disable / disable | 0 / 0 | 0 / 0 |
| [Opposite modes](../fixtures/captures/vyos/rpfpolicy/2-override.set) | strict / loose | loose / strict | 3 / 0 | 0 / 0 |
| [Swapped](../fixtures/captures/vyos/rpfpolicy/3-swapped.set) | loose / strict | strict / loose | 0 / 3 | 0 / 0 |
| [Both disabled](../fixtures/captures/vyos/rpfpolicy/4-off.set) | disable / disable | disable / disable | 3 / 3 | 3 / 3 |

The receiver saw 66 of 96 datagrams. On this release an explicit per-port
`disable` under global strict produced the same delivery pattern as strict.
Explicit local strict and loose produced the respective local patterns
even with the opposite global choice. Do not use a local `disable` as a
guaranteed exemption. This experiment did not omit a setting. Repeat the
[checked inputs](../lab/vyos/rpfpolicy/) on the target release and confirm
the installed routes, defaults and ingress counters independently.

## Exception handling

The [IOS IPv6 reference](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_09.html)
documents named ACLs. For autonomous XE, check the release-specific
[IPv6 default-route option](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_ip6-urpf-xe.html)
and [ACL syntax](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_urpf-acl-sup.html)
separately. Combining options in a model requires lab confirmation of the
combination. IPv4 classic IOS accepts ACL numbers 1–199 and 1300–2699.
The IPv6 projection uses a conservative subset of names. A same-name IPv4
ACL cannot resolve an IPv6 reference. An exception may admit a packet
that failed the source check, so compare both permitted and unmatched
traffic and verify rule order. Treat self-ping exceptions as diagnostic
only and confirm support for Ethernet source MAC validation on the target
hardware. The review flags persist even if all references resolve.

[AsterNOS CLI fixtures](sonic-asternos-urpf.md) have a dedicated model.
Their strict and loose commands provide no evidence of equivalent
community SONiC CONFIG_DB support.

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

### Strict and loose probes on separate Ethernet ports

The [fixed autonomous input](../lab/c8000v/urpf.cfg) enables strict
IPv4 and IPv6 on GigabitEthernet1 and loose mode on GigabitEthernet2.
Only loose IPv6 references the named ACL. Both ports use documentation
prefixes. This trial has no peer and tests no forwarding.

1. [First attempt](../fixtures/captures/iosxe/c8000v-urpf-trial-1/provenance.json)
   reached seven expected prompts. The [filtered sections](../fixtures/captures/iosxe/c8000v-urpf-trial-1/readback.txt)
   contained all four interface settings and a sequenced permit entry.
   The parent ACL header was absent from the selection. The host verifier
   rejected the complete comparison. The two interface blocks matched
   independently, with an unresolved ACL reference in isolation.
2. [Second attempt](../fixtures/captures/iosxe/c8000v-urpf-trial-2/provenance.json)
   stopped before the running configuration header. The unexpected line
   was not retained. No full or partial readback was exported.
3. [Third attempt](../fixtures/captures/iosxe/c8000v-urpf-trial-3/provenance.json)
   reached the CLI checkpoints but the bounded preamble guard stopped
   the reader. The event does not distinguish early configuration data
   from the line limit. The reader did not save a configuration.

4. [Fourth attempt](../fixtures/captures/iosxe/c8000v-urpf-trial-4/provenance.json)
   switched to two scoped queries after a settling interval. The first
   response contained an unexpected line before the first matched row.
   No comparison was possible. **The parent and entry remain unverified.**

The [console reader](../lab/c8000v/run-c8000v-urpf.exp) now requests two
independent section filters for an accepted ACL. Both must return exactly
the same parent and matching child. A rejected ACL or a rejected initial
section command uses the full framed reader. An ambiguous answer or two
different sections fail the check. It selects the interfaces separately. The [host replay](../lab/c8000v/replay_urpf.py) checks
each expected parent. No absent command is inserted to make a match.
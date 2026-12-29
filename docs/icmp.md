# ICMP and path discovery

The typed subset records selected global controls without treating their presence as proof that packets were sent or that a path works.

| Profile | Supported command | Meaning |
| --- | --- | --- |
| IOS, autonomous IOS XE, managed IOS XE | `ip icmp rate-limit unreachable <milliseconds>` | Limits generated ICMP unreachable messages. The value is milliseconds. Platform defaults and effect should be checked before changing it. |
| IOS XR | `icmp ipv4 rate-limit unreachable <milliseconds>` | General timer. It also covers DF errors when the independent timer is absent. |
| IOS XR | `icmp ipv4 rate-limit unreachable DF <milliseconds>` | Independent timer for IPv4 fragmentation-needed errors on packets with DF set. |
| NX-OS | `ip tcp path-mtu-discovery` | Enables TCP path-MTU discovery. This is not a probe or a claim of end-to-end ICMP reachability. |
| EOS | `no ip icmp redirect` | Disables global ICMP redirect transmission. |

See [Cisco IOS IP Application Services command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/command/iap-cr-book.pdf#page=65), [Cisco IOS XE Catalyst SD-WAN qualified IP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html), [Cisco IOS XR IP address command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/b-ip-addresses-cr-ncs5500/network-stack-commands.html), [Cisco Nexus 9000 NX-OS 10.7 IPv4 guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ipv4-93x.html), and [Arista EOS IPv4 guide](https://www.arista.com/en/um-eos/eos-ipv4).

The [Cisco 8000 command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.pdf#page=8) gives a range of 1 through 4,294,967,295 ms for each timer. The older reversed command in the research corpus is retained as a rejection case. The renderer emits the general timer first and preserves a DF-only configuration.

Interface settings and global message timers have separate scopes. IPv6 interface controls, traceroute and operational probes remain outside this subset.

## Explicit IPv4 generation controls on routed Ethernet

The interface model `ipv4-icmp` stores only explicit generation controls on physical routed Ethernet interfaces. A bare Ethernet stanza is accepted as a configuration fragment and does not imply either switching or routed state. Subinterfaces, interface ranges, VLANs, loopbacks, port-channels, tunnels, and interfaces explicitly configured as switchports are outside this family.

| Profile | Redirect syntax | Unreachable syntax | Documented default |
| --- | --- | --- | --- |
| IOS | `ip redirects` / `no ip redirects` | `ip unreachables` / `no ip unreachables` | Redirects sent. IOS IP Application Services reference says unreachable generation is disabled by default. Platform and feature-set support can vary. |
| Autonomous IOS XE | `ip redirects` / `no ip redirects` | `ip unreachables` / `no ip unreachables` | Redirects sent. IOS XE 17.x IP Services documentation says unreachable generation is enabled by default. Disabling it also disables IPv4 Path MTU Discovery. |
| Managed IOS XE SD-WAN | `ip redirects` / `no ip redirects` | Not admitted by the cited qualified command reference | Redirects sent. `ip redirects` was qualified for vManage CLI templates in SD-WAN 17.2.1v. |
| NX-OS | `ip redirects` / `no ip redirects` | `ip unreachables` / `no ip unreachables` | Redirects sent per Cisco security guidance. The N9K 10.4 command reference excludes port-unreachable from this setting. Confirm defaults separately. |
| IOS XR | `ipv4 redirects` / `no ipv4 redirects` | `no ipv4 unreachables disable` / `ipv4 unreachables disable` | Redirects disabled. Unreachables generated. The IOS XR 8000 command reference lists both controls as introduced in 7.0.12. |
| EOS | No interface-scoped form documented | No general interface-scoped form documented | EOS documents global `ip icmp redirect` / `no ip icmp redirect` / `default ip icmp redirect`, which is not this interface family. |

These controls describe whether the device may generate these message classes. They do not assert that an ICMP message was sent, that a host received it, or that a route is usable. The XR unreachable control has intentionally asymmetric syntax. The positive form `no ipv4 unreachables disable` means generation is enabled.

Sources include the [IOS IP Application Services reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/command/iap-cr-book/iap-i1.html) and [IOS unreachable reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/iap-cr-book/iap-i2.html), [IOS XE 17.x IP Services](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iap-ipserv-xe.html), the [SD-WAN qualified IP command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html), [NX-OS 10.4 N9K `ip unreachables`](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html), [Cisco NX-OS redirect guidance](https://www.cisco.com/c/en/us/support/docs/ios-nx-os-software/nx-os-software/213841-understanding-icmp-redirect-messages.html), [IOS XR 8000 network stack commands](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/network-stack-commands.html), and the [EOS IPv4 command reference](https://www.arista.com/en/um-eos/eos-ipv4).

The [IOS command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/command/iap-cr-book/iap-i1.html) also describes independent `df` timers, logging with optional packet and interval thresholds and explicit disablement. The autonomous IOS and XE models retain absent logging thresholds instead of filling in defaults. The offline representation uses positive 32-bit logging fields. Verify narrower release limits before use. Managed XE admits the qualified general timer and explicit disablement. The controller-qualified syntax omits the optional `df` and logging arguments. A changed throttle or redirect policy always requires control-plane review.

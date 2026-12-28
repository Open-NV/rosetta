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

The module deliberately has no interface-scoped consumer yet. Other `no ip redirects`, unreachable, IPv6, traceroute, and operational probe forms remain outside this typed subset. No interface behavior or path outcome is inferred.

The [IOS command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/command/iap-cr-book/iap-i1.html) also describes independent `df` timers, logging with optional packet and interval thresholds and explicit disablement. The autonomous IOS and XE models retain absent logging thresholds instead of filling in defaults. The offline representation uses positive 32-bit logging fields. Verify narrower release limits before use. Managed XE admits the qualified general timer and explicit disablement. The controller-qualified syntax omits the optional `df` and logging arguments. A changed throttle or redirect policy always requires control-plane review.

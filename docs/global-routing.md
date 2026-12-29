# Global routing command scope

This note separates global forwarding switches from interface routing configuration. Documentation coverage here is release scoped. A command absent from the cited excerpts remains unresolved for other releases, hardware and profiles.

## Nexus 9000 NX-OS 10.6 and 10.7

For N9K NX-OS 10.6(x), Cisco's configuration command reference lists IPv4 and IPv6 route commands and multicast routing commands. The referenced I-command chapter does not establish a global `ip routing` or `ipv6 unicast-routing` enable or disable command. This evidence does not prove that no equivalent exists elsewhere or on another release. Keep both global inventory questions unresolved until a release-specific command reference or tested device establishes them. [Cisco N9K NX-OS 10.6(x) I commands](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_i_cmds.html)

NX-OS 10.7(x) documents Ethernet interface conversion and address assignment separately. The following synthetic handoff uses a documentation address.

```text
configure terminal
interface ethernet 2/1
no switchport
ip address 192.0.2.1/24
```

The guide notes interface defaults vary by switch type and documents `no switchport` as interface Layer 3 mode. SVI creation is another separate control, `feature interface-vlan`, followed by `interface vlan <number>` and an IP address. Neither is evidence of a global routing toggle. Verify exact SKU and release support before applying either interface pattern. [Cisco N9K NX-OS 10.7(x) Layer 3 interfaces](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html)

Do not infer global routing behavior from `feature interface-vlan`, routed-port mode, individual IP addresses, a protocol-specific `feature`, NX-OSv behavior, or a different Nexus family or software train. These controls have distinct scope.

## IOS XR NCS 540, IOS XR 7.7.x

The NCS 540 IP Addresses and Services Configuration Guide documents address configuration within an interface, including `ipv4 address` and `ipv6 address`. For example, its IPv6 section configures `ipv6 address 2001:0DB8:0:1::/64 eui-64` under `interface HundredGigE0/0/1/1` and commits the candidate. This demonstrates per-interface address behavior for the cited platform and train. It does not establish global `ip routing` or `ipv6 unicast-routing` commands or their no forms. Keep those global NX/XR inventory claims unresolved rather than treating an undocumented command as unsupported. [Cisco NCS 540 IOS XR 7.7.x IP Addresses and Services guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/77x/b-ip-addresses-cg-77x-ncs540.pdf)

A synthetic routed port can carry both address families.

```text
configure
interface HundredGigE0/0/1/1
 ipv4 address 192.0.2.1 255.255.255.0
 ipv6 address 2001:db8:1::1/64
commit
```

The command hierarchy and supported hardware must be checked on the target NCS 540 image. This example is not a global enablement recipe.

## Managed IOS XE Catalyst SD-WAN

Cisco's qualified CLI reference documents global `ipv6 unicast-routing` and `no ipv6 unicast-routing`, with IPv6 unicast routing disabled by default. Its command history says the command was introduced in Catalyst SD-WAN IOS XE 17.8.1a. This is a managed-profile qualification and must not be generalized to autonomous IOS XE. The same source does not establish a managed global IPv4 `ip routing` switch, so that inventory question remains unresolved. [Cisco IOS XE Catalyst SD-WAN qualified RIP command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html)

## SONiC kernel settings

The [SONiC FAQ](https://github.com/sonic-net/SONiC/wiki/technical_faq) discusses IPv6 forwarding in Linux. The [host parser](sonic-host.md#forwarding-sysctls) preserves the order of selected kernel settings. It leaves native CONFIG_DB mapping, application on boot and traffic through the switch unresolved. An interface router-advertisement setting alone cannot establish global forwarding.

## Scope for modeling

Model only global commands established for the selected profile and release. Keep global controls distinct from per-interface address and routed-mode fields. Cross-profile rendering must reject a global field when the destination has no established mapping so translation cannot silently discard the intent. A parser not recognizing a command is not proof the target rejects it.

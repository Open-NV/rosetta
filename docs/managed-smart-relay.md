# Managed IOS XE DHCP smart relay

This projection covers the global `ip dhcp smart-relay` command on controller-managed IOS XE Catalyst SD-WAN cEdge devices. Cisco documents the command for IOS XE Catalyst SD-WAN 17.13.1a and Cisco Catalyst SD-WAN Manager 20.13.1. The command is disabled by default. The model retains explicit enabled and disabled states.

Smart relay is a DHCPv4 helper behavior. Configure one or more `ip helper-address` targets on each client-facing service-VPN interface. When enabled, the relay first uses the interface's primary IPv4 address as the DHCP gateway address. If the server does not offer a lease after three client retries, the relay tries a secondary address. It advances to each later secondary address after three more unanswered retries. The command does not add helper destinations or configure DHCP server pools.

```text
interface GigabitEthernet3
 vrf forwarding 25
 ip address 192.0.2.1 255.255.255.0
 ip address 198.51.100.1 255.255.255.0 secondary
 ip helper-address 203.0.113.53
ip dhcp smart-relay
```

The managed IOS XE qualified command reference excludes DHCP helper addresses in VPN 0 and VPN 512. This model therefore requires helper interfaces in service VPNs. It also requires primary and secondary IPv4 addresses on every helper interface when smart relay is enabled. Existing interface address data preserves CLI order but does not include a separate primary/secondary marker, so the validator relies on the interface parser's native ordering checks and verifies at least two IPv4 addresses.

`service dhcp` appears in Cisco's smart-relay template example as the service enable command. Confirm that DHCP service is already enabled. Rosetta leaves that service setting unchanged. Verify the 17.13.1a-or-later device and Manager release, CLI template preview, helper reachability, and actual per-interface addresses before deployment.

## Sources

- [Cisco Catalyst SD-WAN Systems and Interfaces Configuration Guide: IP DHCP smart-relay](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/ip-dhcp-smart-relay.html)
- [Cisco IOS XE Catalyst SD-WAN Qualified Command Reference Guide: IP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

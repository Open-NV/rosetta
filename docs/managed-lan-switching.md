# Managed IOS XE SD-WAN LAN switching

The `iosxe_sdwan` projection recognizes the following local settings on Ethernet-capable switching modules.

- LACP active/passive membership (group 1–128), physical port priority and
  system priority (0–65535), and explicit `no ip address` on a member.
- Individual VLAN definitions and names, SVIs and service VPN interface
  addresses, and access/trunk configuration with native and allowed VLANs.
- Rapid-PVST mode, interface PortFast, BPDU guard enable and root guard.
- Global MAC table aging time (10–1,000,000 seconds).

[Local port protection](port-isolation.md#managed-ios-xe-hardware-test) adds a separate check for supported SM-X modules. Verify the Manager preview and physical forwarding on the exact module.

The shared VLAN, trunk, edge-port and channel-group fields retain their
normal representation. Newly typed managed LAN configurations also include
a `managed-switching` container under the system or interface configuration
with the original profile and any managed options. The offline renderer
requires this binding for these managed features. Existing access-port and
service-VPN fragments keep their existing representations. Allowed VLAN
lists use the existing explicit base-list normalization. VLAN reservation,
port capability and hardware capacity depend on the precise cEdge/module.

The Cisco SD-WAN qualified command reference explicitly qualifies
`rapid-pvst` as the supported STP mode for Manager CLI templates. Cisco
qualifies the LACP commands beginning in 17.6.1a, SVI configuration in
17.2.1v, PortFast and rapid-PVST in 17.4.1a, and BPDU/root guard in 17.5.1a.
The global MAC aging command is qualified beginning in 17.2.1v.

## Sources
- [Interface commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)
- [LAN switching commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-lan-switching.html)
- [Global configuration commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html)

`check-device` reports
`sdwan-lan-switching-manager-preview-and-topology-review-required`.
Deployment qualification requires the actual target SKU, switching module,
release, Manager template or CLI add-on preview, attachment, readback,
rollback and link/loop tests. Confirm VLAN state, SVI state and addressing,
STP roles and guard state, LACP membership and negotiated links, and aging
configuration on the managed cEdge. No managed hardware or controller
readback is implied by successful offline projection.

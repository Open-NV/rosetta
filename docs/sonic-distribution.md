# SONiC distribution CLI examples

The offline inventory separates vendor CLI examples from upstream CONFIG_DB. For VLAN IGMP snooping, see the [Supermicro profile](sonic-supermicro.md). The Dell examples below cover DHCP snooping and PTP. The [AsterNOS profile](sonic-asternos-urpf.md) handles version-specific source validation. Two competing [VLAN stacking proposals](../fixtures/proposals/sonic/vlan-stacking/README.md) are retained as negative tests for community SONiC.

## Dell Enterprise SONiC

The fixture file [sonic-dell.json](../fixtures/distribution/sonic-dell.json) stores commands documented for Dell Enterprise SONiC. Its `native` strings are distribution CLI snippets. They are not upstream SONiC CONFIG_DB objects and are not inputs to the community CONFIG_DB parser or renderer.

### DHCP snooping

The IPv4 and IPv6 examples enable snooping globally, enable it on synthetic VLAN 100, and mark synthetic physical port Eth1/1 as trusted. Treat that port as the server-facing port. Client-facing ports remain untrusted by default. The VLAN must exist before the per-VLAN command can take effect.

Dell's [DHCP snooping article](https://www.dell.com/support/kbdoc/en-us/000218723/dell-networking-sonic-dynamic-host-configuration-protocol-dhcp-snooping) demonstrates the configuration on Dell SONiC 4.1 and lists the applicable S-Series PowerSwitch models. It says releases earlier than 4.2.0 require a separate DHCP Layer 2 CoPP change. From 4.2.0 onward that change is not required. An older release that retains this special CoPP policy after upgrade may affect DHCP relay on VLANs without snooping, so check the release-specific instructions before applying it.

The IPv6 case is for stateful DHCPv6 service. The article says DHCPv6 snooping works only with a stateful server. The cases do not add static bindings, alter MAC verification, or model DHCP relay.

Verify with `show ip dhcp snooping` or `show ipv6 dhcp snooping`. Validate dynamic bindings in a controlled lab with a known client and server.

### PTP

The L2 PTP case configures a boundary clock with the default IEEE 1588 profile and L2 multicast on two synthetic physical Ethernet ports. Dell's [Enterprise SONiC PTP guide](https://infohub.delltechnologies.com/en-us/l/enterprise-sonic-distribution-by-dell-technologies-networking-use-case-guidebook/precision-time-protocol-ptp-3/2/) describes a single PTP clock, physical-port-only operation, a maximum of 40 PTP ports, and transport restrictions. Dell's [Enterprise SONiC 4.5.0 PTP overview](https://www.dell.com/en-us/infohub/articles/achieve-synchronization-with-dell-enterprise-sonic-precision-time-protocol-ptp) identifies that release as introducing PTPv2.

The platform list in the [Dell Enterprise SONiC user manual](https://bbpimassetsp-aza7efghcfa8c2dh.a03.azurefd.net/resources/EN_NET_Manual_EMS1G48-S_Rev1_2512_30887.pdf#page=128) names S5232F-ON, S5248F-ON, S5296F-ON, and Z9432F-ON for PTP. Confirm the exact Enterprise SONiC build and hardware SKU. The fixture addresses PTP only. It does not demonstrate SyncE configuration or timing behavior.

Use `show ptp` and `show ptp clock` for read-only inspection. Actual synchronization requires supported hardware, timestamping, a compatible external grandmaster, and a peer on the physical ports. The manual documents no nondefault VRF support and no two-step transmit mode. Its transport matrix also limits profiles and transports. Confirm the selected profile and transport combination against the target release.

The [IPv4 multicast example](https://bbpimassetsp-aza7efghcfa8c2dh.a03.azurefd.net/resources/EN_NET_Manual_EMS1G48-S_Rev1_2512_30887.pdf#page=136) uses a routed source port. The fixture sets a documentation address and leaves interface mode before selecting the source. A routed port with an address may select its own source IP. Verify the effective source, active grandmaster, multicast reachability and timestamp accuracy on the intended hardware. Neither example establishes SyncE support.

### Dell test boundary

The focused tests verify fixture shape, exact synthetic command families, source domains, and distribution scope wording. They do not parse these strings as community SONiC, validate them against a Dell CLI, execute commands, or establish hardware support beyond the cited documentation. No VM or switch test is represented by these fixtures.

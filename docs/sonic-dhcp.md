# SONiC DHCPv4 CONFIG_DB projection

This projection models the community SONiC CONFIG_DB DHCP tables in the pinned upstream YANG snapshot. `DHCP_SERVER` contains IP addresses used as relay forwarding targets. It does not configure a DHCP address pool. The `DHCP_SERVER_IPV4` table and its related tables describe the local DHCPv4 server. The similarly named `DHCPV4_RELAY` table is outside this projection.

The modeled rows cover a VLAN server scope, custom options, address ranges, per-port range or address assignments, and option-60 or circuit-ID matches. Pinned YANG requires lease time, mode, netmask, and state on server rows. A server's VLAN name and its physical port must already exist in the wider CONFIG_DB. Range, custom-option, and server references are checked when the referenced tables are included in the same typed candidate. The closed-world check requires a circuit ID to resolve to exactly one Ethernet port alias, aliasless Ethernet name or PortChannel name. SmartSwitch midplane bridge and DPU assignments are outside this subset.

The upstream schema contains the row shapes. It does not establish that a particular image has the DHCP server package installed or running. Verify feature availability and service state on the target release. This projection does not represent DHCPv6, relay behavior, pool exhaustion, or client traffic.

For MATCH mode, a binding selects one or two conditions and either explicit IPs or named ranges. The matches are ANDed. Two conditions of the same kind cannot both match. Check unresolved references with `check_device`. A gateway, if present, bounds the subnet checked against a binding. Server activation and overlapping assignments across different bindings still require a separate allocation review.

## Sources

- [Pinned DHCP relay-target table model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server.yang)
- [Pinned DHCPv4 server table models](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang)
- [Pinned upstream CONFIG_DB table documentation](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/doc/Configuration.md)

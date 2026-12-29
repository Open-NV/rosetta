# VyOS rolling IPoE local DHCP Ethernet subscribers

The `vyos-ipoe` projection models local IPv4 IPoE authorization on physical Ethernet interfaces with shared L2 clients and sessions started by DHCPv4 Discover. It covers per-MAC fixed client addresses, optional paired per-client upload/download limits in kbit/s, and local address-source configuration through either a named IPv4 client pool plus `default-pool` or an interface `client-subnet`. `gateway-address` is optional in the CLI; VyOS documents that omitting it commits with a warning.

The scope excludes RADIUS, `noauth`, VLAN-per-client, L3, automatic or unclassified-packet session starts, external DHCP relay, IPv6 pools, Lua/session scripts, dynamic session state, and other IPoE server controls. The renderer only emits the typed commands. It does not claim that DHCP discovery, authorization, address assignment, or traffic shaping succeeded on a running router. VyOS warns that commits changing IPoE server configuration restart the server and terminate active sessions.

## Candidate with a fixed client address and fallback pool

```text
set service ipoe-server authentication mode local
set service ipoe-server client-ip-pool IPOE-LAB range 192.0.2.100-192.0.2.199
set service ipoe-server default-pool IPOE-LAB
set service ipoe-server gateway-address 192.0.2.1/24
set service ipoe-server interface eth0 mode l2
set service ipoe-server interface eth0 network shared
set service ipoe-server interface eth0 start-session dhcp
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10 ip-address 192.0.2.50
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10 rate-limit download 50000
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10 rate-limit upload 10000
```

For an isolated lab, configure `eth0` with `192.0.2.1/24`. The client’s fixed address is in that subnet and outside the dynamic pool. All addresses are documentation-only RFC 5737 ranges and the MAC is locally administered.

## Address source and rate-limit rules

Local authentication requires a source of client addresses. VyOS documents default pools, interface subnets, IPv6 pools and external DHCP relay. This projection implements only an IPv4 `default-pool` backed by a named pool or a per-interface `client-subnet`. A named pool must include at least one CIDR or explicit start-end range, and the default pool must reference a configured pool. This projection requires explicit ranges and excludes bare single-address range tokens. A client subnet is an alternative source and cannot be combined with VLAN service in the upstream CLI.

VyOS applies per-client rate shaping only when both `rate-limit download` and `rate-limit upload` are configured. The projection rejects a one-sided rate limit. Limits are integer kbit/s values from 1 through 4294967295.

A readback may omit the documented defaults for local authentication,
shared L2 service and DHCP session starts. Rosetta requires a local MAC
identity and an actual interface entry before applying those defaults.
It renders them explicitly. Review the interface against the complete device,
including any local gateway addresses, before provisioning subscribers.

## Variants

- Shared pool assignment: authorized MAC without `ip-address`, using the default pool.
- Fixed per-MAC assignment: `ip-address` with an optional paired rate limit, using a pool or client subnet as the required server address source.
- Client-subnet assignment: omit pool/default-pool and configure an interface client subnet instead.
- Multiple locally authorized MACs with independent addresses and paired rate limits.

The [VyOS rolling IPoE server documentation](https://docs.vyos.io/en/rolling/configuration/service/ipoe-server.html) documents these commands and constraints. The pinned source tree includes `interface-definitions/service_ipoe-server.xml.in`, which confirms the local mode, Ethernet-interface, client-MAC, fixed-address and rate-limit CLI shape. Lab qualification remains separate from syntax and projection tests.

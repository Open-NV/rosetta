# Community SONiC ICMP and path discovery scope

## Stored observations

The [six saved comparisons](../fixtures/captures/sonic/campaigns/sonic-ra-mtu-6/manifest.json)
matched on SONiC VS master.1318746-cbd805516. The check covers only the
supplied fields and their scalar types in CONFIG_DB. In particular, when
the input omits an option, the comparison does not prove a device default.
The schema-boundary values 1 and 65535 serve as parser tests. They are not
recommendations for link MTUs. The guest sent no test advertisements to a
host. Check the actual RA, link capabilities and receiver behavior in a
separate lab.

## Ping and traceroute on one link

The [SONiC VS tool test](../fixtures/captures/sonic/path-checks/trial-2/provenance.json)
used the Linux utilities from that same image, with one isolated virtual
Ethernet link and one directly connected peer. All three pings in each
address family received replies. The generic `traceroute` executable was
missing, so the IPv4 [example](../fixtures/operations/sonic.json) and
`traceroute -6` could not run. The separate `traceroute6` program did
reach the IPv6 peer in one hop.

| Local interface MTU | IPv4 echo payload | IPv6 echo payload |
| ---: | ---: | ---: |
| 1500 | 1472 | 1452 |
| 1400 | 1372 | 1352 |

Each payload received a reply. Adding one byte caused a local size error
with the expected MTU for all four cases. [The first test](../fixtures/captures/sonic/path-checks/trial-1/provenance.json)
could only confirm the IPv4 errors. The updated check recognizes the
different punctuation in the IPv6 message. These tests measure the local
interface limit. They leave discovery of a smaller MTU beyond a router open.

Run `python -m lab.sonic.path_checks.run NEW_PRIVATE_DIRECTORY` from
the repository root with the pinned image loaded and no other lab active.
The [runner](../lab/sonic/path_checks/run.py) uses half a CPU, 512 MiB
and no external network. It skips normal SONiC startup and makes no
CONFIG_DB changes. Expect a partial report and exit code 1 on this build
because of the missing command. This test cannot establish switch forwarding.

## Schema review

The pinned community SONiC YANG snapshot at buildimage commit
[`07b0b1a0c25ee58a97959932c46ac11afcce4982`](https://github.com/sonic-net/sonic-buildimage/tree/07b0b1a0c25ee58a97959932c46ac11afcce4982)
does not define a general CONFIG_DB control for ICMP redirect transmission,
ICMP unreachable generation, ICMP rate limiting, router TTL, or IPv4/IPv6
path-MTU discovery. The audited L3 table schemas are `INTERFACE`,
`VLAN_INTERFACE`, `PORTCHANNEL_INTERFACE`, and `VLAN_SUB_INTERFACE`. The
upstream manual describes those tables and their supported interface fields
without supplying these controls. No `ICMP` CONFIG_DB table is present in the
pinned YANG inventory.

This is a bounded conclusion about that community schema snapshot. It does
not claim that every SONiC image, vendor distribution, kernel setting, or FRR
configuration lacks similar behavior.

## Related settings

| Field or command | Scope |
| --- | --- |
| `INTERFACE.proxy_arp`, `VLAN_INTERFACE.proxy_arp`, `VLAN_INTERFACE.grat_arp` | Per-interface [ARP settings](sonic-proxy-arp.md). |
| `loopback_action` | Forward or drop packets routed back through the same interface. |
| `ACL_RULE.IP_PROTOCOL`, `ICMPV6_TYPE`, `ICMPV6_CODE` | Match packets in a specific ACL. Check table, ASIC and SAI support. |
| `nd_mtu` | Advertise an IPv6 link MTU via a Router Advertisement. Rosetta keeps `sonic-ra.nd-mtu` distinct from port MTU. Interval and other-configuration flags currently require a VLAN interface. |
| `FLEX_COUNTER_TABLE.ICMP_SESSION` | Poll echo-session counters. |
| `MIRROR_SESSION.ttl` | Select the mirrored packet's outer TTL for applicable session types. |
| `TUNNEL.ttl_mode` | Handle the tunnel encapsulation TTL. |
| `ping`, `ping6`, `traceroute`, `traceroute6` | Run operational probes from the host. |
| Linux ICMP, redirect, TTL and PMTU sysctls | Configure a kernel network namespace. Rosetta accepts only the subset documented for the host adapter. |

Consult the pinned [SONiC CONFIG_DB manual](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/doc/Configuration.md),
[interface YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-interface.yang),
[VLAN YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan.yang),
[IPv6 ND shared YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ipv6-nd-common.yang),
[IPv6 ND MTU leaf](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ipv6-nd-common.yang#L114-L121),
[flex-counter YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang),
[mirror-session YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mirror-session.yang),
and [tunnel YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-tunnel.yang).
The community [L3/L3V6 ACL design](https://github.com/sonic-net/SONiC/blob/master/doc/acl/Extend-L3V6ACLs.md#matches-supported-in-l3v4v6-table)
documents `ICMP_TYPE`, `ICMP_CODE`, `ICMPV6_TYPE`, and `ICMPV6_CODE` as
match qualifiers and calls out ASIC/SAI and table-type constraints.
The community [SONiC VRF design](https://github.com/sonic-net/SONiC/blob/master/doc/vrf/sonic-vrf-hld.md#other-linux-utilities)
documents ping and traceroute as Linux utilities. The Linux kernel's
[IP sysctl reference](https://docs.kernel.org/networking/ip-sysctl.html)
documents `send_redirects` as a kernel setting.

## Scope of the negative tests

The companion tests assert that guessed generic ICMP controls and an `ICMP`
table are not accepted by the current typed SONiC parser. The dedicated
`test_sonic_ra_mtu.py` covers the exact upstream `nd_mtu` leaf and its table
ownership, bounds, omission, and round trips. A separate
positive test covers ICMPv6 ACL matching, with the hardware/table qualification
above. The tests do not propose names for missing ICMP controls or treat an
unknown field as evidence that a vendor implementation cannot support it.

The native `nd_mtu` projection remains labeled as RA-advertised MTU.
Implementation and host behavior still need separate validation. No YANG
proposal for general ICMP controls is included because no exact upstream
community ICMP control grammar was found to preserve.

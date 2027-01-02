# NAT44 translation profiles

Rosetta models selected IPv4 translation rules in `device/nat44` and keeps
inside and outside roles on the interface that owns them. The profile records
the original platform. The translator refuses automatic conversion between
profiles. Each operating system resolves packet matches, zones, routing and
overlapping translations differently. Changes to an existing policy or
interface role require explicit replacement review.

## Test which address a new connection would use

`check-nat` checks saved Cisco IOS, standalone IOS XE and [VyOS](#check-vyos-nat-rules) configurations. Supply the inside and outside interfaces, traffic details and expected translation. Try these three examples from the repository root. They run locally without a router.

```sh
rosetta check-nat iosxe lab/c8000v/vrf-mixed.cfg --flows examples/iosxe-nat-vrf-mixed-flows.json
rosetta check-nat iosxe lab/c8000v/dual-wan.cfg --flows examples/iosxe-nat-dual-wan-flows.json
rosetta check-nat iosxe lab/c8000v/edge.cfg --flows examples/iosxe-nat-edge-flows.json
```

| Example | What a passing result checks |
|---|---|
| [Two customers with the same addresses](../examples/iosxe-nat-vrf-mixed-flows.json) | VLAN and routing table, each server's public address in both directions, and the two addresses on opposite sides of the outbound ACL boundary |
| [Two WAN connections](../examples/iosxe-nat-dual-wan-flows.json) | The route map selects the expected address for the supplied outgoing interface |
| [Two services on port 8443](../examples/iosxe-nat-edge-flows.json) | Inbound TCP and UDP select different servers. Port 8444 has no static mapping. |

For example, this case asks whether a new outbound request from the BLUE network uses the WAN address.

```json
[
  {
    "direction": "outbound",
    "inside": "GigabitEthernet1.10",
    "outside": "GigabitEthernet2",
    "inside-vlan": 10,
    "protocol": "udp",
    "source": "192.0.2.128",
    "source-port": 45000,
    "destination": "198.51.100.10",
    "destination-port": 9500,
    "expected": {
      "kind": "interface-overload",
      "vrf": "BLUE",
      "interface": "GigabitEthernet2",
      "address": "198.51.100.1"
    }
  }
]
```

Both addresses and ports describe the packet before translation. Use `inbound` for a new connection initiated outside, and `outbound` for one initiated inside. Supply the full interface names and both NAT roles in the configuration. Optionally set `inside-vlan` or `outside-vlan` to check a single 802.1Q tag. Rosetta reads the configured tag independently of the subinterface number. Include `vrf` in the expected result for a named inside routing table. The outside uses the global table.

| Expected kind | Other fields to include |
|---|---|
| `static` | `address` after translation |
| `static-port` | `address` and `port` after translation |
| `interface-overload` | Address source `interface` and its primary IPv4 `address` |
| `pool` or `pool-overload` | `pool` name and inclusive `first` and `last` addresses |
| `no-match` | No additional fields apart from the inside VRF when present |
| `blocked-at-ingress` | Include the inside VRF when present. Add a separate `ingress-acl` expectation with action `deny`. |

A result of `no-match` means the supplied rules do not select a translation for that new flow. **It does not establish that a firewall dropped the packet.** For example, in the [mixed IOS XE test](../fixtures/captures/iosxe/c8000v-vrf-mixed/README.md) both excluded packets reached the simulated WAN untranslated. The report includes a `review` reminder even when `no-match` is expected.

Inbound tests look for static mappings only. Outbound tests evaluate static mappings and [ACL-based source selection](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html), including [route maps that select a WAN interface](https://www.cisco.com/c/en/us/support/docs/ip/ip-routing/200785-ISP-Failover-with-default-routes-using-I.html). Use standard IPv4 ACLs or extended IPv4 rules with IP, TCP or UDP addresses and numeric port matches. Rule order matters. Multiple competing translations for the same example require review.

The command returns 0 for a match, 1 for a difference and 2 for an invalid or unsupported check. Each result gives the input row, selected kind, mapping position within the corresponding static or dynamic list and differing field names. It omits the actual IP addresses and interface names. Run the same checks on a device readback to catch a change.

These checks assume the supplied path and a new connection. Interface address selection assumes the configured primary IPv4 address when secondary addresses exist. DHCP-assigned public addresses need a runtime check. Verify routing, ACL enforcement, allocated ports, existing sessions, return traffic and live failover separately.

For a tagged Ethernet handoff, [check NAT and BGP together](ios-bgp-prefix-lists.md#one-ethernet-handoff-with-nat-and-bgp). The examples include denial before and after translation and a client just outside the overload range.

## Check the input filter before translation

A client connects to a public address on port 8443. An input access list on the WAN interface checks that public address and port. If the packet passes, the router translates the destination to a private server on port 443. An output access list on the inside interface can then check the private address and port. This example follows [Cisco's NAT processing order](https://www.cisco.com/c/en/us/support/docs/ip/network-address-translation-nat/6209-5.html).

Run the [two-filter configuration](../examples/ios-nat-dual-filter.cfg) against [four new connections](../examples/ios-nat-dual-filter-flows.json). Use `iosxe` for standalone IOS XE or `ios` for IOS.

```sh
rosetta check-nat iosxe examples/ios-nat-dual-filter.cfg --flows examples/ios-nat-dual-filter-flows.json
```

| Connection | WAN input | Translation | Inside output |
|---|---|---|---|
| TCP from 198.51.100.10 | Permit | 192.0.2.10 port 443 | Permit |
| UDP from 198.51.100.10 | Permit | 192.0.2.11 port 443 | Permit |
| TCP from 203.0.113.35 | Deny | Skipped | Skipped |
| UDP from 198.51.100.11 | Permit | 192.0.2.11 port 443 | Deny |

Rosetta automatically checks an IPv4 input list bound to the specified incoming interface. For inbound traffic this is the outside interface. For outbound traffic it is the inside interface. Include `ingress-acl` to catch a removed, renamed or changed filter. A sequence number is optional. The first matching rule wins.

For an expected input denial, set `"expected": {"kind": "blocked-at-ingress"}` and `"ingress-acl": {"name": "WAN-IN", "action": "deny", "sequence": 30}` on the same flow. Omit `egress-acl` because processing stops at the input filter. A missing expected binding or a list without usable rules yields `unverified-ingress` and fails the check. A denial in an ACL used only for NAT selection leaves the packet eligible for forwarding without translation.

The four cases above are offline checks. In a [separate virtual IOS XE test](../fixtures/captures/iosxe/c8000v-edge-filter/README.md), we sent 16 UDP packets through a single port forward. Each blocked client reached the private server only when its own filter was removed. Both control clients reached it every round. [Repeat the experiment](../lab/c8000v/README.md#check-a-port-forward-between-two-filters) or replay the saved packet results.

## Verify the output filter after translation

An address excluded from NAT can still reach the WAN. In the [IOS XE packet test](../fixtures/captures/iosxe/c8000v-vrf-filter/README.md), both untranslated hosts reached the WAN only while the output filter was removed. To check both decisions, add `"egress-acl": {"name": "WAN-EGRESS", "action": "deny", "sequence": 10}` next to `expected` in a flow. Omit `egress-acl` to skip the output check. Any configured input list still applies.

```sh
rosetta check-nat iosxe lab/c8000v/vrf-filter.cfg --flows examples/iosxe-nat-vrf-filter-flows.json
rosetta check-nat ios examples/ios-nat-port-filter.cfg --flows examples/ios-nat-port-filter-flows.json
```

- On the [two customer VLANs](../examples/iosxe-nat-vrf-filter-flows.json), the WAN filter should allow the translated addresses and block both untranslated clients. Run the first command again with `vrf-mixed.cfg`. It has the same NAT rules and no WAN filter. All six outbound checks report `unbound` and the command exits with 1.
- In the [port forwarding example](../examples/ios-nat-port-filter.cfg), outside clients connect to port 8443. The inside output filter sees port 443 and a different private server for TCP and UDP. [Four tests](../examples/ios-nat-port-filter-flows.json) cover allowed and denied clients.

If the outgoing interface has an IPv4 filter and you omit `egress-acl`, Rosetta adds a review message to that flow. The translation can match even when the filter would block the packet. Include `egress-acl` with the expected list and action to check both.

Rosetta follows the [Cisco order of operations](https://www.cisco.com/c/en/us/support/docs/ip/network-address-translation-nat/6209-5.html) for a new transit packet on the supplied path. It checks the outgoing IPv4 list on the outside interface for outbound traffic and on the inside interface for inbound traffic. The first matching rule decides. Supply a sequence to require that exact rule. Without a sequence, an implicit denial at the end of a defined list can satisfy `deny`. A missing, empty or remarks-only definition reports `undefined`. The report omits access list names and packet addresses.

If a decision depends on a port that the router allocates at runtime, which address a pool supplies, or an unknown inbound mapping, the check exits with 2. Verify actual delivery separately. These files are snapshots. [Define the full access list before applying it](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-create-ip-apply-0.html) when making live changes.

## Choose the public address for each WAN

A router with two internet links can translate the same LAN differently depending on which link carries the packet. In this IOS or standalone IOS XE excerpt, both rules use ACL 101. The output interface selects the rule.

```text
route-map PRIMARY permit 10
 match ip address 101
 match interface GigabitEthernet0/1
!
route-map BACKUP permit 10
 match ip address 101
 match interface GigabitEthernet0/2
!
ip nat inside source route-map PRIMARY interface GigabitEthernet0/1 overload
ip nat inside source route-map BACKUP interface GigabitEthernet0/2 overload
```

The `nat44/dynamic-mapping` row identifies the route map and the address source. The `routing-policy/route-map` statements store each `nat-match` with an IPv4 ACL and optional outgoing interface. Rosetta preserves the two interface names separately and flags differences on permit statements. A loopback address source can be intentional. Review the forwarding and return paths before using either rule.

The [tests](../tests/opennv/test_common_nat_route_maps.py) include [dual WAN selection](https://www.cisco.com/c/en/us/support/docs/ip/ip-routing/200785-ISP-Failover-with-default-routes-using-I.html) and [different pools for different destinations](https://www.cisco.com/c/en/us/support/docs/ip/network-address-translation-nat/13739-nat-routemap.html). They check named and numbered ACLs, permit and deny sequences, rules before and after their definitions, missing references and overload. An additional [IOS XE model example](https://github.com/YangModels/yang/blob/main/vendor/cisco/xe/17181/Cisco-IOS-XE-nat.yang#L1406-L1416) reuses one selector across two inside VRFs.

In the [IOS XE 17.18.5 Ethernet failover test](../fixtures/captures/iosxe/c8000v-dual-wan/README.md), new UDP flows used the primary, then the backup, then the restored primary. An existing flow went out the backup with the primary address while its return link was down. After recovery, a flow opened on the backup left via the primary and received its reply via the backup. Check provider source filtering and both return paths before assuming session continuity. The test used interface overload. Pool selection during failover and TCP continuity still need testing.

The examples require one ACL per statement. They exclude reversible rules, match-all statements, multiple interfaces in one match and policy-based routing next-hop actions. The SD-WAN Manager profile has separate syntax and deployment checks.

## Keep explicit session timers

On classic IOS and standalone IOS XE, this example sets three independent values.

```text
ip nat translation timeout 86400
ip nat translation tcp-timeout 7200
ip nat translation udp-timeout 180
```

Rosetta stores the settings in `nat44/translation-timeouts`. It writes the general timer first and preserves any explicit TCP and UDP overrides. It also supports `dns-timeout`, `icmp-timeout`, `syn-timeout` and `finrst-timeout`. An omitted value stays absent. The [IOS command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-i4.html) and [IOS XE router guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html) describe different TCP defaults. Check the target release before relying on a default.

The model uses the [IOS XE 17.18.1 NAT schema](https://github.com/YangModels/yang/blob/main/vendor/cisco/xe/17181/Cisco-IOS-XE-nat.yang#L865-L878) as a shared input bound for both profiles. It accepts 0 through 536870 seconds or `never`. Rosetta keeps zero and `never` distinct and flags either for review. Verify support on the device, especially on classic IOS. A non-expiring translation can consume capacity long after a client disconnects.

The [saved tests](../tests/opennv/test_common_nat_timers.py) include an Ethernet WAN with PAT, SNMP link traps disabled on the LAN and link logging disabled on the WAN. They detect removed overrides and changed port settings. Per-service port timers, entry limits and SD-WAN Manager timers are outside these examples.

A [virtual IOS XE 17.18.5 router](../fixtures/captures/iosxe/c8000v-vrf-idle/README.md) returned all seven configured values. With a 60-second UDP timer, two probes to a customer idle for three minutes showed no delivery. Both replies to an active customer reached the right VLAN. When the idle customer sent another request, replies resumed on the same public port. The test sampled delivery before and after inactivity. The exact deletion time, other protocols' expiry behavior and table usage remain open.

## Check the address used for overload

In the [LAN and WAN tests](../tests/opennv/test_common_nat_overload.py), hosts on `192.0.2.0/24` share the outside address of `GigabitEthernet0/1`.

```text
ip access-list standard LAN
 permit 192.0.2.0 0.0.0.255
!
ip nat inside source list LAN interface GigabitEthernet0/1 overload
```

Changing just that last interface changes the address used for translation. On IOS and autonomous IOS XE, `check_device` flags a reference to a port explicitly marked `ip nat inside` with `nat44-overload-uses-inside-address-review-required`. The configuration remains readable and writable. A separate address source such as a loopback does not need an inferred outside role. Check the intended address, actual translations from two clients, return traffic and any static port mappings on an isolated router.

The complete examples are `ios-nat44-interface-pat-edge` and `iosxe-nat44-interface-pat-edge` in the [IOS](../fixtures/research/ios.json) and [IOS XE](../fixtures/research/iosxe.json) collections. Cisco's [NAT configuration guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr3-fwd/nat/nat-configuration-guide/nat.html) describes interface overload.

## Translate a whole partner subnet

Two companies can use the same private address space. A static network mapping gives one side a separate block of addresses to use across the handoff. In the [IOS and standalone IOS XE example](../examples/ios-partner-subnet-nat.cfg), both blocks have 64 addresses.

```text
ip nat inside source static network 192.0.2.64 203.0.113.128 /26
```

Rosetta keeps the same offset in each block. The first server at `192.0.2.65` is reachable through the mapping at `203.0.113.129` if the network routes and permits the traffic. An outbound connection from `192.0.2.126` selects `203.0.113.190`. The [six saved checks](../examples/ios-partner-subnet-nat-flows.json) include four addresses immediately outside the local and public blocks.

```sh
rosetta check-nat ios examples/ios-partner-subnet-nat.cfg --flows examples/ios-partner-subnet-nat-flows.json
rosetta check-nat iosxe examples/ios-partner-subnet-nat.cfg --flows examples/ios-partner-subnet-nat-flows.json
```

The `static-mapping` row keeps `local-address`, `global-address` and `network-prefix-length`. Both blocks must start at network boundaries. Use a space before the slash on IOS XE. The [Catalyst 8000V trial](../fixtures/captures/iosxe/c8000v-nat-subnets/README.md) returned the base, `extendable` and `stateless` rules twice and rejected the compact example. Only the classic IOS parser also reads a prefix attached to the public address. That spelling is a documentation-based assumption. Both profiles write the space. It preserves an explicit `extendable` option and the [standalone XE `stateless` option](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_stateless_static_nat.html) separately. It rejects a subnet combined with a VRF, port translation, both options or an overlapping fixed rule in the same address space. The flow check declines to choose between competing static and dynamic matches.

The examples draw on the [Cisco IOS configuration guide](https://www.cisco.com/c/en/us/td/docs/ios/12_4t/ip_addr/configuration/guide/htaddrs.html) and [an overlapping-network example on Cisco Community](https://community.cisco.com/t5/routing-and-sd-wan/overlapping-network-nat-question/m-p/3057362/highlight/true). The [automated tests](../tests/opennv/test_common_nat_subnets.py) check address arithmetic for every offset in both directions. Verify permitted hosts, routing of the translated block back to the router, filters, session behavior and forwarding separately. A `no-match` result means this configuration selects no translation for that flow. It does not imply a packet drop.

### What the partner actually received

In a [separate live test on standalone IOS XE 17.18.5](../fixtures/captures/iosxe/c8000v-subnet-nat/README.md), both endpoints of the usable /26 range exchanged UDP traffic with a partner. TCP connections initiated from opposite sides also returned the expected replies. The test checked twelve TCP segments and ten UDP datagrams.

**The two adjacent private addresses reached the WAN untranslated.** The partner saw `192.0.2.63` and `192.0.2.128`. If the WAN should only see translated sources, check the [output filter](#verify-the-output-filter-after-translation) as well. Use the [ten saved cases](../examples/iosxe-subnet-nat-flows.json) to compare your expected address decisions with the router's returned settings.

```sh
rosetta check-nat iosxe fixtures/captures/iosxe/c8000v-subnet-nat/trial-1/running-readback.cfg --flows examples/iosxe-subnet-nat-flows.json
```

## Forward a port on the WAN interface

The [port forwarding tests](../tests/opennv/test_common_nat_port_forward.py) add two services to the same LAN and WAN configuration.

```text
ip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet0/1 8443
ip nat inside source static udp 192.0.2.11 443 interface GigabitEthernet0/1 8443
```

TCP port 8443 goes to the first host. UDP port 8443 goes to the second. Both follow the selected interface's address. The structured mapping uses `global-interface` or `global-address`, never both. A duplicate public port on the same interface and protocol is rejected. If a literal address on the same device might claim that port too, the device check requests review.

The [IOS guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=49) and [IOS XE guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html) describe port redirection. A [Cisco Community configuration](https://community.cisco.com/t5/routing-and-sd-wan/nat-port-forwarding/td-p/3914194) shows the named Ethernet interface with TCP and UDP. [Catalyst 8000V running configuration](../fixtures/captures/iosxe/c8000v-edge/README.md) confirmed both mappings alongside overload on IOS XE 17.18.5. The [isolated traffic trial](../fixtures/captures/iosxe/c8000v-edge/README.md#nat-traffic-on-two-isolated-links) also confirmed two simultaneous client translations with replies in reverse order. The TCP and UDP services received their own traffic and returned replies from public port 8443. Classic IOS remains an offline example.

For a literal address, the [Cisco command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-17/command_reference/b_1717_9600_cr/ip_addressing_services_commands.pdf#page=48) also shows `extendable`. Rosetta preserves that explicit option on fixed-address TCP and UDP port mappings. Repeated or ambiguous endpoints still require manual review.

## Platform coverage

| Profile and reference | Examples covered | Required target checks |
|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-sy/nat-15-sy-book/iadnat-addr-consv.html) and [autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html) | Static inside source for hosts and subnets, TCP and UDP ports, ACL or route-map selection for pool or interface NAT, explicit translation timers | ACL selection, interface roles, return path, port exhaustion and timeouts |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/solutions/CVD/SDWAN/cisco-sdwan-zscaler-deploy-guide.html) | Explicit inside and outside roles and interface overload for an IPv4 ACL | Manager preview, service VPN, forwarding path, centralized policy and readback after attachment |
| [Nexus NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_static_and_dynamic_nat_translation_9x.html) | Explicit feature activation, interface roles, static addresses and pool with prefix length | SKU, ASIC table allocation, direction, capacity and rule installation |
| [IOS XR CGN](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/cgnat/configuration/guide/b-cgnat-cg-asr9k-711x/cgipv6-over-vsm.html) | Service, optional active location, inside and outside VRFs, application name, public pool prefix and [per-VRF TCP sequence checks and return filters](iosxr-cgn-firewall.md) | Service card, VRFs, return routes, session capacity and standby failover |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-data-plane-security) | [Static interface translations](#arista-static-nat-on-an-interface) and dynamic source NAT profile with ACL and overload | Profile attachment, platform support and hardware counters |
| [SONiC](https://github.com/sonic-net/SONiC/blob/master/doc/nat/nat_design_spec.md) | STATIC_NAT, STATIC_NAPT, NAT_GLOBAL, NAT_POOL and NAT_BINDINGS | Confirm table schemas on the selected image, NAT zones, ACLs and ASIC programming |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html) | Numbered source and destination rules, exclusions, disabled rules, port lists, masquerade, fixed address, source pool, translated port and paired hairpin rules | Rule execution order, route lookup, connection tracking, firewall direction and unintended matches |

## Publish servers with overlapping private addresses

Two customers can use the same server address in separate routing tables (VRFs). In the [standalone IOS XE example](../lab/c8000v/vrf-static.cfg), a shared WAN uses a different public address for each server.

```text
ip nat inside source static 192.0.2.21 198.51.100.21 vrf BLUE
ip nat inside source static 192.0.2.21 198.51.100.22 vrf GREEN
```

| Incoming destination | Inside routing table | Ethernet VLAN | Server |
|---|---|---|---|
| 198.51.100.21 | BLUE | 10 | 192.0.2.21 |
| 198.51.100.22 | GREEN | 20 | 192.0.2.21 |

Each static rule maps the whole address. Review access controls separately before exposing any services. Rosetta saves the routing table in `nat44/static-mapping/vrf`. It rejects repeated public addresses in this shared table and two address mappings for the same private address in one VRF. It also checks that the VRF exists.

`check_device` flags missing inside roles for the named VRFs, a missing outside role in the global table and public addresses shared with an interface, another published port or a dynamic pool in use. If the input is a fragment, pull in the relevant interface settings before deciding whether a warning indicates a problem. A defined VRF alone cannot establish which VLAN should own a server.

A [virtual IOS XE 17.18.5 router](../fixtures/captures/iosxe/c8000v-vrf-static/README.md) delivered all four inbound UDP requests to the correct VLAN and all four replies with the expected public source. The client sent directly to the router's Ethernet address. Check public address discovery and provider routing separately.

The [two saved examples](../fixtures/research/iosxe.json) cover static addresses alone (`iosxe-vrf-static-overlap`) and alongside separate outbound clients using overload (`iosxe-vrf-static-plus-overload`). The [mixed traffic trial](../fixtures/captures/iosxe/c8000v-vrf-mixed/README.md) verified both kinds of translation at the same time. The two packets outside the NAT access list reached the simulated WAN with their original private addresses.

The syntax follows [Cisco's VRF-aware NAT example](https://www.cisco.com/c/en/us/support/docs/ip/network-address-translation-nat/200255-Configure-VRF-Aware-Software-Infrastruct.pdf#page=7). This profile covers a shared outside network. Rosetta rejects port-specific rules with `vrf` and the separate [same-VRF mode](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-match-vrf.html) that uses `match-in-vrf`.

## Keep NAT rules in their own routing tables

On standalone IOS XE, two customers can use the same private subnet and the same access list. The `vrf` on each dynamic mapping identifies which customer's traffic the rule selects. In the [saved configurations](../fixtures/research/iosxe.json), both LAN ports have address `10.10.0.1/24`. One example uses separate public pools and the other uses a shared WAN interface.

```text
ip nat inside source list SHARED-SOURCES pool BLUE-PUBLIC vrf BLUE overload
ip nat inside source list SHARED-SOURCES pool GREEN-PUBLIC vrf GREEN overload
```

Rosetta keeps the VRF on each row of `nat44/dynamic-mapping`. The [offline tests](../tests/opennv/test_iosxe_nat_vrf.py) catch swapped pools, a duplicate ACL in the same VRF and missing references to VRFs, pools, interfaces or ACLs. Omitting `overload` preserves one-to-one dynamic pool selection. The interface form requires `overload`.

Cisco documents [pool overload](https://www.cisco.com/c/en/us/support/docs/ip/network-address-translation-nat/200255-Configure-VRF-Aware-Software-Infrastruct.pdf#page=6), [a shared WAN interface](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html) and [pool rules with and without match-in-vrf](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-match-vrf.html). Rosetta rejects `match-in-vrf` in this profile. A [four-customer TCP test](../fixtures/captures/iosxe/c8000v-vrf-tcp/README.md) on autonomous IOS XE 17.18.5 exercised both forms of overload together. Two customers shared the interface address using different ports. Two customers used different pool addresses while retaining port 45000. All replies reached the correct VLAN and client MAC through connection close. Dynamic pools without overload still need a router test.

In a [separate IOS XE 17.18.5 traffic test](../fixtures/captures/iosxe/c8000v-vrf-pat/README.md#third-attempt), both customers sent from `192.0.2.21:45000` to the same UDP service. The shared WAN interface used ports 5062 and 5063. Replies returned to the correct MAC address and VLAN, even in reverse order. The [default routes](tracked-static-routes.md#share-a-wan-gateway-across-vrfs) used a global next hop. The earlier [TCP and UDP port forwarding test](../fixtures/captures/iosxe/c8000v-edge/README.md#nat-traffic-on-two-isolated-links) used only the global routing table.

## Evidence and limits

The [IOS XE router](../fixtures/captures/iosxe/c8000v-edge/trial-2/running-readback.cfg) returned UDP before TCP on the same WAN port. When all IOS XE static mappings use interfaces, Rosetta compares each protocol separately and preserves order within that protocol. It keeps the original order when rendering. A change to the address, interface, protocol or port still fails comparison.

[Tests](../tests/opennv/test_nat44.py) round-trip the native examples,
reject mixed profiles and check missing fields, invalid IPv4 ranges,
malformed ports and conflicting mappings. SONiC uses string-valued database
fields. The [pinned schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-nat.yang)
defines distinct timeouts. The [static destination](../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-nat-static-destination.json)
and [global timeouts](../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-nat-lifetime.json)
matched the isolated CONFIG_DB readback. Those records establish database
behavior only.

The [reference checker](references.md) can identify omitted ACLs, interfaces,
VRFs and pools. External dependencies remain possible in fragments. Route
map selection, overlapping policy rules, additional VRF qualifiers, dynamic
state, underlay reachability and hardware behavior need independent review.
For an isolated test, compare the pre-translation and post-translation
tuples for an allowed packet and an unmatched packet. Repeat in the reverse
direction and after session expiration. Verify return traffic and collect
hit counts on the intended rule before testing failover.

## SONiC policy checks

The [SONiC design](https://github.com/sonic-net/SONiC/blob/master/doc/nat/nat_design_spec.md)
prohibits reusing the same global address for whole-address and port-specific
static mappings. Rosetta also checks static global ports against both ends
of each pool range. These checks use interval comparisons without expanding
the pool. Twice NAT in this profile requires two compatible static entries,
one SNAT and one DNAT. The default static direction is DNAT. Unsupported
mixed dynamic and static groups fail validation. Check their exact behavior
on the intended software build before extending the model.

**An unfiltered binding can select all hosts.** The pinned schema lacks
the optional ACL selector described in the design. Rosetta refuses that
selector on this profile. The pool example is for an isolated database test.
A table match provides no evidence of NAT activation. The schema defaults
the global administrative mode to disabled.

For a complete device, run `require_resolved(candidate)` before rendering.
This rejects a missing ACL, NAT pool or modeled interface reference.
For EOS, separately confirm the service profile attachment on the intended
tunnel. Preserving a profile definition alone provides no attachment.

The isolated image returned [four additional exact database matches](../fixtures/captures/sonic/campaigns/sonic-nat-4/manifest.json).
These cover a TCP/UDP pair, a pool binding, administrative disable with timeouts,
and a twice NAT pair. None exercised conntrack, dynamic allocations or forwarding.

## Check VyOS NAT rules

Use the supplied packet path to check which rule a new connection matches. Run these examples from the repository root with Rosetta installed.

```sh
rosetta check-nat vyos lab/vyos/nat44_exempt/candidate.set --flows examples/vyos-nat-exempt-flows.json
rosetta check-nat vyos examples/vyos-partner-nat.set --flows examples/vyos-partner-nat-flows.json
```

The first [configuration](../lab/vyos/nat44_exempt/candidate.set) exempts one client from a rule covering its entire subnet. The [three cases](../examples/vyos-nat-exempt-flows.json) check the following outcomes.

| New connection | Selected rule | What to check |
|---|---|---|
| 192.0.2.2 outbound | 110 | Masquerade uses the address on eth1, 198.51.100.1. |
| 192.0.2.3 outbound | 10 | The explicit exclusion leaves the source unchanged. |
| TCP 8443 inbound | 210 | The destination becomes 192.0.2.2 port 2443. |

[VyOS evaluates NAT rules in numerical order](https://docs.vyos.io/en/rolling/configuration/nat/nat44.html). The [second example](../examples/vyos-partner-nat.set) deliberately lists rule 110 before rule 10. Its [eleven cases](../examples/vyos-partner-nat-flows.json) check source ports at the edges of a range, two destination ports, TCP and UDP, and a disabled port forward. Move the exclusion to 120 and four of the checks fail.

For your own cases, supply `inside`, `outside`, the original addresses and ports, and TCP or UDP as in the examples. Use `outbound` for source NAT and `inbound` for destination NAT. Add `rule` inside `expected` to catch a change of rule even if the translated address stays the same. The result reports the first enabled matching rule. An [explicit exclusion](https://docs.vyos.io/en/rolling/configexamples/policy-based-ipsec-and-firewall.html) returns `excluded`. With no matching rule it returns `no-match` and a null rule number. Neither outcome says whether a firewall allowed the packet.

Use `static` with `address`, `static-port` with `address` and `port`, or `interface-overload` with `interface` and `address` for masquerade. For an address range use `address-range` with `first` and `last`. Include `port` when the configuration explicitly translates it. The checker compares the configured range without predicting a live allocation. Masquerade requires one known IPv4 address on the outbound interface.

This checks NAT rule selection on a supplied path. Check route lookup, firewall decisions, ownership of fixed addresses, connection tracking and return traffic on the target system. The checker rejects VRF paths, IOS ACL expectations and cases that need two translations. Hairpin configurations can be parsed separately.

## VyOS software forwarding

A [live ISO trial](../lab/vyos/nat44/) verified the committed settings and
three TCP request/reply exchanges over isolated links. The server checked
the translated source on one flow, the unchanged address on an adjacent
control flow and the translated inbound destination and port on the third.

The [exemption trial](../lab/vyos/nat44_exempt/README.md#observed-result) repeated those exchanges after expanding the source rule to the entire subnet and explicitly exempting the second client. All 14 settings matched and all three TCP connections received replies.

The [port range trial](../lab/vyos/nat44_ports/README.md#observed-result) matched 26 committed settings. Seven TCP and three UDP exchanges produced the predicted addresses and destination ports. The eleventh case, an inbound request for TCP 8444, was checked offline only.

## Arista static NAT on an interface

Rosetta keeps the original and translated values in the same order as the [EOS static NAT commands](https://www.arista.com/en/um-eos/eos-ip-nat). A source rule changes the source as traffic leaves. A destination rule changes the destination as traffic enters. The following [example](../fixtures/research/eos.json) publishes a TCP server and changes a UDP source port.

```text
interface Ethernet1
   no switchport
   ip address 198.51.100.1/24
   ip nat destination static 198.51.100.30 8443 192.0.2.30 443 protocol tcp
   ip nat source static 192.0.2.40 5300 198.51.100.40 1053 protocol udp
```

The interface's `eos-static-nat` list stores each rule in order, including its direction, addresses, optional pair of ports, named IPv4 access list and optional TCP or UDP selector. The [tests](../tests/opennv/test_eos_static_nat.py) also cover a port channel, a VLAN interface and unresolved filter names. A change to an existing list needs review. Grouped twice NAT is outside this translation.

Verify the exact switch model, available translation resources, interactions with other rules and the return path. A configuration tied to an interface can still share hardware resources and matches with other ports. The IOS `check-nat` flow command does not evaluate EOS packet behavior.

## cEOS 4.35.8M limitation

**Static NAT forwarding failed in two virtual guests.** The switch [saved four interface rules](../fixtures/captures/eos/nat-static/README.md). In the [extended test](../fixtures/captures/eos/nat-static/traffic-2/observations.json), the receiver saw all 48 UDP probes from rounds without rules. It saw none of the 36 probes sent with the source rule, destination rule or both active. This includes traffic that should have remained unchanged. The cause is unresolved. Confirm forwarding on the target hardware before use.

In the [second routing feature trial](../fixtures/captures/eos/routing-features/#trial-two)
the cEOSarm CLI reported the NAT profile command unavailable and remained
at the global configuration prompt. The ACL alone appeared in the selected
readback. Offline translation of the documented profile cannot establish
its availability on an EOS image. Verify the exact release, platform,
profile attachment and translated traffic before use.

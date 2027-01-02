# Using OpenConfig JSON

[Start with the three README examples](../README.md#1-raw-configuration--openconfig-json). `parse --openconfig` reads device commands and writes OpenConfig JSON. `translate --openconfig` reads that JSON and writes commands for the selected target. Both work offline.

Omit the flag to use Rosetta’s broader model, whose top-level key is `opennv-rosetta:device`. Rosetta stops if it cannot represent the whole input. For example, translating a complete router configuration that includes RIP through this OpenConfig subset will fail. Use the broader model for RIP.

## Move a redundant gateway

[Translate an IPv4 VRRP group](openconfig-vrrp.md) between the eight profiles. The example includes the version choice for managed IOS XE and a [two-router failover check](virtual-gateways.md#two-arista-routers-and-one-client).

## Move a host port with spanning-tree protection

[Translate VLAN 53 and BPDU Guard together](openconfig-stp.md). The example shows how to confirm an omitted access mode with the switch's own port status and compare the result with the requested settings.

## Move IPv4 and IPv6 access lists

[Translate ordered rules and Ethernet bindings](openconfig-acl.md) and compare what SONiC saved with which rules it activated. The examples include separate VyOS rulesets and native Nexus port filters.

## Move a tagged Ethernet link from IOS XE to EOS

The IOS XE router calls this link `GigabitEthernet0/0/0.17`. Its local subinterface number is **17**, but the VLAN carried on the wire is **410**. Replacing the router with an EOS switch changes the port name. It should leave those two numbers, the IPv4 and IPv6 addresses, DNS and NTP unchanged.

| Stage | Device configuration | OpenConfig JSON |
|---|---|---|
| Before | [IOS XE](../examples/iosxe-extranet.cfg) | [IOS XE settings](../examples/iosxe-extranet.json) |
| After | [Arista EOS](../examples/eos-extranet.cfg) | [EOS settings](../examples/eos-extranet.json) |

Run from the repository root after installation. Use the parent port names without the subinterface suffix.

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-extranet.cfg --openconfig > source.json
.venv/bin/rosetta validate source.json --openconfig
.venv/bin/rosetta translate eos source.json --openconfig --rename-interface GigabitEthernet0/0/0=Ethernet1 > target.cfg
.venv/bin/rosetta parse eos target.cfg --openconfig > target.json
diff -u examples/eos-extranet.cfg target.cfg
diff -u examples/eos-extranet.json target.json
```

Both comparisons should be silent. Comparing `source.json` with `target.json` instead shows the two places where OpenConfig stores the parent name. The VLAN appears under `openconfig-vlan:vlan → match → single-tagged → config → vlan-id`. The new EOS line is `encapsulation dot1q vlan 410`.

Repeat `--rename-interface SOURCE=TARGET` for additional ports. Each mapping moves the parent and its subinterfaces together. Descriptions stay unchanged. A missing source, duplicate mapping, conflicting destination or incompatible interface type stops translation. Rosetta cannot discover whether a port exists or is free on your hardware.

**SONiC and VyOS need a different port plan for this example.** Their supported Ethernet configurations use the VLAN as the subinterface number. Rosetta rejects the combination of unit 17 and VLAN 410 for these targets. It will carry unit 410 on VLAN 410.

For a dual-stack link on a VyOS router, [convert nested configuration to OpenConfig and EOS](vyos-tree.md#try-a-tagged-ethernet-link).

## Move a BGP neighbor between routers

[Translate a Cisco IOS XE neighbor to Arista EOS or VyOS](openconfig-bgp.md). Check the two AS numbers, router ID, timers and whether each neighbor exchanges IPv4 or IPv6 routes. See which routes the virtual Arista switch learned and withdrew.

[Move inbound and outbound BGP filters](openconfig-bgp-filters.md) and see which routes reached the other router when a network matched both a deny rule and a permit rule.

## Keep static routes in the right routing table

[Move a route with its Ethernet port](static-routes.md#keep-a-gateway-on-the-right-ethernet-port) between IOS, standalone IOS XE and SONiC. A port rename also updates the route’s next hop.

[Translate SONiC static routes to EOS or VyOS](static-routes.md). The example uses the same two destinations in separate routing tables. It shows how Rosetta keeps multiple gateways together and how to check which paths the switch installed. The virtual switch installed the expected IPv4 and IPv6 paths in both tables after we corrected the lab setup. The [seven routing checks](static-routes.md#what-the-switch-installed) cover installation and withdrawal. See [the packet tests](static-routes.md#which-network-received-the-packets) for traffic to those same destinations.

## Move an OSPFv2 Ethernet link

[Convert a link between any two of the eight OS profiles](openconfig-ospf.md). The example keeps the router ID, area, cost and point-to-point setting, and updates the port reference.

## Move an IS-IS link between routers

[Convert an IOS XE point-to-point link to EOS](openconfig-isis.md). See how the switch formed a neighbor relationship and then removed it when the peer went silent.

## Move an NTP pool from VyOS to SONiC

[Follow a named pool from VyOS through OpenConfig to the SONiC database](vyos-ntp.md). The example shows which server options survive conversion and why checking the saved configuration alone can miss a service outage.

## Move a DHCP client from VyOS to EOS

This [VyOS example](../examples/vyos-dhcp.set) asks a server for an IPv4 address on `eth0`.

```text
set interfaces ethernet eth0 address dhcp
```

Give the new port name explicitly. Run these commands offline from the repository root.

```sh
.venv/bin/rosetta parse vyos examples/vyos-dhcp.set --openconfig > dhcp.json
.venv/bin/rosetta translate eos dhcp.json --openconfig --rename-interface eth0=Ethernet2
```

The JSON sets `openconfig-if-ip:ipv4/config/dhcp-client` to `true` under subinterface 0. The [EOS output](../examples/eos-dhcp.cfg) also puts the destination port in routed mode. Review the port first. Changing a switch port to routed mode can disconnect existing VLANs.

```text
interface Ethernet2
 no switchport
 ip address dhcp
!
```

| Port | IPv4 requests | IPv6 or dual-stack requests |
|---|---|---|
| Routed Ethernet | IOS, standalone IOS XE, managed IOS XE, NX-OS, EOS, VyOS | IOS, standalone IOS XE, NX-OS, VyOS |
| Management Ethernet | NX-OS and IOS XR | NX-OS and IOS XR |
| Routed VLAN with the original VLAN ID | NX-OS | NX-OS |
| Tagged Ethernet with the original VLAN ID | VyOS | VyOS |

For Python callers, pass the source and target `platform` explicitly. The [offline tests](../tests/opennv/test_openconfig_dhcp.py) check the native commands in both directions. The JSON carries the request. The server supplies any lease, gateway or DNS settings when the port comes up.

- On EOS and NX-OS front-panel ports, include `no switchport` in the input. Rosetta restores it on those destinations. NX-OS also requires `ipv6 address use-link-local-only` before a DHCPv6 request.
- Management ports stay management ports. A Nexus `Vlan7` uses `openconfig-vlan:routed-vlan` with VLAN ID 7 and type `iana-if-type:l3ipvlan`. OpenNV aligned the VLAN model's import prefix with that type so validation checks the correct interface.
- Rosetta stops for an explicit `dhcp-client: false`, Rapid Commit, IPv6 autoconfiguration or an unsupported target. Keep [vendor-specific options](address-clients.md) in the native model. Check managed IOS XE changes in SD-WAN Manager before deployment.

## Keep the primary address when moving a port

A router can serve several IPv4 networks on one Ethernet link. Moving the wrong address into the primary position can change which source address the router uses. Rosetta now labels the primary address explicitly when a unit has more than one IPv4 address.

| Example on VLAN 410 | Configuration | OpenConfig JSON |
| --- | --- | --- |
| Source | [Standalone IOS XE](../examples/iosxe-secondary.cfg) | [GigabitEthernet0/0/0.17](../examples/iosxe-secondary.json) |
| Target | [Arista EOS](../examples/eos-secondary.cfg) | [Ethernet2.17](../examples/eos-secondary.json) |

```sh
rosetta parse iosxe examples/iosxe-secondary.cfg --openconfig > addresses.json
rosetta translate eos addresses.json --openconfig --rename-interface GigabitEthernet0/0/0=Ethernet2
```

The [Catalyst 8000V readback](../lab/c8000v/README.md#ipv4-address-roles-and-smart-relay) lists secondary addresses first. Rosetta looks for the one address without a `secondary` marker, then puts that primary first when generating commands. The IOS and managed IOS XE profiles use the same rule in offline tests.

The translated port keeps `203.0.113.161/27` as primary. On the [virtual Arista switch](../lab/eos/secondary/README.md), the two secondary addresses came back in the opposite order. Both networks still appeared on the expected port.

- Each IPv4 address has its own `config.type`. The value is `PRIMARY` or `SECONDARY`. The [OpenConfig default](https://github.com/openconfig/public/blob/5c3a90c948f933626acf95148a34936e47d0a722/release/models/interfaces/openconfig-if-ip.yang#L435-L443) is `PRIMARY`. A single primary can omit the field.
- Exactly one address in each IPv4 list must be primary. Rosetta uses the type even if the primary appears last. It rejects two implicit primaries and a list of only secondaries.
- The [36 offline conversions](../tests/opennv/test_openconfig_secondary_matrix.py) cover all pairs of Cisco IOS, standalone IOS XE, SD-WAN managed IOS XE, NX-OS, IOS XR and EOS. The [six source examples](../fixtures/openconfig-secondary.json) include release assumptions and references. The managed example needs Manager and router verification.
- The SONiC and VyOS profiles cannot reliably identify a primary from several addresses. Rosetta stops that conversion. In Python, pass the source profile to `to_openconfig` and the target profile to `from_openconfig` when working with these addresses.

These examples cover addressing on ports already set up for routing. Verify the parent port mode separately. OpenConfig list order does not guarantee an order for DHCP relay retries or other services that use secondary addresses.

## Move a switched trunk from EOS to SONiC

The [Arista EOS trunk](../examples/eos-vlan-trunk.cfg) carries VLANs 110, 120, 130, 140 and 150. VLAN 150 is native. The example moves that trunk from `Ethernet1` to `Ethernet0`. Run these commands offline from the repository root.

```sh
.venv/bin/rosetta parse eos examples/eos-vlan-trunk.cfg --openconfig > trunk.json
.venv/bin/rosetta translate sonic trunk.json --openconfig --rename-interface Ethernet1=Ethernet0 > sonic.json
```

| Step | What to check |
|---|---|
| [EOS configuration](../examples/eos-vlan-trunk.cfg) | The input uses the selected lines [returned by cEOS](../fixtures/captures/eos/campaign/trial-7.json) in the `vlan-trunk` case. |
| [OpenConfig JSON](../examples/eos-vlan-trunk.json) | The default network instance holds the VLAN names. The Ethernet port has mode `TRUNK`, native VLAN 150 and five allowed VLANs. |
| [SONiC CONFIG_DB](../examples/sonic-vlan-trunk.json) | The switch has five membership rows for Ethernet0. VLAN 150 is untagged. The other four are tagged. |
| [Virtual SONiC readback](../fixtures/captures/sonic/campaigns/sonic-oc-vlan-8/sonic-oc-vlan-eos-readback.json) | Each supplied field matched. We still need to verify traffic and tags on the wire. |

### Read switch ports that omit access mode

Arista cEOS saved the access VLAN but omitted the mode on four ports in our [six-port traffic test](../lab/eos/vlan_path/README.md). If both administrative and operational status confirm the mode, supply [the selected status fields](../lab/eos/vlan_path/README.md#recover-an-omitted-access-mode) using `--eos-switchports`. Rosetta checks the VLAN assignments before it fills in the missing mode.

### Which switch settings transfer

- IOS, standalone IOS XE, managed IOS XE, NX-OS, EOS and SONiC support this conversion for physical Ethernet ports and existing port channels. A port channel uses the aggregation container. To move the member ports too, [include the bundle settings](#move-an-ethernet-bundle-from-ios-xe-to-ios-xr). Use the correct target port names and verify switch module support.
- Each access port needs a VLAN ID. A trunk can carry a list of IDs and inclusive ranges. For example, `210-212,314-316` becomes `["210..212", "314..316"]`. Rosetta combines adjacent ranges and rejects overlaps. An omitted OpenConfig trunk list allows all VLANs. Rosetta rejects a native CLI list of `none` to avoid opening the trunk.
- SONiC needs each referenced VLAN declared and a finite, nonempty list on trunks. A single untagged membership becomes an access port. A mix of tagged and untagged memberships becomes a trunk with a native VLAN. Rosetta rejects priority-tagged memberships, native-only trunks, omitted or all-VLAN lists, a native VLAN outside the list and ambiguous VLAN 1 tagging. Explicit VLAN administrative state can be restored on SONiC.
- A switchport mode implies Layer 2. Rosetta writes an explicit `switchport` on CLI targets. Managed IOS XE restores the profile binding when you select `iosxe_sdwan`. Check the generated commands in Manager before use. The translation does not enroll a router, apply a template or confirm the device accepted it.
- Routed subinterfaces and switched VLANs cannot share a parent in this mapping. IOS XR bridge domains and VyOS bridges need their own models. Rosetta stops when settings would be lost.

[Eight conversion tests](../tests/opennv/test_openconfig_switching.py) reproduce the [saved inputs](../fixtures/openconfig-vlan-sources.json) and compare them with [virtual SONiC results](../lab/sonic/README.md#openconfig-vlan-translations). One input comes from cEOS. The other seven are synthetic. Only the target database was exercised in this run.

## Keep a static MAC on the intended port

[Translate an IOS XE access port or NX-OS trunk to EOS](openconfig-fdb.md). The examples show which port received the frames before and after each change. IOS, standalone IOS XE, NX-OS and EOS can also exchange positive global MAC aging timers within the target range.

## Move an Ethernet bundle from IOS XE to IOS XR

The [IOS XE example](../examples/iosxe-lacp.cfg) puts two Ethernet ports in Port-channel10. Both initiate LACP and request fast timing. The bundle needs two active links. Move it to Bundle-Ether20 on IOS XR and change both member names.

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-lacp.cfg --openconfig > bundle.json
cat bundle.json
.venv/bin/rosetta validate bundle.json --openconfig --target iosxr \
  --rename-interface Port-channel10=Bundle-Ether20 \
  --rename-interface GigabitEthernet1/0/1=TenGigE0/0/0/1 \
  --rename-interface GigabitEthernet1/0/2=TenGigE0/0/0/2
.venv/bin/rosetta translate iosxr bundle.json --openconfig \
  --rename-interface Port-channel10=Bundle-Ether20 \
  --rename-interface GigabitEthernet1/0/1=TenGigE0/0/0/1 \
  --rename-interface GigabitEthernet1/0/2=TenGigE0/0/0/2
```

The [OpenConfig JSON](../examples/iosxe-lacp.json) names the bundle once in the LACP settings. Each physical port points to it through `openconfig-if-aggregate:aggregate-id`. The validation command checks the target and prints the unchanged JSON on success. Translation writes [these IOS XR commands](../examples/iosxr-lacp.cfg).

```text
interface Bundle-Ether20
 description LAB-LAG
 bundle minimum-active links 2
!
interface TenGigE0/0/0/1
 lacp period short
 bundle id 20 mode active
!
interface TenGigE0/0/0/2
 lacp period short
 bundle id 20 mode active
!
```

Include the parent and all members. Use the same LACP mode and interval on each member. The bundled schema stores those choices on the group. Rosetta stops if member settings disagree, a reference is missing, two names collide or the minimum exceeds the number of supplied members. The target must also accept that minimum. A trunk can keep its VLAN settings on the aggregate. For an addressed bundle in the IOS, standalone IOS XE, NX-OS and EOS switch profiles, include `no switchport` on the parent and every member. Rosetta writes that command on each of those ports when converting a routed bundle to a switch profile. Check the exact port capabilities first.

| Target | What transfers in this mapping |
| --- | --- |
| IOS, standalone IOS XE, EOS | Active, passive and static groups. Active and passive groups can specify fast or normal timing and minimum links within each platform’s limits. |
| NX-OS | Active, passive or static. For LACP, include `feature lacp` on input. Translation to NX-OS adds that global command. An explicit timer must be fast. |
| IOS XR | Active, passive or static with a Bundle-Ether parent. Fast becomes `lacp period short`. |
| Managed IOS XE | Active or passive members in groups 1 through 128. Omit explicit timers and minimums. Review the preview in Manager. |
| VyOS | Active 802.3ad bonds. A member can appear only in the bond’s member list. Passive and static modes have no matching setting here. |
| SONiC | Explicit LACP with active initiation, or membership alone when the input leaves the type unspecified. Passive and static targets stop. [See the switch test](../lab/sonic/lag/README.md). |

The active mode mapping uses the [Linux bonding default](https://docs.kernel.org/networking/bonding.html) for [VyOS 802.3ad](https://docs.vyos.io/en/rolling/configuration/interfaces/bonding.html) and the [pinned SONiC team manager](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/cfgmgr/teammgr.cpp#L805-L825) for explicit `lag_type=LACP`. Confirm those assumptions on your release. An omitted SONiC type never selects a protocol for another platform.

Use the native model for member priority, fallback, hash policy, LACP keys and other vendor-specific options. The [27 source configurations](../fixtures/openconfig-lag-sources.json) and [translation tests](../tests/opennv/test_openconfig_lag.py) cover these boundaries. Verify the [peer state and traffic after link loss](lacp.md#negotiation-and-forwarding-validation) in a lab before deployment.

## Supported settings

| OpenConfig model | What Rosetta can translate |
|---|---|
| [System](../ntc_rosetta/yang/openconfig/release/models/system/openconfig-system.yang) | Hostname, domain name, [ordered DNS search domains](dns.md#translate-an-ordered-list), DNS and NTP server addresses, [NTP pools and selected options](vyos-ntp.md), explicit NTP enablement on supporting targets |
| [Interfaces](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-interfaces.yang) | Recognized Ethernet and loopback names, type, description and explicit administrative state. A tagged unit can have its own description and state. |
| [Interface IP](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-if-ip.yang) | IPv4 and IPv6 addresses and prefix lengths, primary and secondary IPv4 roles, and [DHCP clients](#move-a-dhcp-client-from-vyos-to-eos). Physical ports use unit 0. |
| [VLAN](../ntc_rosetta/yang/openconfig/release/models/vlan/openconfig-vlan.yang) | VLAN declarations and names, access ports, trunk lists and native VLANs on switched ports. One exact 802.1Q tag on routed Ethernet. Standalone IOS XE and IOS XR also support an exact pair of 802.1Q tags in outer and inner order. |
| [MACsec](../ntc_rosetta/yang/openconfig/release/models/macsec/openconfig-macsec.yang) | [Explicit MKA policies](openconfig-macsec.md) on five profiles, plus [physical Ethernet attachments](openconfig-macsec.md#move-a-policy-and-its-ethernet-port) on both IOS XE profiles and EOS |
| [LLDP](../ntc_rosetta/yang/openconfig/release/models/lldp/openconfig-lldp.yang) | [Discovery settings](lldp.md) including the global switch, hello timer and paired transmit and receive settings on Ethernet ports. Profile limits apply. |
| [Ethernet](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-if-ethernet.yang) | [Fixed and negotiated port speeds](openconfig-ethernet.md), duplex and symmetric pause settings. See the platform table for port and media limits. |
| [Link aggregation](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-if-aggregate.yang) and [LACP](../ntc_rosetta/yang/openconfig/release/models/lacp/openconfig-lacp.yang) | Member references, static or dynamic operation, minimum links, active or passive mode and shared timer settings |
| [OSPFv2](../ntc_rosetta/yang/openconfig/release/models/ospf/openconfig-ospfv2.yang) | [One default-table process](openconfig-ospf.md), router ID, explicit Ethernet area membership, cost and point-to-point mode |
| [IS-IS](../ntc_rosetta/yang/openconfig/release/models/isis/openconfig-isis.yang) | [Routed Ethernet](openconfig-isis.md), process NETs, levels, link costs, point-to-point and supported passive settings, selected XR and NX-OS dual-stack links |
| [BGP](../ntc_rosetta/yang/openconfig/release/models/bgp/openconfig-bgp.yang) | [Default routing table peers](openconfig-bgp.md) with explicit AS numbers, optional router ID, descriptions, timers, multihop TTL, IPv4 or IPv6 unicast activation, [inbound prefix limits](openconfig-bgp-limits.md) and [paired prefix filters](openconfig-bgp-filters.md#supported-combinations) on selected systems. |
| [Layer 2 forwarding](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance-l2.yang) | [Static unicast entries and global MAC aging](openconfig-fdb.md) in the default instance. |
| [Network instance](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance.yang) | Named Layer 3 VRFs, membership by port and unit, and [IPv4 and IPv6 static routes](static-routes.md) with one or more IP next hops. Include each referenced VRF declaration. |

Rosetta checks the [bundled OpenConfig YANG library](../ntc_rosetta/yang/openconfig.json). OpenNV updated the [IP interface model](https://github.com/openconfig/public/blob/5c3a90c948f933626acf95148a34936e47d0a722/release/models/interfaces/openconfig-if-ip.yang) to 3.3.0 and its [Internet types](https://github.com/openconfig/public/blob/5c3a90c948f933626acf95148a34936e47d0a722/release/models/types/openconfig-inet-types.yang) dependency to the 2023-02-06 revision, including the [extensions](https://github.com/openconfig/public/blob/5c3a90c948f933626acf95148a34936e47d0a722/release/models/openconfig-extensions.yang) required for address patterns. OpenNV enables the [network instance identities](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance-types.yang) so the validator recognizes `L3VRF`. OpenNV also updated the bundled [Ethernet](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-if-ethernet.yang) and [aggregation](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-if-aggregate.yang) conditions to recognize the configured interface type when operational state is absent. This follows the [OpenConfig Ethernet](https://github.com/openconfig/public/blob/master/release/models/interfaces/openconfig-if-ethernet.yang) and [aggregate](https://github.com/openconfig/public/blob/master/release/models/interfaces/openconfig-if-aggregate.yang) models. Your device may support a different release or fewer settings.

- **Servers.** DNS uses port 53 and NTP uses 123. Input may omit these defaults. Export writes them explicitly. VyOS and SONiC can also exchange named NTP pools. Nonstandard ports, authentication, peers and source overrides need the broader model or separate review.
- **Addresses.** Keep IPv4 addresses before IPv6 in the native input. The two address families use separate OpenConfig lists. See [primary and secondary addresses](#keep-the-primary-address-when-moving-a-port) for the supported profiles.
- **Routed tags.** A nonzero unit needs one exact match. The mapping assumes the model’s default 802.1Q tag protocol. It rejects 802.1ad overrides, native VLANs, tag ranges, multiple matches and rewrite rules. An empty parent declaration alongside tagged units is ambiguous. An implied parent alone produces no extra device commands.
- **VRFs.** The member ID is the native interface name, such as `Ethernet1.410`. Its reference identifies parent `Ethernet1` and unit `410`. Each unit belongs to at most one VRF. Route targets, route distinguishers and routing policy fall outside this mapping.

## Python

Use the source platform when exporting and the destination platform when importing. This matters for SONiC, where the tag is part of the CONFIG_DB key, and IOS XR, which records its outer tag protocol.

```python
from pathlib import Path
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

source = Path("examples/iosxe-extranet.cfg").read_text()
data = to_openconfig(parse("iosxe", source), platform="iosxe")
ports = {"GigabitEthernet0/0/0": "Ethernet1"}
candidate = from_openconfig(data, platform="eos", interface_map=ports)
target = translate("eos", candidate)
assert target == Path("examples/eos-extranet.cfg").read_text()
```

## What the tests show

The [Ethernet tests](../tests/opennv/test_openconfig_wan.py) exercise all eight OS profiles offline. They also replay four [SONiC CONFIG_DB captures](../fixtures/captures/sonic/campaigns/sonic-wan-6/), the VRF declaration and tagged interface from [EOS](../fixtures/captures/eos/wan/trial-1.json), and the Ethernet lines from [VyOS](../fixtures/captures/vyos/wan/running-readback.set). The [system tests](../tests/opennv/test_openconfig_system.py) compare DNS and NTP commands across all eight profiles.

Matching configuration proves only that the tested settings survived conversion. Before deployment, check addresses, VRF membership, routing, reachability and rollback on the intended release and hardware. [Contribute a sanitized example](../CONTRIBUTING.md#share-a-production-example) if a production configuration behaves differently.

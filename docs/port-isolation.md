# Protected ports and unknown traffic

Two customers share a switch and VLAN. They each need the uplink, but the switch must keep their ordinary Ethernet data traffic separate. On a Cisco switch, protect both customer ports and leave the uplink unprotected. One protected port alone can still exchange frames with an ordinary port.

This applies within one logical switch. Check the path through any other switches and gateways separately. A [full private VLAN](private-vlan.md) uses different configuration for primary VLANs, secondary VLANs and port roles.

## Read and write the settings

```python
from opennv_rosetta import ROOT, parse, translate

raw = """interface GigabitEthernet1/0/1
 switchport mode access
 switchport access vlan 125
 switchport protected
 switchport block unicast
"""
device = parse("iosxe", raw)
port = device[ROOT]["interfaces"]["interface"][0]["config"]
print(port["port-isolation"])
print(translate("iosxe", device))
```

The `port-isolation` entry in the [Rosetta YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) contains the following values.

```json
{"profile": "iosxe", "protected": true, "block-unknown-unicast": true}
```

False records an explicit `no` command. A missing field leaves that setting unspecified. Protection, blocking unknown unicast and blocking unknown multicast are independent. Rosetta preserves them on the source OS and stops a conversion if the target would lose a setting. Review isolation changes before combining configurations.

| Platform | Supported examples and limits |
| --- | --- |
| [IOS 2960](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_2_e/command/reference/cr_2960/cli3.pdf#page=91) and [IOS XE 9300](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/configuration_guide/sec/b_179_sec_9300_cg/configuring_port_based_traffic_control.html) | Physical Ethernet and switched port channels. Include both protected and [explicitly unprotected ports](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/command/ir-xe-3se-3850-cr-book/show_cable_diagnostics_tdr_through_switchport_voice_vlan.pdf#page=123). Check the whole stack or channel. |
| [Managed IOS XE on selected SM-X modules](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-configure-port-security.html) | Port security followed by optional sticky learning and `switchport protected`. Check the Manager preview and compare with running configuration. |
| [NX-OS 10.7](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-switchport-blocking.html) | Block unknown unicast or multicast flooding on the switched port or channel. This setting applies to its forwarding VLANs. It establishes no pair isolation by itself. |
| [VyOS bridge members](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bridge.xml.in) | The `isolated` flag belongs to a bridge member. [Local proxy ARP](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html) is a separate Layer 3 setting. |

Cisco documents [IOS flood blocking](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_7_e/command_reference/b_1527_2960x_cr.pdf#page=129) and [IOS XE flood blocking](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/26-x/command_reference/b_26x_9300_cr/interface_and_hardware_commands.html) separately. Test learned traffic, unknown destinations, broadcast, pure Ethernet multicast and IP multicast individually. Do not assume that routed or control traffic follows the same rules.

## Can the same port also use port security?

The [Catalyst 2960-X IOS command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/security/command_reference/b_sec_1522e_2960-x_cr.pdf#page=115) and [Catalyst 9300 IOS XE command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/security_commands.html) rule out combining a secure port with a protected port. Rosetta rejects that combination on its autonomous Cisco profiles. Check the switch model and software release before using a sample from another platform. The managed module below has a separate command set.

## Managed IOS XE hardware test

Cisco's managed guide introduces port security in 17.3.1a with Manager 20.3.1. It shows this sequence on a physical switchport.

```text
interface GigabitEthernet1/0/1
 switchport port-security
 switchport port-security mac-address sticky
 switchport protected
```

The guide explicitly lists enablement and sticky learning as validated for 20.3.1. It includes the protection line in the example. The [managed hardware case](../fixtures/hardware/iosxe_sdwan.json) therefore requires a supported chassis, a compatible SM-X module, Manager preview and a physical traffic test. It makes no claim for C-NIM, generic managed switchports or a complete private VLAN configuration. The example uses synthetic port numbers.

| Local path | Expected behavior from port protection alone |
| --- | --- |
| Protected customer 1 ↔ protected customer 2 | Block switched data frames in both directions. |
| Either customer ↔ ordinary uplink | Permit normal forwarding subject to other controls. |
| After removing protection from one customer | Confirm two-way traffic is restored. |

Check sticky MAC learning and persistence independently. Repeat with the actual configuration after a restart. Use a lab copy without customer data.

## Repeat the checks

```sh
python -m tools.replay_snippets --feature 'Private VLAN' --feature 'Bridging and FDB'
python -m pytest -q tests/opennv/test_port_isolation.py
```

The [VyOS bridge experiment](../lab/vyos/bridgeisolation/README.md) ran on 2026.12.24-0014 rolling. The [recorded trial](../fixtures/captures/vyos/bridgeisolation/trial-1.json) checked both bridge members after each change and sent one ping per direction.

| Bridge configuration | A to B | B to A |
| --- | --- | --- |
| Neither member isolated | Passed | Passed |
| Only eth0 isolated | Passed | Passed |
| Both isolated | Blocked | Blocked |
| Isolation removed | Passed | Passed |

The result covers this IPv4 ping test in a software bridge. Verify IPv6, multicast, traffic under load and physical switches separately.

## VyOS bridge IP settings

A bridge may block direct Ethernet frames between clients while a gateway
answers on behalf of another host. Check both paths before depending on
isolation. VyOS documents [local proxy ARP](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html)
as a separate setting from ordinary proxy ARP.

```text
set interfaces bridge br70 address 192.0.2.1/24
set interfaces bridge br70 member interface eth0 isolated
set interfaces bridge br70 member interface eth1 isolated
set interfaces bridge br70 ip proxy-arp-pvlan
```

The address and the two member settings form the [starting configuration](../lab/vyos/bridgeproxy/candidate.set).
Rosetta flags a routed path for review when the bridge has isolated members
and local proxy ARP. It keeps `ip enable-proxy-arp` separate. Each bridge
and each VLAN interface can also carry its own ARP accept, announce and ignore
settings and IPv4 or IPv6 [source validation](urpf.md). An explicit
`disable` survives conversion. These settings do not check DHCP leases.

In the [first VyOS run](../fixtures/captures/vyos/bridgeproxy/trial-1.json)
both clients reached the gateway throughout. Neither reached its peer before
the change or after removing it. While local proxy ARP was enabled only
the second of the two pings reached its peer. One ping in each direction
could not establish steady-state behavior.

In the [repeat trial](../fixtures/captures/vyos/bridgeproxy/trial-2.json)
we cleared the clients' neighbor caches at each change, then sent three
pairs of pings, reversing the order for the last pair.

| Local proxy ARP | Pings between clients delivered | Pings to gateway delivered | Clients that learned the bridge MAC for their peer |
| --- | ---: | ---: | ---: |
| Off | 0 of 6 | 6 of 6 | 0 of 2 |
| On | 5 of 6 | 6 of 6 | 2 of 2 |
| Removed | 0 of 6 | 6 of 6 | 0 of 2 |

The first ping from A to B with local proxy ARP enabled still failed.
The [lab procedure](../lab/vyos/bridgeproxy/README.md) keeps that mismatch
in the result. Both clients then reached each other through the gateway.
If customers must stay separated, verify the gateway's forwarding policy
as well as the bridge ports. This test covers IPv4 on the tested VyOS
software bridge.

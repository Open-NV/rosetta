# Ethernet DHCP and IPv6 address configuration

Rosetta records the **request** under `interfaces/interface/config/address-client`.
The list of static prefixes remains separate. A saved command cannot establish
a lease, a learned gateway, DNS availability or the route installed at renewal.
DHCP requests keep an explicit operational review item. The source profile
is required so a render cannot transfer a client to another dialect silently.

| Profile and reference | Forms in the regression corpus | Scope to check |
|---|---|---|
| [IOS IPv4](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-mt/dhcp-15-mt-book/config-dhcp-client.html) and [IPv6](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_05.html) | `ip address dhcp`, `ipv6 address dhcp`, optional `rapid-commit` on IPv6 | Routed Ethernet. Test server compatibility and the return path. |
| [Autonomous XE IPv4](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-addressing/ip-addressing/m_config-dhcp-client-xe.pdf#page=7) and [IPv6](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-xe-3se-3850-cr-book.pdf#page=49) | Independent IPv4 and IPv6 requests, including Rapid Commit | Confirm server support and route preference on the target train. |
| [Managed XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) | `ip address dhcp` on Ethernet in a CLI template | The candidate needs Manager preview and deployment. The vEdge VPN command tree and controller JSON have distinct syntax. |
| [Nexus 9000 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) | IPv4, IPv6 and dual stack on physical Ethernet, mgmt0 and SVI | The IPv6 form requires `ipv6 address use-link-local-only` before `ipv6 address dhcp`. No Layer 3 subinterfaces or DHCP relay on the same switch. Verify line card support. |
| [IOS XR management](https://www.cisco.com/c/en/us/td/docs/optical/ncs1010/system-setup-install/system-setup-software-install-guide.pdf#page=128) and [NCS 540 25.x](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/25xx/b-ip-addresses-cg-25xx-ncs540/implementing-dhcp.html) | `ipv4 address dhcp` and `ipv6 address dhcp` | Restrict to management Ethernet and documented BVI cases. Determine the applicable interface and SKU before committing. |
| [Arista Ethernet WAN example](https://www.arista.com/assets/data/pdf/microsoft-entra-internet-access-with-arista-cv-pathfinder.pdf#page=8) | `no switchport` and `ip address dhcp` on Ethernet1 | [cEOSarm-lab 4.35.8M](../fixtures/captures/eos/dhcp-client/trial-1.json) retained all four expected lines. There was no DHCP server or uplink. |
| [Community SONiC](https://github.com/sonic-net/SONiC/blob/master/doc/ztp/ztp.md) | No general front-panel DHCP client mapping verified | A management lease or provisioning process cannot establish a portable CONFIG_DB address setting. |
| [VyOS rolling](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) | `address dhcp` and `address dhcpv6` on Ethernet and 802.1Q VIFs | The model preserves combinations with static addresses. Verify source selection, prefix delegation and route ownership separately. |

The [client tests](../tests/opennv/test_address_client.py) cover the native
forms, conflicting port modes, duplicate requests, family prerequisites,
cross-profile rejection and missing review conditions. Same-family static and
dynamic combinations outside VyOS remain unqualified. An unmodeled option
requires a new test before it can be rendered safely.

## Translate a request through OpenConfig

[Move a VyOS DHCP client to EOS](openconfig.md#move-a-dhcp-client-from-vyos-to-eos) shows the command, JSON field and target configuration. The [conversion tests](../tests/opennv/test_openconfig_dhcp.py) check seven OS profiles. They also verify that Rosetta stops on the [Rapid Commit option saved by IOS XE](../fixtures/captures/iosxe/c8000v-handoff/trial-1/selected.cfg). Reducing that request to a simple on/off setting would change its meaning.

## IPv6 autoconfiguration on IOS and standalone IOS XE

On routed Ethernet, `ipv6 enable` turns on IPv6 processing and configures a link-local address. `ipv6 address autoconfig` uses advertised prefixes to build addresses. The optional `default` keyword requests a default route through the selected router. Rosetta keeps these settings separate from DHCPv6, including when the same port receives IPv4 over DHCP.

The [Cisco IPv6 command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-i1.html) warns that `no ipv6 address autoconfig` can remove all IPv6 addresses on the interface. Rosetta preserves an explicit removal, flags it for review, and rejects mixed removal and address assignment in the same configuration. Treat `no ipv6 enable` and an omitted command as different inputs.

The [IR800 examples](ios-ir800.md) use both IPv6 commands on the internal guest link. The [offline tests](../tests/opennv/test_address_client.py) distinguish a configured request from actual receipt of an advertisement. Verify learned addresses, route preference and behavior when the advertised router disappears on the target release.

## Replaying the cEOS case

With the other guests off, run `bash lab/eos/run.sh campaign-dhcp-client`.
The [fixed plan](../lab/eos/campaign/dhcp-client-v1.json) has one Ethernet
port on a network-isolated guest. Compare the sanitized evidence with
`python lab/eos/campaign/validate_report.py fixtures/captures/eos/dhcp-client/trial-1.json`.
That first trial checked whether EOS saved the request.

### Verify address acquisition and withdrawal

In a separate run, cEOSarm-lab 4.35.8M received two different addresses after we applied the [translated commands](../examples/eos-dhcp.cfg) twice. A synthetic DHCP server ran on the private end of Ethernet2. It sent one offer and one acknowledgment per request. We checked the address and route twice at each step.

| Action on Ethernet2 | IPv4 address | Connected route to `192.0.2.0/24` |
|---|---|---|
| Start with a routed port | None | Absent |
| Apply the translated request | `192.0.2.10/24` | Present |
| Clear the address | None | Absent |
| Apply the same request again | `192.0.2.20/24` | Present |
| Clear the address again | None | Absent |

Run `bash lab/eos/run.sh client-lease` with other guests stopped to repeat the trial on a fresh isolated switch. The setup enables routing and brings the port up. The test uses `no ip address` to clear the dedicated lab port. This can remove an existing address on a live network.

The [saved results](../fixtures/captures/eos/client-lease/observations.json) and [image and script versions](../fixtures/captures/eos/client-lease/provenance.json) support [offline replay](../tests/opennv/test_eos_client_lease.py). These checks leave renewal, server-side release, traffic forwarding, restart and physical ports open.

For forwarding DHCP requests on behalf of other clients, see the separate
[IPv4](../lab/vyos/relayedge/README.md) and [dual-stack relay](../lab/vyos/relaydual/README.md)
trials. The [DHCPv4 packet trial](../lab/vyos/relayprobe/README.md) tests the client and server paths separately. A Nexus relay destination is an external server address. It supplies
no evidence of a local server pool.

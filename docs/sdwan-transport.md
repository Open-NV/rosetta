# Managed IOS XE transport and probes

These models describe offline Cisco Catalyst SD-WAN edge configuration. They do not enter controller mode, enroll devices, apply templates or change a running overlay. Manager and the control components must support the chosen release and commands. Always inspect the effective, merged configuration in the correct device and site context.

| Context | Modeled settings | Scope of the offline check |
|---|---|---|
| [System](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html) | System IP, site, hostname, organization, Validator, overlay ID, controller group list, session rate and count limits, port hopping and offset | Ordered group IDs are preserved. The group count needs a controller topology and effective connection limits to validate. |
| [Transport tunnel](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html) | Color, carrier, GRE and IPsec encapsulations and their weights, bind, per-service toggles, hello timers, NAT refresh, connection limit, Manager preference, port hopping, low-bandwidth and last-resort controls | When both hello timers are present, tolerance in seconds must cover at least twice the interval in milliseconds. An omitted value may come from an existing device or template. |
| [BFD color](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bfd-commands.html) | Color-specific interval and path MTU discovery | Each color has its own timer and explicit discovery state. These settings remain independent from transport control hellos. |
| [OMP](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) | Address-family advertisements, graceful restart, shutdown, ECMP and sent paths | Installation and advertisement limits are distinct. Values above 16 for sent paths depend on release and architecture. The upper schema bound of 32 does not prove a specific cEdge can install or advertise that many routes. |
| [Endpoint tracker](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-tracker.html) | Static-route IPv4 probes, optional TCP or UDP port, threshold, multiplier, interval and matching track object | A tracker needs an endpoint. A track object in this subset needs a matching tracker definition. Route attachment and actual probe state are separate checks. |

## Implicit transport ACLs

Each tunnel retains an independent list of explicit service choices. An omitted entry has unknown effective state. The parser rejects conflicting entries and combinations of positive `allow-service all` with specific settings. Check Manager preview, on-device ACL ordering and actual traffic from both approved and unapproved sources. An explicit ACL can change the outcome. Permitting BFD or OSPF in this block does not configure routing or overlay sessions.

* [Cisco's qualified command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.pdf#page=3) covers BFD, BGP, DHCP, DNS, HTTPS, ICMP, NETCONF, NTP, OSPF, SSHD and STUN. It limits the scope of `all` on Controllers from 17.16.1a. Rosetta keeps the literal setting. It flags NTP and `all` for verification of system NTP server configuration.
* The [interface examples](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/system-interface/ios-xe-17/systems-interfaces-book-xe-sdwan/m-configuring-interfaces.pdf#page=21) include explicit NTP and STUN denials. The command reference restricts denials for DHCP, DNS, NTP and STUN. Rosetta preserves those statements and requires release-specific review.
* The [SNMP guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/snmp/snmp-book/m-snmp.html) demonstrates explicit SNMP enablement on an IOS XE transport even though the general command list omits it. Verify the target release and protect the management source path separately. Explicit permits for SNMP, HTTPS, NETCONF, SSHD or all services trigger an offline management review. The absence of a flag gives no assurance about defaults.

The [managed fixtures](../fixtures/research/iosxe_sdwan.json) use Ethernet underlays. These are synthetic fragments with no Manager preview, attachment, physical forwarding or service reachability evidence.

## Documentation conflict

The tracker reference lists an interval of 20 through 600 seconds. The examples in that chapter also use 10 seconds. The [managed qualification corpus](../fixtures/hardware/iosxe_sdwan.json) preserves the shorter examples as unverified assumptions with IDs ending in `tracking-ip` and `tracking-tcp`. Strict parsing follows the published range. [Independent vectors](../fixtures/typed/iosxe_sdwan.json) exercise 20, 60 and 600 seconds. Check both forms on a managed, release-matched lab edge and retain the Manager validation and device readback before widening the range.

## Evidence still needed

Verify continuity of management reachability and control connections through transport failures. Check BFD state and PMTU behavior independently, compare OMP send and install counts on both sides, then test tracker recovery and route withdrawal. Preserve a redacted Manager preview, validation response, post-attach running configuration and rollback result. A successful autonomous Catalyst 8000V boot cannot settle these checks.

## Manager CLI add-on bodies

The [Cisco CLI add-on guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/config-groups/configuration-group-guide/m-CLI-profile-config-group.html) warns that using a bang to exit submodes can cause deployment failures. Use the explicit add-on API when reviewing a configuration group. The ordinary translator produces running-configuration fragments.

```python
from opennv_rosetta import parse_cli_addon, render_cli_addon

candidate = parse_cli_addon("interface Loopback42\n description LAB SITE\nexit\n")
assert render_cli_addon(candidate).endswith("exit\n")
```

The API recognizes selected system, interface, VRF, BGP, route map, SD-WAN transport, OMP, BFD, tracker and global commands. Explicit mode exits determine the scope even without indentation. The parser rejects unbalanced bodies, unexpected top-level modes, transaction wrappers and bang delimiters. The renderer checks the result against the original model. It never uploads a profile. Check qualified commands and syntax for the target release, variable substitution, conflicting feature profile settings and the merged preview in Manager.

- The [17.x segmentation guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/segmentation/ios-xe-17/segmentation-book-xe/segmentation.pdf#page=12) includes service IDs through 65535. The [26.x routing guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=157) stops at 65530. This add-on profile accepts 1–511 and 513–65530. It permits references to the existing `Mgmt-intf` and rejects declaring it. The less restrictive running-configuration reader preserves `iosxe-sdwan-service-vrf-high` for comparison.
- The [system command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html) specifies a 5–60 minute upgrade confirmation window. The YANG leaf records that limit. A successful parse gives no evidence of successful upgrades or automatic recovery.
- [Add-on tests](../tests/opennv/test_cli_addon.py) cover both nested and flattened input, ambiguity, the confirmation window and management isolation. Controller acceptance remains unverified.

## Explicit route export

Under `sdwan` → `omp` → `address-family`, the model accepts positive
LISP, IS-IS and EIGRP advertisements for IPv4 and IPv6. The
[qualified OMP examples](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html)
also show `advertise ospf external` for IPv4. This implementation leaves
IPv6 OSPF external syntax and negation of these additions outside the
profile. Absence of an advertisement is preserved as absence.

The [redistribution guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/OMP-routing-protocol-ref/omp-route-redistribution.html)
distinguishes explicitly exported routes from defaults. These settings
cannot create LISP mappings, start an IGP or validate a service VPN.
Compare Manager preview and post-attachment state, then check permitted
and denied prefixes at a remote site, including withdrawal and rollback.

## Flow keys and transport EtherChannels

The [Catalyst SD-WAN IP reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html) documents independent IPv4 and IPv6 selections from 17.8.1a. The [interface reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) qualifies the transport EtherChannel selection for Manager CLI templates from 17.14.1a. This synthetic combination illustrates the separate scopes.

```text
port-channel load-balance-hash-algo sdwan
sdwan
 ip load-sharing algorithm ip-and-ports
 ipv6 load-sharing algorithm src-ip-only
```

Each family accepts `src-ip-only`, `src-dst-ip` or `ip-and-ports`. The model preserves an explicit default and leaves an omitted family unspecified. It never substitutes a vEdge command or a global CEF algorithm. A transport selector alone does not prove there are usable members. The [examples](../fixtures/research/iosxe_sdwan.json) still need a compatible Manager preview, attached cEdge readback and flows with varied endpoints and ports. Compare member utilization before and after failure, including a single flow that should stay on one path.

## Multiple encapsulations on a transport

[Cisco qualifies the tunnel encapsulation command](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html)
from IOS XE Catalyst SD-WAN 17.2.1v. A transport can use GRE and IPsec together.
Each has its own optional weight from 1 through 255. The default is 1.
An omitted weight and an explicitly configured 1 remain distinguishable.

The existing `encapsulation` leaf represents one unweighted encapsulation.
For one weighted choice or two choices, use `encapsulation-options` keyed
by `type`, with optional `weight` per entry. A type can appear only once.
The two representations are mutually exclusive.

The examples under `iosxe-sdwan-transport-encap-*` are device CLI fragments.
Before rollout, compare the Manager preview and effective running configuration.
Verify both transport locators, tunnel establishment and flow distribution
at equal preference. No Manager attachment or traffic distribution has been tested.

Merge updates each encapsulation by type. Adding GRE retains IPsec, and an
omitted weight keeps an existing explicit value. To remove an encapsulation
or reset its weight, review a complete replacement. The device checker
flags dual and weighted choices for TLOC and weight review.

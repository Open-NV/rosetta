# Chassis redundancy, failover and power

These examples are synthetic inputs for offline comparison. Before a change, identify the exact chassis, modules, software, licenses, interface map, control path and recovery procedure. A module shutdown or slice power change can remove working ports. A virtual switch change can require a reload. Keep the [hardware cases](../inventory/hardware.md) separate from evidence of a successful switchover.

## Supervisors and virtual switches

| Profile | Preserved intent | Physical checks |
|---|---|---|
| [IOS SSO](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/fundamentals/command/Cisco_IOS_Configuration_Fundamentals_Command_Reference.pdf#page=491) and [autonomous XE SSO](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/17-18/configuration_guide/ha/b_1718_ha_9400_cg/nonstop_forwarding_with_stateful_switchover.html) | Explicit `redundancy` with `mode sso` | Confirm dual supervisors, compatible images, synchronization and standby readiness. |
| [IOS VSS](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/virtual_switching_systems.html) | Virtual domain, local member, [member priorities](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup6T/15_5_sy_swcg_6T.pdf#page=117) and [standby timing](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-3SY/config_guide/sup6T/15_3_sy_swcg_6T/virtual_switching_systems.pdf#page=50) | Confirm distinct switch identity, link topology, activation timing and dual-active recovery. |
| [IOS XE StackWise Virtual](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/ha/svl/svl-configuration-guide/configuring_cisco_stackwise_virtual.html) | Domain 1–255, SVL link IDs and dedicated dual-active detection ports on physical Ethernet | Verify each port against the hardware table, speed, optics, cabling and supported detection method. |

The [StackWise tests](../tests/opennv/test_stackwise_ports.py) keep global domain 10 independent of link ID 1. They reject both link and dual-active detection roles on the same port. An EXEC election command such as `switch 2 priority 14` does not belong in a persistent IOS XE configuration. A VSS priority under an IOS virtual domain has separate semantics. For physical rings, [member provisioning and priority checks](stack-members.md) distinguish the IOS 3750-X global action from the 9300 EXEC action.

## Module power and process failures

| Profile | Scope and interpretation |
|---|---|
| [Nexus 9000](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/command-reference/config/b_n9k_config_commands_1051/m_p_cmds.html) | Retain the input-source or power-supply redundancy command and its polarity. Check installed supply capacity and independent feeds. |
| [Nexus 7000](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/system-management/command/reference/n7k_sm_cmd_ref/sm_cmd_p.pdf) | `poweroff module` disables the module. Its `no` form powers it on. The 1–18 parser range says nothing about populated slots. |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-switch-administration-commands) | Preserve linecard, fabric, supervisor and switchcard module numbers. Enabled, disabled and default are distinct. Resolve default behavior on the actual chassis. |
| [IOS XR transport NSR](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/711x/configuration/guide/b-ip-addresses-cg-ncs5500-711x/configuring-transports.pdf#page=2) | The global process-failure switchover setting is separate from [BGP NSR](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-bgp.html). BGP preserves `nsr disable`, `no nsr disable` and omission separately from graceful restart. |

[XR slice power saving](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/system_management/command/reference/b-system-managment-cr-asr9000/hardware-redundancy-and-node-administration-commands.html) belongs in admin configuration. The [dedicated API](../opennv_rosetta/xr_admin.py) handles a small subset for offline inspection.

```python
from opennv_rosetta import parse_xr_admin, render_xr_admin

candidate = parse_xr_admin("hw-module power saving location 0/1/CPU0 slice 1\n")
assert parse_xr_admin(render_xr_admin(candidate)) == candidate
```

This API accepts an explicit location ending in `CPU0`, slice 1–3 and the inverse form. It rejects duplicated assignments, mode changes and commits. Check which interfaces a slice controls and save their configurations before considering a power change. Rosetta never applies this operation.

## IOS XR ICCP and mLACP

The [ASR 9000 guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html) and [bundle command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/link-bundling-commands.html) describe the ICCP group, LDP neighbor, backbone monitoring, isolation delay and multichassis LACP identity. The typed parser accepts fragments. The following [pair](examples/redundancy/) represents a narrower, directly connected design.

```sh
rosetta check-pair iosxr docs/examples/redundancy/iosxr-left.cfg \
  docs/examples/redundancy/iosxr-right.cfg
```

* Both endpoints use a single enabled /30 or /31 routed Ethernet backbone. The local address is the LDP router ID and the peer's ICCP neighbor. LDP is enabled on the link.
* The peers share a group, system MAC and priority. Each has a distinct node ID. Matching Bundle-Ether IDs use the same bundle MAC on both ends and have explicit port priorities. Each bundle needs enough enabled active LACP members.
* The example uses 100 ms wait-while and 300 ms flap suppression. The pair check requires both and a strictly longer suppression interval. The profile caps each at 2000 ms. This is a conservative comparison policy. Check the exact platform limits before use.

The check rejects unmodeled services in the supplied design, including additional interfaces and first-hop gateway configuration. A backbone or bundle MTU must agree across the pair, as must the configured isolation delay, minimum active bandwidth and selected bundle timers. A bandwidth threshold on only one peer fails the comparison. Equal configured thresholds still require a check of the available port speeds and capacity under failure. Use isolated fragments for this check. Keep full-device validation and service-level testing separate.

The [regression suite](../tests/opennv/test_xr_iccp.py) checks inconsistent settings offline. On isolated hardware, confirm LDP reachability, ICCP state, partner negotiation and bundle capacity. Measure traffic loss during member failure, backbone isolation, recovery and a single chassis restart. Observe split-brain prevention and the return to steady state. [XR HSRP and VRRP candidates](xr-gateways.md) have a separate first-hop scope.

## Managed IOS XE firewall HA

The [Cisco firewall HA guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html) describes IOS XE Catalyst SD-WAN 17.15.1a and Manager 20.15.1. The [qualified parent commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-high-availability.html) `redundancy` and `application redundancy` can appear without a group. Rosetta records this scope with `application-enabled: true`, emits both exits in a Manager add-on and flags the missing groups for review. Pair qualification requires actual groups. Group rows remain subject to the strict checks below. Rosetta follows the documented group examples, including group-level `path-optimization`. Verify command placement in the Manager preview for the target release. Use `check-sdwan-pair` for the separate L2VPN workflow.

```sh
rosetta check-pair iosxe_sdwan docs/examples/redundancy/iosxe_sdwan-left.cfg \
  docs/examples/redundancy/iosxe_sdwan-right.cfg \
  --topology docs/examples/redundancy/iosxe_sdwan-topology.json
```

The [comparison](../tests/opennv/test_managed_ha_pair.py) uses explicit groups 1 and 2, with either or both present, and service VPNs 1–511 or 513–65530. Group IDs and upper bounds for tracking and control fields are local constraints for this profile. Check tracker objects and deployment-specific limits separately.

Peers need complementary initial roles, matching VPN sets, control protocol, data and control interfaces, tracker settings, diversion and preemption behavior. The comparison uses exact Ethernet labels for matching redundancy interface identifiers (RII). RII mappings belong on service interfaces, separate from the synchronization interfaces. All involved interfaces must be explicitly enabled. The example omits the real tracker definitions and platform provisioning.

Supply [the expected RII and tracker inventory](examples/redundancy/iosxe_sdwan-topology.json) independently of the device configurations. Both endpoints must agree with the complete expected mapping. This detects the same wrong port or tracker on both routers. Tracker keys are decimal object numbers. They are distinct from the group’s `track-enable` value. Without `--topology`, the comparison checks agreement between peers only.

Both checks return `passed_pair_checks`, issue codes and outstanding reviews. Confirm the real interface map, Manager delivery and synchronized firewall sessions in an onboarded lab. Verify continuity in both directions through a tracked failure, asymmetric return path, switchover and restoration before relying on the design.

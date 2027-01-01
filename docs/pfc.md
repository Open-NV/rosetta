# Priority Flow Control

For EOS application priorities, ETS and LLDP advertisements, see the [DCBX guide](eos-dcbx.md). The virtual switch advertised no enabled pause priority after the test request.

This subset models selected per-interface PFC settings for EOS, NX-OS, and IOS XR. PFC pauses selected traffic priorities. It is separate from the `ethernet` model's ordinary link-level pause settings.

| Profile | Mode | Priority rows |
| --- | --- | --- |
| EOS | `priority-flow-control on` when specified | `priority-flow-control priority <0-7> drop or no-drop` |
| NX-OS | `priority-flow-control mode auto`, `on` or `off` | Not represented here. No-drop CoS mapping belongs to a separate network-QoS policy. |
| IOS XR | `priority-flow-control mode on` | Not represented here. Hardware profiles and QoS policies are separate prerequisites. |

EOS syntax is documented in the [EOS 4.37.1F DCBX and Flow Control guide](https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control). The per-priority form is shown in DCBX context. Confirm the system's DCBX and queue mappings separately. NX-OS syntax and PFC modes are documented in the [Nexus 9000 NX-OS 10.7 QoS guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-priority-flow-control/configure-priority-flow-control_2.html). IOS XR interface syntax is documented in Cisco's [NCS 5500 interface guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/interfaces/26xx/configuration/guide/b-interfaces-hardware-component-cg-ncs5500-26xx/configuring-ethernet-interfaces.html) and the [Cisco 8000 PFC interface guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/modular-qos/modular-qos-config-cisco8000/wrapper-qos-pfc/configure-pfc-on-interfaces.html).

## What if the EOS configuration has only a priority?

```text
interface Ethernet1
   priority-flow-control priority 5 no-drop
```

The [Arista example](https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control) enables PFC separately. Rosetta keeps the priority and its disposition. It leaves the mode absent and reports `eos-pfc-enablement-unspecified` during device review. Writing the fragment back will never insert `priority-flow-control on`. Check the rest of the configuration before deciding whether to enable it.

In the [isolated cEOS trial](../fixtures/captures/eos/link/priority.json) the port description appeared at all eight steps. Neither PFC setting appeared, even with enablement first. Each attempt produced a warning that the hardware might lack support or that the forwarding agent might still be starting. The trial could not distinguish the two. The [earlier DCBX test](eos-dcbx.md) also saw no enabled priority in the advertisements. The priority-only input is a documentation-based fragment. Verify both command orders, priority counters, drop behavior and recovery on a supported port with a matching peer.

## Scope and hardware checks

The typed model is intentionally narrow. It does not represent DCBX negotiation details, QoS classification, no-drop network-QoS classes, watchdog behavior, buffer thresholds, line-card profiles, global commands, or port-channel members. On Cisco 8000, Cisco documents global and line-card PFC prerequisites, release-specific hardware support, and restrictions that vary by mode and system. An interface line by itself does not establish a complete configuration. Confirm the hardware, line-card profile, traffic-class mapping, peer configuration, and release-specific constraints before applying it.

The ordinary Ethernet pause model remains independent. Cisco's [NX-OS 10.7 link-level flow-control guidelines](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-link-level-flow-control/link-level-flow-control-guidelines-and-limitations.html) describe PFC and link-level flow control as mutually exclusive on an interface. `validate_pause_conflicts` rejects same-interface NX-OS configurations when PFC is `auto` or `on` and either pause direction is explicitly enabled. For EOS and IOS XR, this module makes no universal coexistence claim. Review the target release's interaction before combining settings.

Examples use physical interface names and synthetic priority values. The validator rejects duplicate interfaces and priorities, unsupported mode/profile combinations, malformed interfaces, priority values outside 0 through 7, and unsupported nested or global PFC commands. `render()` emits only modeled interface configuration. It does not imply that hardware accepts the configuration or forwards traffic losslessly.

The guides' verification commands include `show interfaces priority-flow-control` on EOS, `show interface priority-flow-control` on NX-OS, and `show controllers <interface> priority-flow-control` on IOS XR. Use those commands to verify the operational state separately.

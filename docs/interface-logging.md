# Interface link traps and logging

## Keep the two settings independent

These two commands are common on access ports. The first suppresses interface link notifications sent through SNMP. The second suppresses link event logging on that interface. Neither command shuts down the port.

```text
interface GigabitEthernet1/0/1
 description ACCESS
 no snmp trap link-status
 no logging event link-status
```

Rosetta reads these [IOS XE](../fixtures/common/iosxe.cfg) commands into two separate settings. The selected row under `opennv-rosetta:device/interface-logging/interface` looks like this.

```json
{
  "name": "GigabitEthernet1/0/1",
  "snmp-link-status": "disabled",
  "link-status": "disabled"
}
```

Omitting one command leaves its field absent. That preserves the distinction between an inherited setting and an explicit override. Rosetta checks both changes separately when comparing a configuration with device output. OpenConfig export rejects this extension to avoid dropping either setting.

| OS | SNMP suppression | Link logging suppression |
|---|---|---|
| [Cisco IOS and standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/snmp/command/nm-snmp-cr-book/nm-snmp-cr-s5.pdf#page=60) | `no snmp trap link-status` | `no logging event link-status` |
| [Managed XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-snmp-commands.html) | `no snmp trap link-status` | Same syntax as standalone XE is an offline assumption. Check the Manager preview. |
| [Nexus 9000](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x.pdf#page=311) | `no snmp trap link-status` | `no logging event port link-status` is the port command. Check global precedence below. |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-snmp) | `no snmp trap link-change` | `no logging event link-status` |
| [Cisco IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/b-system-monitoring-cr-cisco8k/logging_services_commands.pdf#page=19) | [`notification linkupdown disable`](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/command/b-general-administration-command-ios-xr-asr9000/m_yr_snmp.html) under `snmp-server interface` | `no logging events link-status` on a bundle or supported Ethernet subinterface |
| SONiC | No per-port override modeled | No per-port override modeled |
| VyOS | No per-port override modeled | No per-port override modeled |

The [earlier EOS command reference](https://www.arista.com/assets/data/docs/Manuals/EOS-4.17.2F-Manual.pdf#page=2189) uses `snmp trap link-status`. Rosetta retains that spelling if present. Global SNMP receiver settings, trap generation and interface overrides are separate. The interface parser rejects ambiguous duplicates and out-of-scope suffixes.

## IOS XR link alerts

In the [IOS XR example](../examples/iosxr-link-alerts.cfg), the router enables both trap types globally. The physical port suppresses its own notifications. On the bundle the configuration removes local trap suppression and turns off link event logging.

```text
snmp-server traps snmp linkup
snmp-server traps snmp linkdown
snmp-server interface tengige 0/0/1/0
 notification linkupdown disable
!
interface Bundle-Ether10
 description PARTNER
 no logging events link-status
!
snmp-server interface Bundle-Ether10
 no notification linkupdown disable
!
```

Rosetta writes the first port as `TenGigE0/0/1/0`. It stores `snmp-link-status` as `disabled` on that port and `default` on the bundle. The bundle also has `link-status` set to `disabled`. Leaving out an override omits its field. A trap-only section does not create a separate ordinary interface. [Global generation](snmp-notifications.md#ios-xr-link-traps) stays separate.

These are [documentation-based checks](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/command/b-general-administration-command-ios-xr-asr9000/m_yr_snmp.html). The [tests](../tests/opennv/test_xr_link_alerts.py) cover changes to each setting independently. Verify the interface defaults, command availability, returned settings and delivery to a receiver on your XR release. The local reset can disappear from a saved configuration. Rosetta preserves that difference for review. Interface subsets, removing an entire SNMP section and physical-port link logging are outside this example.

## What the devices returned

On [Catalyst 8000V IOS XE 17.18.5](../fixtures/captures/iosxe/c8000v-edge/README.md), GigabitEthernet1 returned `no snmp trap link-status` and GigabitEthernet2 returned `no logging event link-status`. The [recorded comparison](../tests/opennv/test_c8000v_edge.py) catches removal of either line. The first three runs checked configuration and NAT. The separate delivery trials below used a receiver on the second link.

On [cEOSarm 4.35.8M](../fixtures/captures/eos/interface-events/trial-1.json), Ethernet1 returned both suppression commands. Ethernet2 returned the requested SNMP setting and Ethernet3 the requested logging setting. This first trial collected only the requested lines.

Replay the [stored checks](../tests/opennv/test_common_link_alerts.py) with `python -m pytest -q tests/opennv/test_common_link_alerts.py`. To repeat the [isolated switch experiment](../lab/eos/README.md), use `bash lab/eos/run.sh campaign-interface-events`.

## Which alerts arrived on IOS XE?

On a [Catalyst 8000V running standalone IOS XE 17.18.5](../fixtures/captures/iosxe/c8000v-edge/README.md#ethernet-alert-delivery), the lab took GigabitEthernet1 down and up five times. A receiver reached through GigabitEthernet2 saw all ten control packets, including when both alerts were disabled.

| Settings on GigabitEthernet1 | SNMP traps | Link syslog | Line protocol syslog |
|---|---|---|---|
| Both enabled | Down and up | Down and up | Down and up |
| `no snmp trap link-status` only | None | Down and up | Down and up |
| `no logging event link-status` only | Down and up | None | None |
| Both disabled | None | None | None |
| Both enabled again | Down and up | Down and up | Down and up |

[Trial 7](../fixtures/captures/iosxe/c8000v-edge/trial-7/link-alerts.json) recorded six SNMP traps and twelve syslog messages. The initial link-down trap took 57.523 seconds. The lab allowed two minutes for that first change and 45 seconds for each of the other nine. Three earlier attempts had timing problems and remain in the record. These results cover one virtual router, one image and a private Ethernet receiver. Test the actual monitoring system, physical ports and managed configuration separately.

## Which alerts arrived on Arista EOS?

In the [delivery trial](../fixtures/captures/eos/interface-events/delivery-1.json), Rosetta read and rewrote the three port configurations. The lab applied them to a fresh cEOSarm 4.35.8M switch. It left Ethernet4 unchanged and took the far ends of four virtual Ethernet links down and back up together.

| Port | Setting during the change | SNMP linkDown and linkUp | Syslog down and up |
|---|---|---|---|
| Ethernet1 | Both disabled | Neither | Neither |
| Ethernet2 | SNMP link traps disabled | Neither | Both |
| Ethernet3 | Link logging disabled | Both | Neither |
| Ethernet4 | Unchanged | Both | Both |

Before the change and after restoring the defaults, all four ports sent both types of alert in each direction. The switch confirmed all 24 changes in link state. Two UDP receivers inside the switch counted 20 SNMPv2c link notifications and 20 `LINEPROTO-5-UPDOWN` messages. Each observation covered five seconds after the links changed. The check matches traps by interface index and logs by interface name. It excludes other notification types.

This verifies delivery to local receivers on this image. Physical transceivers, loss on the way to a remote collector and behavior on other releases still need testing.

Replay the saved observations and packet tests with `python -m pytest -q tests/opennv/test_eos_alerts.py tests/opennv/test_eos_alert_packets.py`. See the [isolated lab instructions](../lab/eos/README.md#check-link-notifications) to repeat the live test.

## Logging scopes

This projection covers the documented native settings that enable, disable, or
inherit link up and down event logging. It keeps global controls separate from
interface controls because the commands do not have identical scope on each
platform.

IOS and IOS XE support interface commands in an Ethernet stanza.

```text
interface GigabitEthernet1/0/1
 logging event link-status
```

The `no logging event link-status` form disables the interface setting. IOS and
IOS XE also expose global `default` and `boot` modes. The projection retains
those as separate global rows. Cisco's IOS command reference documents the
interface form, its `no` form, and the global `default` and `boot` forms. The
Catalyst 9300 IOS XE 17.15 command reference includes the interface `no` form
in a running configuration example. See the [IOS command reference](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/command/reference/cf_book/cf_l1.html)
and the [Catalyst 9300 IOS XE 17.15 system management reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/system_management_commands.html).

NX-OS separates a global setting from an interface port override. Global
`logging event link-status enable` overrides port-level configuration. Global
`default` restores the global default. Under an interface, `logging event port
link-status` enables the port event and the `default` suffix inherits the
global setting. Rosetta keeps all three port commands distinct. On NX-OS,
`disabled` records the port's `no` command. It cannot establish silence on
the wire, especially under global `enable`. Check the [global logging
rules](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x.pdf#page=187)
and the [Nexus 9000 NX-OS 10.6
command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_l_cmds.pdf).

The [EOS switch administration
reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)
describes the global form. The [third trial](../fixtures/captures/eos/fdb/trial-3.json)
confirmed that explicit global and Ethernet7 resets removed their
corresponding override from both running configuration samples.
The [first cEOS FDB trial](../fixtures/captures/eos/fdb/trial-1.json)
and [probe](../lab/eos/fdb/probe.py) show cEOSarm 4.35.8M accepted and
read back both `logging event link-status` and its interface `no` form twice.
That trial also read back `no logging event link-status global`. It demonstrates
command acceptance and configuration readback on that cEOS image. It does not
measure syslog delivery after an actual link transition or establish equivalent
behavior on physical EOS platforms.

## Open-NV integration

Use the normal public parser and translator to include these settings in a
complete device model.

```python
from opennv_rosetta import parse, translate

model = parse("eos", "logging event link-status global\ninterface Ethernet7\n logging event link-status\n")
native_again = translate("eos", model)
```

The typed data is stored at `opennv-rosetta:device/interface-logging`. Global
commands render in global configuration. Interface commands join the existing
interface stanza, so descriptions and other supported interface attributes
remain in that same stanza. `check_device()` includes a review issue for
link-status defaults and event delivery. Its round-trip result confirms typed
configuration equivalence, while delivery still requires platform verification.

The focused module API remains useful for isolated inspection. `project(profile,
text)` returns a profile-scoped dictionary or `None` when the input has no
supported link-status setting. `Projection(profile)` can consume statements
from `native.inspect`. `validate(data)` checks types, scope, platform-specific
modes, and duplicate settings. `render(profile, data)` emits the native command
form for that feature alone. The public device translator uses embedded helper
functions to merge interface lines with other modeled interface attributes.

The logging rows use `enabled` and `disabled` across the supported profiles.
EOS and NX-OS add `default` to inherit the global value. Global rows retain IOS and
IOS XE `default` and `boot`, NX-OS `enable` and `default`, and EOS `global`.
Global states retain `enabled` and `disabled`, with EOS also preserving the
`default` command.

The tests cover public parse, translate, device-check model round trips,
combined global and interface settings, shared interface stanzas, positive and
`no` forms, NX-OS inheritance, EOS default reset, duplicate settings,
malformed scope, and profile mismatches. Configuration acceptance alone does not prove emitted
messages reach the console, buffer, or a remote syslog collector. Verify event
generation, destination thresholds, buffering, and remote delivery separately
on the intended platform and release.

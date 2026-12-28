# Ethernet storm-control projection

`opennv_rosetta.storm_control` covers a deliberately narrow interface-child
subset for classic IOS, autonomous IOS XE, NX-OS, and EOS. It preserves each
configured traffic type, unit, rising threshold, optional falling threshold,
and interface action. The projection does not infer hardware enforcement,
counter behavior, platform ASIC scale, or the effect on actual traffic.

| Profile | Modeled native forms | Source and scope |
| --- | --- | --- |
| IOS | `storm-control {broadcast\|multicast\|unicast} level <percent> [<falling>]`; optional `pps`/`bps` levels; `storm-control action {trap\|shutdown}` | [Cisco IOS 15.2(8)E storm control](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst_microswitches/software/releases/15_2_8_e/configuration_guide/security/b_1528e_security_cms_cg/configuring_storm_control.html). Platform and release support vary. |
| IOS XE | Same interface-level Cisco forms, including separate traffic-kind thresholds | [Catalyst 9000 IOS XE 17 storm control](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/flowcontrol-stormcontrol/flow-control-and-storm-control-configuration-guide/m-storm-control.html). Cisco documents platform-specific exceptions; check the exact SKU/release. |
| NX-OS | `broadcast`, `multicast`, or `unicast` threshold using percent or PPS; optional interface action `trap` or `shutdown` | [Nexus 9000 NX-OS 10.6 storm control](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m_configuring_traffic_storm_control.pdf#page=8). Verify hardware behavior and rate granularity on the exact platform. |
| EOS | `broadcast`, `multicast`, or `unknown-unicast` threshold as percent or PPS | [EOS 4.37 Data Transfer](https://www.arista.com/en/um-eos/eos-data-transfer). A given traffic kind cannot mix percentage and PPS on one interface; this model stores one threshold per kind. |

Values retain the native unit. Percentages are not converted to rates, and
PPS/BPS values are never treated as interchangeable. Cisco falling thresholds
must not exceed rising thresholds. EOS does not expose the Cisco per-interface
`storm-control action` form; storm-control error-disable behavior is a separate
global setting and is outside this projection. `shutdown` is represented
because vendors document it as an interface action, but it can disable a port
when the threshold is crossed.

## API

`consume(profile, name, command, config)` consumes one native interface child
and updates `config["storm-control"]`. It returns `False` for unrelated
commands and raises `ConfigError` for malformed commands in this feature
family. The supported parent must be a physical Ethernet interface. The
`config` argument is the whole interface configuration object.

`validate(name, config)` validates that same full interface object.
`lines(profile, name, config)` returns unindented native interface child lines
and rejects profile mismatch. Threshold statement order is retained from the
input.

## Physical checks and observed limits

The [third cEOS trial](../fixtures/captures/eos/link/trial-3.json) reported both broadcast and unknown-unicast PPS commands unavailable on Ethernet3. Global error disablement, aggregate BUM settings, CPU controls, ASIC profiles and packet-counter behavior need separate coverage.

## SONiC CONFIG_DB

The [pinned model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-storm-control.yang) keys limits by physical port and traffic type. The native kbps field is a decimal string. The model accepts 0 through 100,000,000 and preserves the configured rate in kilobits per second. Both [broadcast](../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-storm-broadcast.json) and [unknown unicast and multicast](../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-storm-unknown.json) matched the VS database. Verify port references, actual hardware granularity and drop counters independently.

## IOS XR L2VPN attachment circuits

`opennv_rosetta.xr_storm.Projection` separately models IOS XR storm-control
statements below this exact hierarchy:

```text
l2vpn
 bridge group <name>
  bridge-domain <name>
   interface <physical-Ethernet-name>
    storm-control {broadcast|multicast|unknown-unicast} {pps|kbps} <rate>
```

The projection requires all four parent levels and rejects storm-control
commands in bridge-domain, pseudowire, neighbor, or unrelated contexts. It
currently models main physical Ethernet attachment circuits only. IOS XR 8000
documentation lists broadcast, multicast, and unknown-unicast thresholds;
the command reference gives 50–160000 pps and 100–1280000 kbps ranges. Cisco
notes that configured PPS is converted to kbps using an assumed 256-byte
packet size in hardware, so the persisted configuration and enforcement rate
are not equivalent. Scope and behavior vary by platform, line card, and
release; review the [IOS XR 8000 L2VPN guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/26xx/configuration/guide/b-l2vpn-cg-cisco8000-26xx.pdf#page=82)
and the [IOS XR 8000 storm-control command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/vpn/b-vpn-cr-cisco8000.pdf#page=79).

The XR YANG subtree belongs under `device.xr-storm`, separate from ordinary
interface `config`, because the native attachment point is inside the L2VPN
bridge-domain hierarchy. Rendering emits only the selected L2VPN group,
bridge-domain, physical attachment circuit, and its thresholds; it does not
add `commit`, hardware-profile commands, or operational checks.

# Typed QoS configuration

`opennv_rosetta.qos` projects a deliberately small part of native QoS CLI into
the profile-bound `device.qos` subtree. It covers class maps, policy maps,
selected class actions, service-policy attachments, and the EOS interface
trust and shaping settings represented by the examples. It does not claim that
a switch accepted the policy or that traffic received the requested treatment.

## Supported profile forms

| Profile | Typed native forms | Scope and caveats |
| --- | --- | --- |
| `ios` | Standard `class-map` / `policy-map`, DSCP, CoS or ACL matches, marking, policing, average shaping and input/output attachments, plus input control-plane attachment | IOS MQC syntax varies by release and platform. The model includes only the forms covered by its selected grammar. |
| `iosxe` | Standard MQC forms, marking, policing, average shaping, priority/bandwidth percentages and interface attachments | IOS XE feature support and rate limits depend on platform and release. This is not a general representation of hierarchical policies. |
| `iosxe_sdwan` | The selected cEdge MQC forms, including `priority percent`, and interface attachments | This is for IOS XE Catalyst SD-WAN cEdge CLI qualified for vManage CLI templates. It does not represent vEdge syntax or controller policy objects. Check the [qualified QoS command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html) for the target release. |
| `eos` | `class-map type qos`, `policy-map type quality-of-service`, ACL/DSCP/CoS matches, DSCP/CoS marking, the selected policer, interface `qos trust`, `shape rate`, and policy attachments | EOS QoS behavior and supported policy actions vary by switch chipset and interface. Review the [EOS QoS guide](https://www.arista.com/en/um-eos/eos-quality-of-service) and [traffic management guide](https://www.arista.com/en/um-eos/eos-traffic-management) for the target model and release. |
| `nxos` | `type qos` classification/marking/policing and `type queuing` bandwidth and min/max shaping policies, with typed class and interface attachments | QoS and queuing are separate policy types. ASIC, line-card, interface direction and release limitations apply. The model does not cover `network-qos`, system-wide policies, queue limits or every policer mode. See the [Nexus 9000 MQC guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/qos/cisco-nexus-9000-series-nx-os-quality-of-service-configuration-guide-106x/configuring-mqc.html), [policing guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-policing/policing-configurations.html), and [queuing guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/queuing-and-scheduling-configurations.html). |
| `iosxr` | Standard class/policy maps, selected DSCP/CoS/ACL matches, marking, priority level, average percentage shaping, policing and interface attachments | XR policy hierarchy, platform-specific QoS features, and hardware limits are not modeled. Consult the [ASR 9000 QoS guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/qos/configuration/b-qos-cg-asr9k-25xx/config-mod-qos-congestion-management.html) for the actual target. |

The current subset deliberately leaves out EOS transmit-queue/WRED and PFC
commands, NX-OS `network-qos` lossless/PFC and WRED policies, and other queue
or control-plane policy families. Those require additional platform-specific
types and hardware/resource checks. IOS XR `commit` is a configuration-session
operation. Keep it outside the persistent QoS candidate.

Numeric policer and shaper inputs are retained as decimal strings where the
YANG leaf is string-typed. The CLI parser validates numeric ranges before
creating those values. Percentages and priority levels are likewise range
checked and rendered in their source platform's syntax.

### Autonomous IOS XE Ethernet service policies

The [IOS XE EVC QoS guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-evc.html)
shows an EFP input policy matching CoS and a short `police 3000` command.
Rosetta stores the rate in bits per second and leaves burst size and actions
unspecified. Device checks flag those defaults for target review. An explicit
policer with conform and exceed actions remains explicit. Neither form
establishes burst rounding, conformance counters or forwarding behavior.

[Service instances](ios-ethernet-services.md) resolve input and output names
independently against policy maps. The ingress subset accepts marking and
policing and rejects queuing actions. Verify egress scheduling and port/EFP
coexistence against the exact chassis, line card and software train.

Autonomous IOS XE also accepts the explicit `police cir RATE bc BYTES`
form with conform and exceed actions on the same line or under the policer.
With an explicit burst the two actions are required. The typed model keeps
the rate in bits per second and the burst in bytes. When policies are
rendered together with Ethernet service instances, a single policer with a
byte burst and exactly those two actions uses the observed nested CIR syntax.
Standalone policies retain the positional rendering. Verify the spelling and
action combination for the intended device. The [packet policing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-policing.html)
and [device results](ios-ethernet-services.md#catalyst-8000v-readbacks)
describe the tested input variants. A rejected shorthand does not establish
a minimum supported rate across IOS XE hardware.

### Interface control traffic on managed IOS XE

The [17.9.1a qualified examples](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html)
show `control-plane input NAME` and `control-plane output NAME` under an
interface. The syntax table also shows a `service-policy` keyword. This model
follows the example spelling on GigabitEthernet and TenGigabitEthernet
ports and subinterfaces. It preserves interface, direction and policy name as
an `interface-control-plane` binding, separate from ordinary forwarding and
global control-plane policy. Names allow up to 40 characters, including the
example underscore and an assumed hyphen for the historical LAB-PUNT case.
Confirm punctuation, exact template syntax and the policy reference on the
target release. Inspect control packet counters and routing adjacencies under
a controlled load before relying on the attachment.

## Validation boundary

The typed validator checks the source profile, closed object shapes, unique
list keys, action and match kinds, value ranges, platform-specific policy
types, and duplicate bindings/actions. It also rejects an empty QoS container
and policy classes with no modeled action. The parent YANG container uses
presence semantics and requires the profile leaf.

Review the following dependencies before applying a candidate.

- Every non-`class-default` policy class must resolve to a class map of the
  right platform/type.
- Every ACL match must resolve to the appropriate ACL and address family.
- Every service-policy binding must resolve to a policy map with the same
  policy type.
- Every interface target must exist and support the selected policy direction,
  action, queue model and attachment point.
- Hardware/ASIC resource limits, policing/shaping granularity, link speed,
  hierarchy limits and release-specific support must be checked on the target.

The reference checker verifies the modeled links. Partial fixtures may omit referenced ACLs, interfaces or policies. Operational behavior requires a separate test on the target. The [EOS services trial](../fixtures/captures/eos/services/) recorded configured trust and shaping. See the [compatibility runs](../fixtures/captures/eos/compat/) for ACL classification limitations.

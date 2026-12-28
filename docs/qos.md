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

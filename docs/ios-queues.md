# IOS family Ethernet queue and WRED scope

The typed QoS model accepts selected WRED and queue policy commands for IOS,
IOS XE, and IOS XE Catalyst SD-WAN. It captures policy definitions and renders
those commands back to CLI. Verify ASIC programming, buffer sizing, queue mapping and congestion behavior on a target device.

The [Cisco IOS QoS command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos/command/qos-cr-book/Q_through_R.html) describes the selected `random-detect`, `random-detect dscp-based`, and
`random-detect precedence-based` policy class forms. IOS XE additionally models
Catalyst 9300 DSCP threshold percentages and DSCP queue-limit percentages. The
XE switch examples are wired Ethernet egress only. Cisco documents that queue
limits are egress-only on wired ports and that supported queue/threshold use is
platform dependent. WRED thresholds require DSCP-based mode in this model.
[Catalyst 9300 IOS XE 17.18 WRED guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/qos/b_1718_qos_9300_cg/configuring_weighted_random_early_detection.html)
and [QoS command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/qos_commands.html)
are the evidence for these forms.

Catalyst SD-WAN uses its qualified CLI policy command subset. The model keeps
that `iosxe_sdwan` profile separate. Use Manager preview to check the eligible WAN output queues. This profile accepts bare and precedence-based WRED. The Catalyst 9300 DSCP threshold and queue-limit forms remain outside that scope. See Cisco's [SD-WAN QoS policy
command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.pdf#page=13).

All examples are synthetic, Ethernet-only policy fragments. Validate exact
release, interface and ASIC capabilities before attachment. Hardware counters
and controlled traffic remain necessary for operational qualification. These
examples are not a platform support claim or a release certification.

The [autonomous XE examples](../fixtures/research/iosxe.json) include two DSCP threshold pairs in one class. Each pair is a separate ordered entry. The parser rejects repeated values, including a numeric DSCP and its named alias. Confirm whether other DSCP spellings and combinations apply to your release.

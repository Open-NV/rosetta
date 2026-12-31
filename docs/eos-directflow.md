# Arista EOS DirectFlow

DirectFlow lets an Arista switch match packets and apply actions in the forwarding chip. A rule can change a VLAN, mirror traffic, select an output or discard packets. Rosetta reads and writes persistent rules offline. **Hardware validation is still required.** Check the target switch, release, chip and access policies before using any rule.

## Try two overlapping rules

The [example](../examples/eos-directflow.cfg) leaves DirectFlow shut down. It contains two rules for ICMP packets entering Ethernet5. If activated on a compatible test switch, the higher priority rule should discard echo requests. The other rule should send the remaining ICMP packets to Ethernet6. The numbers 400 and 200 are priorities. The higher value wins.

```sh
rosetta parse eos examples/eos-directflow.cfg > directflow.json
rosetta translate eos directflow.json > regenerated.cfg
rosetta check-device eos examples/eos-directflow.cfg --readback regenerated.cfg
```

Expect `equivalent-model` and exit code 1. The final command compares two local files. It also reports `eos-directflow-hardware-and-policy-review-required` because the configuration contains forwarding rules. No traffic was sent.

Arista documents different priorities for ingress port filters, DirectFlow and routed access lists. Check the combined policy on the intended switch. If two rules have the same priority, Rosetta asks you to review overlap. It does not decide which packets match both. Read the [EOS 4.37.1F DirectFlow guide](https://www.arista.com/en/um-eos/eos-directflow) for rule processing, hardware interactions and command syntax.

## What Rosetta preserves

The [Rosetta YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) stores the settings under `eos-directflow`. They stay tied to EOS. Translating them to another operating system stops with an error.

| Setting | Supported examples |
|---|---|
| Rule | Unique name, priority, explicit persistence, idle and hard timeouts |
| Ingress | Ethernet or port channel, VLAN and mask, class of service, EtherType, source and destination MAC with optional mask |
| IPv4 | Source and destination addresses or prefixes, protocol, type of service, TCP and UDP ports, TCP flag, ICMP type and code |
| Action | Drop, single output port, CPU output, IPv4 next hop with optional VRF, ingress or egress mirror, MAC rewrite, VLAN, class of service, IP type of service and traffic class |

Each rule needs a match and an action. All the match conditions must hold together. Rosetta rejects ambiguous combinations, including IP addresses combined with transport ports, and preserves the difference between an omitted priority and an explicit zero. It emits a separate `exit` for each rule. It places an explicit shutdown before the definitions and an explicit enable after them. Existing switch state still matters when applying individual commands.

The current subset does not include IPv6 match syntax, interface ranges, arbitrary match combinations, anonymous catch-all rules or temporary `no persistent` flows. Temporary rules can affect traffic without appearing in the saved configuration. Automatic hardware acceleration and sampled flow telemetry are separate features.

## How to verify on hardware

The [five hardware cases](../inventory/hardware.md#eos-directflow-masked-source) use synthetic addresses. Their [source configurations](../fixtures/hardware/eos.json) include assumptions and expected checks. Each starts with DirectFlow disabled. Keep the test on isolated equipment with recovery access. Do not paste the shutdown command on a switch with active rules.

1. Record the EOS release, model, chip, available table space and the existing policy. Inspect `show directflow flows` for other rules.
2. Use dedicated ports, synthetic packets and a baseline capture. Check the two port roles and normal forwarding before enabling any test rule.
3. After activation in the lab, inspect `show directflow flows ECHO detail`. Confirm programming, input and action. Compare `show directflow flows ECHO counters` before and after the probes.
4. Send an echo request, an echo reply and a non-ICMP control. Repeat on an unselected input. Check which rule counted each packet and which ports received it. A missing reply alone cannot prove a hardware discard.
5. Restore the original settings, repeat the controls and confirm the test rules are gone. Check persistence only on a disposable switch approved for reload.

[Contribute a sanitized result](../CONTRIBUTING.md#share-a-production-example) with the model, release, selected rule, expected behavior and observed counter changes. Keep packet payloads and full configurations private.

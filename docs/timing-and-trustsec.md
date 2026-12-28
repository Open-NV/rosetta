# Physical timing and IOS XR tag propagation

These examples extend the [Rosetta YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) with three platform-specific containers. They preserve device intent for review. Each remains flagged in `check_device` even when readback matches. All eleven [hardware cases](../fixtures/hardware/) are synthetic, with source, scope, assumptions and a verification procedure.

## Managed IOS XE ordinary clock

The [Cisco Catalyst SD-WAN qualified CLI guide, page 934](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=934) gives this example for the PTP sync interval.

```text
ptp clock ordinary domain 0
 clock-port slave slaveport
  sync interval -4
```

`sdwan-ptp` accepts only this clock and the literal pair of port operands. Other names, roles, domains and nested command forms need independent evidence. The [six cases](../fixtures/hardware/iosxe_sdwan.json) exercise the documented example, both bounds (−6 and 4), zero, an explicit default (1) and omission. Omission preserves the absence of a configured value. The interval is a base-two exponent in seconds. For example, −4 corresponds to 16 sync messages per second.

Check the target release and timing-capable Ethernet port. Inspect the generated template and device-specific bindings in Manager. In an isolated lab compare preview, attachment, running state, persisted settings and rollback. Measure message cadence, timestamping, lock and behavior during reference loss. This example leaves SyncE, other PTP profiles and clock types open.

The [VyOS rolling NTP guide](https://docs.vyos.io/en/rolling/configuration/service/ntp.html#ntp-over-ptp) explicitly excludes native PTP. Its NTP-over-PTP feature encapsulates NTP packets for timestamping. SyncE applicability is unresolved, so the combined VyOS inventory cell remains open.

## EOS synchronous Ethernet

[Arista Ethernet Ports](https://www.arista.com/en/um-eos/eos-ethernet-ports) documents SyncE network options 1 and 2 and port-level source selection. The [EOS cases](../fixtures/hardware/eos.json) cover default priority, explicit priorities 1 and 255, a disabled candidate and a three-port topology. In the model, omission preserves the documented default behavior without inserting a priority. A disabled priority excludes that port from input selection. The port still has SyncE configured.

`eos-synce` requires one network option and at least one physical Ethernet participant. The renderer merges SyncE settings into the same interface stanza as the description and any modeled PTP settings. Check compatibility across the entire timing path. Confirm the source quality and `show sync-e selection` on each node. Remove and restore each reference in isolation to verify selection, holdover, lock and loop prevention.

## IOS XR on ASR 9000

The [Cisco command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/security/command/reference/b-system-security-cr-asr9k/b-system-security-cr-71x-asr9k_chapter_010.html) describes `hw-module cts-enable all` for ASR 9000 Enhanced Ethernet line cards. The [XR example](../fixtures/hardware/iosxr.json) sets only this chassis-wide control. The `xr-trustsec` model rejects negation, interface scope, duplicate activation and unsupported arguments. Omission leaves the setting unspecified.

Before activation, inventory every affected line card and review the maintenance and recovery procedure for that release. In a hardware lab, compare the running configuration with the documented controller diagnostics at each selected port. Capture tagged test frames at a peer to check propagation. Independently test security group assignment, exchange, authorization and enforcement. The global command alone cannot establish any of those outcomes.

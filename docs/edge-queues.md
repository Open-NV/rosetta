# IOS XR WRED and VyOS Ethernet descriptor rings

## IOS XR

Each `wred-dscp-threshold` action within a policy class contains an ordered list of `dscp-entry` values. A DSCP can appear once per action. Numeric and named aliases such as 10 and af11 denote the same value. Different DSCPs may have different thresholds in a single class. Rosetta retains the chosen DSCP spelling and emits an explicit packet unit when the command omits units.

Cisco's [ASR 9000 IOS XR 7.9.x QoS guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/qos/b-qos-cg-asr9k-79x.pdf#page=65) lists bytes, kbytes, mbytes, gbytes, ms, us and packets. The current model limits values to 2,097,151, requires matching units and requires the maximum to exceed the minimum. Check the line card and software release for effective limits. The [examples](../fixtures/research/iosxr.json) include default units, three drop precedences in one class, and explicit time and size thresholds. Validate queue attachment, active thresholds and drops under representative traffic.

## VyOS

The [pinned Ethernet definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_ethernet.xml.in#L198-L227) limits descriptor counts to 80–16,384. Check `ethtool -g` for each target NIC as described in the [VyOS Ethernet guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html#ring-buffer). The driver can impose a lower maximum.

[Two isolated virtio boots](../lab/vyos/rings/) confirmed a change from 256 descriptors to 128 in both directions. The [2,048-descriptor example](../fixtures/hardware/vyos.json) exceeds this virtual NIC's capacity and remains a physical test candidate. No loss, burst or throughput claim follows from descriptor counts alone.

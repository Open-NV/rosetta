# Ethernet egress queues on NX-OS and EOS

## Nexus WRED thresholds

Rosetta represents a minimum threshold, maximum threshold, common unit and optional drop probability as one `wred` action in a queuing policy class. Multiple classes retain their own thresholds. A second action in the same class is rejected. The model accepts packet, byte, kilobyte and megabyte thresholds and requires a larger maximum in the same unit. Explicit percentages are in the range 1–100. An omitted drop probability stays absent when Rosetta renders the policy.

The [Nexus 9000 NX-OS 10.7(x) guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configure-queuing-and-scheduling/congestion-avoidance-configurations.html) documents platform exceptions, including restrictions on explicit thresholds on N9300 switches. Treat 1–52,428,800 as a parser bound for this syntax. Verify effective units, hardware thresholds, tail-drop conflicts, the active queuing template and class names for the target ASIC. A switch can accept a policy definition before rejecting its attachment.

[Documented hardware example](../fixtures/hardware/nxos.json) · [Queue variations](../fixtures/research/nxos.json)

## EOS latency-based ECN

Each modeled Ethernet interface can have multiple transmit queues with distinct ECN delay thresholds. The model preserves the selected unit. Arista's [EOS 4.37.1F guide](https://www.arista.com/en/um-eos/eos-quality-of-service) gives ranges of 1–4,294 milliseconds and 1–4,294,967 microseconds. Queue selection depends on the port and switch.

The [three cEOS trials](../lab/eos/campaign-queues.md) stopped at the queue selectors. The two delay thresholds on Ethernet1 remain documentation-based. Confirm the programmed threshold, ECN marks, drops and latency on the intended hardware under load.

[Hardware example](../fixtures/hardware/eos.json) · [Single and multiple queue examples](../fixtures/research/eos.json)

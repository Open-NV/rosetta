# VyOS virtual Ethernet descriptor rings

Run `bash lab/vyos/run.sh rings` from the repository root after the [isolated ISO setup](../README.md). Only one disposable guest may occupy the lab. The experiment uses a single virtio Ethernet port connected to an internal hub without a host uplink.

The [candidate](candidate.set) applies a documentation prefix and requests 128 receive and transmit descriptors. Each boot records the driver values from `ethtool -g eth0` before and after commit. The [configuration readback](../../../fixtures/captures/vyos/rings/running-readback.set) and the driver observations are independent. Missing or ambiguous readings produce an unknown result.

| Observation | RX | TX |
|---|---:|---:|
| Reported device maximum | 256 | 256 |
| Before commit | 256 | 256 |
| After commit | 128 | 128 |

The first sanitizer refused an out-of-scope factory hostname. The [first capture](../../../fixtures/captures/vyos/rings/trial-1.json) was recovered from that same transcript after verifying the single unchanged hostname against the initial configuration. The [second capture](../../../fixtures/captures/vyos/rings/trial-2.json) came from a fresh boot and matched without intervention. The two captures share identical input and readback files. Hostnames, MAC addresses and raw console text are excluded from the export.

The [VyOS Ethernet guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html#ring-buffer) describes per-driver limits. A physical NIC, an ASIC queue and a virtual NIC can have different capabilities. Neither trial sent traffic, measured drops or verified latency.

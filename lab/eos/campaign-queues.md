# EOS transmit-queue trial

The [Arista QoS guide](https://www.arista.com/en/um-eos/eos-quality-of-service) describes latency-based ECN in the transmit queue context. The [two examples](campaign/queues-v3.json) target different queues on the same detached Ethernet port. They would configure delay thresholds of 33 milliseconds on queue 3 and 450 microseconds on queue 4.

On cEOSarm 4.35.8M, the runner entered Ethernet1 in both cases. Neither queue selector succeeded.

| Trial | Evidence | Result |
|---|---|---|
| [1](../../fixtures/captures/eos/queues/trial-1.json) | [Initial prompt check](campaign/queues-v1.json) | No expected queue prompt. The cause was unresolved. |
| [2](../../fixtures/captures/eos/queues/trial-2.json) | [Per-queue prompt check](campaign/queues-v2.json) | Both selectors reported unavailable and returned to Ethernet1 mode. |
| [3](../../fixtures/captures/eos/queues/trial-3.json) | [Bounded retry](campaign/queues-v3.json) | The same response persisted through six attempts per queue, 15 seconds apart. |

The delay commands remained unsent. These results apply only to this image and setup. To reproduce the third trial, follow the [isolated cEOS setup](README.md) and run `bash lab/eos/run.sh campaign-queues` with the lab slot free. An unsuccessful command produces a nonzero exit and a sanitized report. Keep the private session log outside Git.

On a switch that supports the feature, confirm the port and queue mapping, the programmed threshold and the active scheduler. Test an ECN-capable flow below and above the threshold and check congestion marks and drop counters separately.

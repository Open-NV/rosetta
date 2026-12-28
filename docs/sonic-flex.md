# SONiC counter polling

Rosetta maps `FLEX_COUNTER_TABLE` to `sonic-flex-counters/counter-group`, keyed by group name. The [pinned SONiC model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang) defines the permitted fields for each group. The source revision differs from the VS build. Check both against the deployed release.

| CONFIG_DB field | Typed field | Rules |
| --- | --- | --- |
| `FLEX_COUNTER_STATUS` | `enabled` | Explicit enable or disable |
| `FLEX_COUNTER_DELAY_STATUS` | `delayed` | Boolean string. Omitted for ICMP sessions |
| `POLL_INTERVAL` | `poll-ms` | Milliseconds. ICMP sessions accept 1,000 through 30,000. Debug, PFC watchdog, port rates and RIF rates do not take an interval |
| `BULK_CHUNK_SIZE` | `bulk-size` | PG drop, PG watermark, port, port buffer drop, queue and queue watermark only |

Omission preserves the absence of a field. Rendering emits numeric values as decimal strings and delay values as lowercase boolean strings. Unknown groups, empty settings and mismatched group fields fail validation.

The [30-case plan](../lab/sonic/campaign-flex-30.json) covers all 26 groups, both ICMP interval limits, queue delay and explicit disablement. [All 30 CONFIG_DB readbacks](../fixtures/captures/sonic/campaigns/sonic-flex-30/manifest.json) matched the supplied fields on VS. The [capture tests](../tests/opennv/test_sonic_capture.py) compare recorded values and source digests. [Model tests](../tests/opennv/test_sonic_flex_counter.py) check allowed combinations and invalid values.

To qualify a switch, record the ASIC, SAI and NOS versions. Confirm counter availability and changes under controlled traffic. Measure update intervals, CPU and memory under load, then repeat after a service restart and warm reboot. The VS test measures storage alone.

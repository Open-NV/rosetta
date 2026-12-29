# SONiC PFC watchdog

Rosetta maps explicit `PFC_WD` rows to `sonic-pfc-watchdog/row`. The [watchdog YANG module for the image revision](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-pfcwd.yang) defines the fields and limits. A watchdog monitors sustained pause conditions on lossless Ethernet queues. A wrong mitigation action can discard traffic or change forwarding during a storm.

## Example with one port and a global polling interval

```json
{
  "PFC_WD": {
    "GLOBAL": {"POLL_INTERVAL": "250", "BIG_RED_SWITCH": "disable"},
    "Ethernet4": {
      "action": "alert",
      "detection_time": "500",
      "restoration_time": "1000",
      "pfc_stat_history": "enable"
    }
  }
}
```

| CONFIG_DB field | Row | Typed representation |
|---|---|---|
| `POLL_INTERVAL` | GLOBAL | `poll-interval`, 100–1000 ms |
| `BIG_RED_SWITCH` | GLOBAL | `big-red-switch`, enable or disable |
| `action` | Ethernet port | drop, forward or alert |
| `detection_time` | Ethernet port | `detection-time`, 100–5000 ms |
| `restoration_time` | Ethernet port | `restoration-time`, 100–60000 ms |
| `pfc_stat_history` | Ethernet port | `pfc-stat-history`, enable or disable |

Rosetta preserves omitted values and renders timer values as decimal strings. With a GLOBAL row and any port timers present, supply an explicit polling interval. Each timer must be at least that long. Supply the full table for edits involving different rows. Resolve port references against the target PORT inventory. The [priority masks](sonic-paths.md#strict-qos-translation) and [buffer settings](sonic-buffers.md) are separate inputs.

**Enabling BIG_RED_SWITCH forces all ports into watchdog storm state.** Rosetta flags that configuration for review. The virtual lab left this toggle disabled or absent. The tests exercise the enabled value offline.

## What the lab checked

The [nine inputs](../lab/sonic/campaign-pfcwd-9.json) matched the selected fields and JSON types returned by the [SONiC VS database](../fixtures/captures/sonic/campaigns/sonic-pfcwd-9/manifest.json). The test includes a declared port, fragments with external port references, all three actions, independent priority masks and timer endpoints. Use the [lab instructions](../lab/sonic/README.md#pfc-watchdog-configuration) for local replay.

The archived [physical test case](../fixtures/hardware/sonic.json) uses Ethernet4, the drop action and 300 ms timers. In an isolated lossless fabric, confirm the configured action with `pfcwd show config`. Verify the priority and queue mappings on both peers, then measure unaffected traffic and per-queue counters before, during and after controlled pause traffic. Check the detection and recovery intervals, storm counters, packet delivery or loss, and whether service returns without a configuration change. Repeat for each action and compare with the [upstream test plan](https://github.com/sonic-net/SONiC/wiki/PFC-Watchdog-Test-Plan). None of the CONFIG_DB readbacks establishes daemon activation, persistence or ASIC behavior.

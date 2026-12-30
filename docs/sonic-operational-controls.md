# SONiC operational controls

`sonic-non-bgp-ops` models selected `COPP_GROUP`, `COPP_TRAP`, `CRM.Config`, `WARM_RESTART`, `ZTP.mode`, and `SRV6_MY_LOCATORS` fields. Fields absent from CONFIG_DB remain absent in the model and render. Although the upstream schemas define defaults for several of these fields, this profile does not materialize them.

## Packet exceptions

SONiC can direct selected packets to its control processor. A `COPP_TRAP` entry identifies those packets and can refer to a `COPP_GROUP` that limits their rate. This shortened example uses a single meter for two [path exceptions](sonic-icmp.md#routed-mtu-and-ttl-exceptions).

```json
{
  "COPP_GROUP": {
    "LAB_CPU": {
      "meter_type": "packets", "mode": "sr_tcm", "trap_action": "trap",
      "queue": "4", "cir": "600", "cbs": "600", "red_action": "drop"
    }
  },
  "COPP_TRAP": {
    "path_errors": {
      "trap_ids": "l3_mtu_error,ttl_error",
      "trap_group": "LAB_CPU", "always_enabled": "true"
    }
  }
}
```

The example values are for a disposable lab. Choose the CPU queue and rates for the target switch and account for other users of that queue.

Rosetta records a trap's ordered list of IDs, optional group and explicit activation flag. The [SONiC CoPP schema](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-copp.yang) defines the fields and group reference. The [SWSS configuration manager](https://github.com/sonic-net/sonic-swss/blob/master/cfgmgr/coppmgr.cpp) also consults feature state. An explicit false is distinct from omission and can still allow a running feature to install a trap.

Rosetta recognizes 42 names from the [SWSS trap map](https://github.com/sonic-net/sonic-swss/blob/master/orchagent/copporch.cpp). It rejects duplicate assignments and unknown IDs. The map is an implementation reference, and individual switches may support a subset. A missing group definition appears as an unresolved reference. A trap with no group field produces a separate warning. Check both before attaching the policy.

| Field | How Rosetta checks it |
|---|---|
| Queue and priority | Preserve explicit numbers. Verify the hardware range and queue ownership separately. |
| Committed rate and burst (`cir`, `cbs`) | A specified burst needs a positive rate and must be at least as large. The older VS readback with burst 100 and rate 1000 stays marked as a mismatch for review. |
| Peak rate (`pir`) | Requires two-rate mode and a positive committed rate. Peak must be at least committed. |
| Peak burst (`pbs`) | In single-rate or two-rate mode, check it against any explicit committed burst. |
| Color and actions | Preserve aware or blind mode and green, yellow and red actions. Storm mode excludes yellow action and peak burst. Check the actual ASIC action support. |

## What the virtual switch accepted

The [database comparison](../fixtures/captures/sonic/campaigns/sonic-copp-traps-16/manifest.json) returned all 16 cases exactly. The [installed validator](../fixtures/captures/sonic/copp-schema/trial-1/observations.json) accepted 15. Both tests used SONiC VS master.1318746-cbd805516.

The `sonic-copp-trap-host` example omitted the rate and burst. The [second run](../fixtures/captures/sonic/copp-schema/trial-2/observations.json) reproduced all 23 original results and checked nine variations. Adding a queue, a rate alone or a burst alone still failed. A positive rate and matching burst together passed with or without an explicit queue. Rosetta keeps incomplete input visible and warns on either omission.

The validator also accepted a fabricated ID in a deliberately invalid control because the schema declares `trap_ids` as text. Rosetta rejects that example. Those control cases were tested in memory only. See the [lab procedure](../lab/sonic/README.md#packet-exceptions) and [offline checks](../tests/opennv/test_sonic_copp_recordings.py).

The tests leave trap installation, actual rate enforcement, forwarding, full restart and recovery open. Check existing traps, per-queue drops, protocol health and restoration of the previous policy on an isolated switch.

## Other operational settings

CRM coverage is limited to `ipv4_route_threshold_type`, `ipv4_route_high_threshold`, and `ipv4_route_low_threshold`. Percentage thresholds must each remain below 100, and configured high must exceed low. Absolute `used` and `free` threshold values are represented as uint16 counts. Capacity and alert behavior are hardware dependent.

Warm restart coverage is the BGP row, including `bgp_timer` (1–3600 seconds) and `bgp_eoiu`. Restart compatibility, neighbor convergence and recovery need platform-level validation.

ZTP mode covers explicit `inband`, `ipv4`, `ipv6`, `out-of-band`, and `profile=active`. The upstream YANG only permits the `active` profile enum. An existing readback uses a string profile value (`LAB-BASE`); that exact legacy shape is retained with a schema-mismatch marker and device-check issue. No server URL, credentials, DHCP service, or external provisioning behavior is inferred.

SRv6 coverage is locator-only. `prefix` is an IPv6 address; block/node lengths range 1–128 and function/argument lengths range 0–128. The effective lengths, including upstream defaults for omitted fields, must total at most 128 bits. Omitted fields remain omitted on render. No local SID, endpoint behavior, VRF, routing protocol or dataplane capability is inferred.

Field names, types and constraints follow the pinned community schemas for [CoPP](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-copp.yang), [CRM](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang), [warm restart](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang), [ZTP](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ztp.yang), and [SRv6](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-srv6.yang). Docker VS readbacks demonstrate CONFIG_DB acceptance, not forwarding or control-plane behavior on a hardware platform.

# SONiC BGP prefix limits

## What the source establishes

At pinned build `cbd805516d447590cbfaa934ee0a444a66673b2f`, the SONiC BGP common YANG defines the address-family leaves `max_prefix_limit` as `uint32`, `max_prefix_warning_only` as boolean, `max_prefix_warning_threshold` as 1 through 100, and `max_prefix_restart_interval` as 1 through 65535 seconds. Its descriptions say the limit takes action, warning-only logs instead of tearing down the session, the threshold is a percentage, and restart is a delay before re-establishment after a limit shutdown. The grouping is used by both neighbor-AF and peer-group-AF tables. The model does not declare a `must` relationship between these leaves. [Pinned YANG source](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-bgp-common.yang)

The pinned source includes the legacy BGP configuration manager and the unified FRR configuration daemon. The management design lists corresponding FRR `maximum-prefix` options and says CONFIG_DB BGP data is converted to FRR configuration by config generation. These sources establish the pipeline and intended mapping. They do not prove that a particular installed image selected a framework, accepted each combination, or applied it successfully. [Pinned legacy BGP manager](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-bgpcfgd/bgpcfgd/managers_bgp.py), [pinned unified FRR config daemon](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py), [SONiC unified FRR management design](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_Design_Doc_Unified_FRR_Mgmt_Interface.md)

The local audit tests an offline Rosetta projection and thirteen saved readback captures. The [nine boundary checks](../fixtures/captures/sonic/campaigns/sonic-prefix-limits-9/manifest.json) cover one to 4,294,967,295 prefixes, the 1 and 100 percent endpoints, restart intervals of 1 and 65,535 seconds, omitted booleans and explicit true and false. These are storage checks with no route load. Three earlier captures use the generic BGP neighbor and address-family model. One uses the SONiC scoped-session and session-family model because another family attribute makes that peer SONiC-owned. The captures prove database serialization and readback for their specific rows and saved image provenance. They do not prove route counts, threshold alarms, teardown, timer expiry, recovery, or forwarding impact.

The pinned YANG permits a row with an interval and `max_prefix_warning_only` explicitly false. This explicit false is meaningful input and must survive projection. The audit rejects warning-only true combined with a restart interval because the current Rosetta control model treats those actions as conflicting. The captures do not establish daemon behavior for every optional-leaf combination. A stored row can also be accepted or read back without its intended FRR command being active.

## Synthetic CONFIG_DB example

This uncaptured example illustrates the storage shape. It has no deployment qualification.

```json
{
  "BGP_GLOBALS": {
    "default": {"local_asn": "64512", "router_id": "192.0.2.1"}
  },
  "BGP_NEIGHBOR": {
    "default|192.0.2.77": {"asn": "64513"}
  },
  "BGP_NEIGHBOR_AF": {
    "default|192.0.2.77|ipv4_unicast": {
      "admin_status": "up",
      "max_prefix_limit": "900",
      "max_prefix_warning_threshold": "80",
      "max_prefix_warning_only": "false",
      "max_prefix_restart_interval": "30"
    }
  }
}
```

The documented field meanings support interpreting this row as a 900-prefix AF limit, an 80 percent warning threshold, warning-only disabled, and a 30 second restart interval. The row alone cannot show whether the peer negotiated this AF, whether the count is reached, or whether the generated FRR configuration and live daemon state match it.

## Lab plan for untested combinations

Use an isolated virtual SONiC build matching the pinned source revision and record the image digest, FRR version, and FRR management mode. Keep the test peer and routes contained in the lab. Save CONFIG_DB before and after each case, generated FRR configuration, daemon logs, and `show bgp` state.

1. Start with the limit only. Confirm generated `maximum-prefix` syntax and read back the same AF row.
2. Add threshold only, then try threshold values 1 and 100. Verify warning timing around the computed percentage.
3. Add warning-only true with no threshold, then false with no threshold. Verify the effect at the limit and whether explicit false has the same daemon result as omission.
4. Add restart interval with warning-only omitted, then explicit false. Test the lower and upper accepted interval boundaries in separate runs and measure actual re-establishment delay after limit shutdown.
5. Add a threshold to the restart cases. Verify warning timing before the limit and shutdown/restart behavior at the limit.
6. Try warning-only true with an interval only as a negative compatibility probe. Record schema, management framework, and FRR responses separately. Do not infer supported semantics from CONFIG_DB acceptance.
7. Repeat representative cases under both supported BGP management modes if the image supports both. Compare neighbor-AF and peer-group-AF rows, including inheritance and an actual peer bound to the group.

Restore the original lab configuration after each run. Do not use a production peer to test threshold crossing or timer expiry.

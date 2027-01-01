# Does SONiC restore these BGP filters after restart?

**The packaged virtual switch saved the filters but did not activate them.** In two readings after restart, all seven CONFIG_DB tables matched the [input](../../../examples/sonic-bgp-filters.json). Both readings showed a running BGP process with no router, neighbor, prefix list or route-map lines. Starting the image’s routing manager and its required services explicitly in a separate guest caused the same stored settings to take effect.

[Compare saved and active filters offline](../../../docs/openconfig-bgp-filters.md#compare-saved-and-active-sonic-filters) · [Regression tests](../../../tests/opennv/test_sonic_bgp_startup.py)

## Three independent trials

We used one isolated Docker guest at a time on SONiC VS `master.1318746-cbd805516`. Each guest was removed before the next one started.

| Trial | What we did | What we observed |
|---|---|---|
| [Packaged startup](../../../fixtures/captures/sonic/bgp-startup/supervised/trial.json) | Started the packaged supervisor, sampled twice, staged the candidate in `/etc/sonic/config_db.json`, restarted the same guest and sampled twice again. | The supervisor ran `bgpcfgd` and `bgpd`. It had no registered `frrcfgd` service. No filters appeared in either post-restart sample. We did not attempt a peer session. |
| [Routing services](../../../fixtures/captures/sonic/bgp-startup/routing/trial.json) | Loaded the database before starting seven FRR daemons and the unmodified `frrcfgd` executable. | Starting from an empty running policy, all 32 expected lines appeared. Two live router ID changes reached FRR. Withdrawing and replacing the local networks removed and restored both permitted advertisements. |
| [Live policy change](../../../fixtures/captures/sonic/bgp-startup/export-hold/trial.json) | Repeated the second setup. After the traffic test, added two earlier deny rules in CONFIG_DB and then removed them. | The peer saw both permitted exports withdrawn and restored. Both local networks remained in each BGP table throughout the policy change. |

The [earlier handler experiment](../bgp_filters/README.md) delivered each row directly to a Python handler. The two routing service trials here used the manager’s own startup replay, database subscription and Unix socket proxy. They bypassed the switch supervisor. They do not establish that a switch using normal startup will apply the settings.

## Why the startup path matters

The [SONiC device metadata schema](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-device_metadata.yang) describes the restore setting. All three trials requested the same `DEVICE_METADATA|localhost` values.

```json
{
  "docker_routing_config_mode": "unified",
  "frr_mgmt_framework_config": "true",
  "use_template_render_for_restore": "false"
}
```

The [manager reads these settings](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py#L2431-L2445) and [replays stored tables in unified mode](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py#L2646-L2655) when template restore is disabled. The [proxy expects seven daemons](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py#L77-L94). The first trial demonstrates that saving metadata alone did not start that manager in this image. It cannot identify every reason the policy was missing or predict what a different build will do.

## Packet results

Each routing service trial used an isolated sender on Ethernet4 and a BGP peer on Ethernet0. The sender sent eight numbered UDP packets per destination per stage for each family. The receiver checked the source, destination, sequence number, trial identifier and a decrease of exactly one hop. Both trials gave the same counts. Each cell below combines IPv4 and IPv6 for **one** trial.

| Partner routes | Directly connected control | Allowed destination | Blocked destination |
|---|---:|---:|---:|
| Before advertisement | 16 / 16 | 0 / 16 | 0 / 16 |
| Advertised | 16 / 16 | 16 / 16 | 0 / 16 |
| Withdrawn | 16 / 16 | 0 / 16 | 0 / 16 |
| Restored | 16 / 16 | 16 / 16 | 0 / 16 |

The allowed destinations were `203.0.113.7` and `2001:db8:110::7`. The blocked destinations were `203.0.113.135` and `2001:db8:111::7`. Traffic crossed the Linux software router. This does not test a physical forwarding chip. The later outbound changes used actual BGP messages and local routing tables, with no additional traffic claims.

In the captures each route string records presence in the local BGP table in this order — permitted import, blocked import, permitted local export, blocked local export. The first routing trial changed `1011` to `1001` when the local network disappeared. The [temporary policy](../../../examples/sonic-bgp-hold-exports.json) left `1011` intact even though the peer received a withdrawal. The [expected decisions](../../../examples/bgp-routes-export-hold.json) and [running filters](../../../examples/sonic-bgp-hold-exports.active.txt) capture that difference.

## Reproduce

Run the regression tests without Docker from a development checkout.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_bgp_startup.py tests/opennv/test_sonic_bgp_traffic.py
```

For live trials, stop all network guests and use the [pinned image](../campaign-wan-6.json) in an isolated Docker lab. Use new output directories outside the checkout. Inspect each trial and confirm the guest is gone before starting the next. The supervised run needs one CPU, 3 GiB, virtual network capabilities and the tunnel device. The routing service runs use half a CPU, 512 MiB and disposable runtime directories. No trial requires an external network or host file mounts.

```sh
.venv/bin/python -m lab.sonic.bgp_startup.supervised ../sonic-supervised
.venv/bin/python -m lab.sonic.bgp_startup.replay ../sonic-routing
.venv/bin/python -m lab.sonic.bgp_startup.replay ../sonic-policy --hold-exports
```

The supervised command now exits with an error when either restart sample lacks the active rules. Expect that error with this image. Check both `complete_match` values under `stages.restart.samples` in `trial.json`. The recorded trial predates this exit check. The other commands check the active policy before starting peers. The [supervised](../../../fixtures/captures/sonic/bgp-startup/supervised/provenance.json), [routing](../../../fixtures/captures/sonic/bgp-startup/routing/provenance.json) and [policy change](../../../fixtures/captures/sonic/bgp-startup/export-hold/provenance.json) manifests identify the scripts and inputs used for each capture.

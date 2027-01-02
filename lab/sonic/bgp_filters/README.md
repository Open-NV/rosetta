# Check IPv4 and IPv6 route filters on SONiC VS

[What Rosetta translates](../../../docs/openconfig-bgp-filters.md#how-sonic-applies-the-filters) · [Input](../../../examples/sonic-bgp-filters.json) · [Captured result](../../../fixtures/captures/sonic/bgp-filters/trial-4/trial.json) · [Build and script versions](../../../fixtures/captures/sonic/bgp-filters/trial-4/provenance.json)

In trial 4, the partner sent two routes per family. SONiC accepted only the allowed route. Both local routes were in the BGP table, but the peer received only the allowed one. Each side withdrew and restored its allowed routes.

| Direction | Family | Allowed | Blocked |
|---|---|---|---|
| From partner | IPv4 | `203.0.113.0/25` | `203.0.113.128/25` |
| From partner | IPv6 | `2001:db8:110::/64` | `2001:db8:111::/64` |
| To partner | IPv4 | `198.51.100.0/25` | `198.51.100.128/25` |
| To partner | IPv6 | `2001:db8:210::/64` | `2001:db8:211::/64` |

## Replay without Docker

From the repository root with [Rosetta installed](../../../README.md#try-it-with-python-311-or-newer), run the following command.

```sh
.venv/bin/python -m lab.sonic.bgp_filters.report
```

The [input check](run.py) rebuilds the combined [VyOS example](../../vyos/filter_review/candidate.set) from the two IOS XE examples, then converts it through OpenConfig to SONiC. The result must match the approved input exactly. Rosetta checks references, converts back to OpenConfig and checks 24 route decisions offline. Eight of these decisions were exercised with live BGP sessions.

The [archived peer input](../../../fixtures/captures/sonic/bgp-filters/peer-input.json) preserves the original three source files, package markers and entry point as data. We recovered the sources from the [recorded revision](https://github.com/Open-NV/rosetta/commit/efe1699951684365fbc7f70bd62c4fa826e76f4a) and checked the individual hashes and the serialized input against the recorded trials. The offline check reads this snapshot without executing it. New runs use the current peer code.

The [replay](report.py) checks the seven stored tables, all 28 configuration calls, the running rules and the order of peer events. Each four-digit value in `routes` describes the presence of the allowed import, blocked import, allowed local route and blocked local route in that order. A value of `1011` means only the blocked import is missing. The [peer](../../vyos/bgp_transit/peer.py) rejects unexpected exports, including a blocked route that is later withdrawn.

## Repeat in one isolated guest

Use an isolated Docker lab with the [pinned SONiC VS image](../campaign-wan-6.json) already loaded. Stop other network OS guests first. The runner uses half a CPU and 512 MiB, creates no host mounts, disables external networking and removes its container on exit. It needs Linux capabilities to create the peer network namespace and virtual Ethernet pair. Use a new output directory outside the repository.

```sh
.venv/bin/python -m lab.sonic.bgp_filters.run ../sonic-filter-run
.venv/bin/python -m lab.sonic.bgp_filters.report ../sonic-filter-run/trial.json
```

The [guest](guest.py) starts Redis, zebra, mgmtd and bgpd. It loads the image's database mapping and sets `frr_mgmt_framework_config=true` and `docker_routing_config_mode=unified` on a disposable local metadata row. It writes the candidate with `sonic-cfggen`, reads it again and delivers those rows directly to the [packaged configuration handlers](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py#L1958-L1984) in their registered order. Their commands run through the local `vtysh` client. No filter commands are supplied by the test peer.

FRR reported an empty transaction when re-entering each route map. The capture preserves all six notes. The guest requires every expected match, prefix length, statement order and family binding in the running configuration before starting the peer. It then disables the BGP network import check and adds only the test networks for origination.

This bypasses normal boot, subscription delivery and the usual daemon proxy. We have no evidence here about automatic application after restart, hardware forwarding or packet delivery.

## Earlier attempts

Each of the first three attempts stopped before loading the BGP settings. The captures record zero configuration calls.

| Trial | Where it stopped | Change for the next run |
|---|---|---|
| [1](../../../fixtures/captures/sonic/bgp-filters/trial-1/trial.json) | Isolation check | Allow known inactive tunnel interfaces while still requiring only loopback up and no default route. |
| [2](../../../fixtures/captures/sonic/bgp-filters/trial-2/trial.json) | Database initialization | Copy the image's default database mapping into the empty runtime directory. |
| [3](../../../fixtures/captures/sonic/bgp-filters/trial-3/trial.json) | Routing framework initialization | Create the local device metadata row before starting the handlers. |

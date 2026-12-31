# Did SONiC restore RIP after a restart?

**RIP stayed stopped even when the rest of the routing software worked.** The [static route control](#static-route-control) confirmed that the same switch could install and replace a route, then remove it on the next restart. The switch preserved the separate RIP file without activating its settings.

## First two trials

We tested build `master.1318746-cbd805516` twice. Each trial used one isolated container and its packaged services. We sampled a clean start, saved the [untagged settings](../../../../docs/examples/extranet-sonic/config_db.json) and [RIPv2 file](../../../../docs/examples/extranet-sonic/frr.conf), then restarted that container. We replaced those settings with the [VLAN 217 settings](../../../../docs/examples/extranet-sonic/config_db-tagged.json) and [tagged routing file](../../../../docs/examples/extranet-sonic/frr-tagged.conf) before a second restart.

| Startup | Selected Linux IPv4 addresses | Saved FRR file | RIP services |
| --- | --- | --- | --- |
| Clean start | Neither lab address present | Absent | Stopped |
| First restart | Ethernet0 `192.0.2.2/30`, Ethernet4 `203.0.113.1/24` | Untagged, exact match | Stopped |
| Second restart | Ethernet0.217 `192.0.2.2/30`, Ethernet4 `203.0.113.1/24` | Tagged, exact match | Stopped |

The [first trial](../../../../fixtures/captures/sonic/rip/startup/observations.json) left the routing mode untouched. The [second trial](../../../../fixtures/captures/sonic/rip/startup/split-unified/observations.json) also saved [explicit metadata](../../../../docs/examples/extranet-sonic/split-unified.json) for a separately supplied integrated routing file. CONFIG_DB returned both values after both restarts. Neither trial started `ripd` or `ripngd`. We supplied IPv4 policy only.

## What failed in the first two trials

- The image disabled both RIP services in `/etc/frr/daemons`. Neither appeared in its supervisor configuration. The [VS build](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/platform/vs/docker-sonic-vs/Dockerfile.j2#L137-L175) renders this configuration from templates. The [FRR template](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/dockers/docker-fpm-frr/frr/supervisord/supervisord.conf.common.j2#L167-L173) selects a manager and [conditionally registers the file loader](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/dockers/docker-fpm-frr/frr/supervisord/supervisord.conf.common.j2#L230-L245). The installed configuration included `bgpcfgd` and lacked `vtysh_b`. Its checksum stayed the same.
- The routing service `zebra` exited even before staging either file. In the second trial its log entries mentioned privilege initialization, `Operation not permitted` and `CAP_SYS_ADMIN`. The guest lacked that capability. This limits what we can conclude about other SONiC installations. The log indicators cover the recent log, which can include earlier starts.
- Supervisor reported `mgmtd` running. Two repeat process scans in the second trial missed it. We kept both readings. Neither `show daemons` nor `show running-config` succeeded on any reading.

The [direct routing tests](../guard/README.md) established that the packaged processes could filter updates when started separately. This experiment measured startup only. It did not test a new container, a host reboot, packet forwarding, convergence or hardware.

## Static route control

We repeated the split-unified test with the Linux capability requested by the packaged routing service (`SYS_ADMIN`). We also added a [static route](static-control.json) via Ethernet4. The [SONiC manager](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-bgpcfgd/bgpcfgd/main.py#L108-L109) reads static routes from a separate table. This let us check working routing independently of RIP, without starting a daemon by hand.

The [completed trial](../../../../fixtures/captures/sonic/rip/startup/routing-control/observations.json) followed `198.51.100.128/25` across three restarts of one container. The [OpenConfig example](../../../../docs/static-routes.md#keep-a-gateway-on-the-right-ethernet-port) reproduces the first route and both Ethernet interfaces. The VLAN change affects Ethernet0. Ethernet4 remains the route’s exit port.

| Startup | Saved and CONFIG_DB | First routing check | Both later routing checks |
|---|---|---|---|
| Clean start | Absent | Absent | Absent |
| Plain Ethernet | 203.0.113.2 | Absent | 203.0.113.2 |
| VLAN 217 on Ethernet0 | 203.0.113.3 | Absent | 203.0.113.3 |
| Same VLAN, route removed | Absent | Absent | Absent |

Each routing check compared the active FRR configuration, the exact prefix selected by zebra and the Linux routing table. The captured labels `first` and `second` inside each path refer to the two gateways in the table. The route appeared after the initial check. Allow for convergence and query the active route before deciding that it failed. The sampled application database key `ROUTE_TABLE:198.51.100.128/25` was absent throughout. We did not test packet delivery or hardware forwarding.

The service queries succeeded on all twelve readings. `mgmtd`, `zebra`, `staticd` and `bgpd` answered. Neither RIP daemon responded. The active configuration contained neither a RIP section nor any of the three test prefix rules. Only RIPv2 was configured. The packaged supervisor also omitted `ospfd`, `ospf6d`, `isisd` and `pbrd`. This was a check of service registration. We supplied no configuration for those protocols.

An [earlier attempt](../../../../fixtures/captures/sonic/rip/startup/routing-control-incomplete/observations.json) recorded both gateways but stopped before the final restart. The test runner expected a different routing file name for the withdrawal stage even though only CONFIG_DB changed. It now verifies the file contents. Both guests were removed. The [completed](../../../../fixtures/captures/sonic/rip/startup/routing-control/provenance.json) and [incomplete](../../../../fixtures/captures/sonic/rip/startup/routing-control-incomplete/provenance.json) records identify the exact inputs and runner versions.

## Reproduce one trial at a time

Use a disposable lab host with Docker, the pinned local VS image, TUN and Rosetta installed. Stop other network OS guests first. Run from the repository root. Wait for the first command to finish and confirm that the guest was removed before starting the next.

```sh
python -m lab.sonic.rip.startup.run
python -m lab.sonic.rip.startup.run --split-unified
python -m lab.sonic.rip.startup.run --routing-control
```

The [runner](run.py) uses one CPU, 3 GiB of memory, NET_ADMIN and no external network or host volume. It creates internal Ethernet pairs, starts the packaged supervisor and waits for CONFIG_DB initialization and 32 mapped ports. The [worker](guest.py) samples twice, five seconds apart, on each start. It writes only the test guest’s startup files. The [VS startup script](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/platform/vs/docker-sonic-vs/start.sh#L57-L65) loads the saved switch configuration. No lab command starts routing processes directly.

Only `--routing-control` adds `SYS_ADMIN`. Use this mode on an isolated disposable lab host. The guest has its own network and process namespaces, no host mounts and no published ports. A third reading follows the second by 15 seconds. The [offline checks](../../../../tests/opennv/test_sonic_rip_startup.py) replay the stored results without Docker.

Each run prints a private output directory. A completed experiment can record a routing failure. The [original](../../../../fixtures/captures/sonic/rip/startup/provenance.json) and [explicit mode](../../../../fixtures/captures/sonic/rip/startup/split-unified/provenance.json) records cover the first two trials.

## Help verify a real switch

If you operate a SONiC distribution that supports RIP, [compare saved and active settings offline](../../../../docs/frr-rip.md#check-rip-after-a-restart) after a normally scheduled restart. Please [share a small sanitized example](../../../../CONTRIBUTING.md#share-a-production-example) with the distribution, release, routing mode and whether the filter still blocked unwanted routes. Keep full configurations and logs private.

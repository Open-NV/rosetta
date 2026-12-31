# Did SONiC restore RIP after a restart?

**RIP stayed stopped.** SONiC VS restored the port settings and addresses. The saved routing files matched the originals, but we could not confirm any active RIP settings. Both routing queries failed. We cannot infer an empty routing table from a failed query.

We tested build `master.1318746-cbd805516` twice. Each trial used one isolated container and its packaged services. We sampled a clean start, saved the [untagged settings](../../../../docs/examples/extranet-sonic/config_db.json) and [RIPv2 file](../../../../docs/examples/extranet-sonic/frr.conf), then restarted that container. We replaced those settings with the [VLAN 217 settings](../../../../docs/examples/extranet-sonic/config_db-tagged.json) and [tagged routing file](../../../../docs/examples/extranet-sonic/frr-tagged.conf) before a second restart.

| Startup | Selected Linux IPv4 addresses | Saved FRR file | RIP services |
| --- | --- | --- | --- |
| Clean start | Neither lab address present | Absent | Stopped |
| First restart | Ethernet0 `192.0.2.2/30`, Ethernet4 `203.0.113.1/24` | Untagged, exact match | Stopped |
| Second restart | Ethernet0.217 `192.0.2.2/30`, Ethernet4 `203.0.113.1/24` | Tagged, exact match | Stopped |

The [first trial](../../../../fixtures/captures/sonic/rip/startup/observations.json) left the routing mode untouched. The [second trial](../../../../fixtures/captures/sonic/rip/startup/split-unified/observations.json) also saved [explicit metadata](../../../../docs/examples/extranet-sonic/split-unified.json) for a separately supplied integrated routing file. CONFIG_DB returned both values after both restarts. Neither trial started `ripd` or `ripngd`. We supplied IPv4 policy only.

## What failed

- The image disabled both RIP services in `/etc/frr/daemons`. Neither appeared in its supervisor configuration. The [VS build](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/platform/vs/docker-sonic-vs/Dockerfile.j2#L137-L175) renders this configuration from templates. The [FRR template](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/dockers/docker-fpm-frr/frr/supervisord/supervisord.conf.common.j2#L167-L173) selects a manager and [conditionally registers the file loader](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/dockers/docker-fpm-frr/frr/supervisord/supervisord.conf.common.j2#L230-L245). The installed configuration included `bgpcfgd` and lacked `vtysh_b`. Its checksum stayed the same.
- The routing service `zebra` exited even before staging either file. In the second trial its log entries mentioned privilege initialization, `Operation not permitted` and `CAP_SYS_ADMIN`. The guest lacked that capability. This limits what we can conclude about other SONiC installations. The log indicators cover the recent log, which can include earlier starts.
- Supervisor reported `mgmtd` running. Two repeat process scans in the second trial missed it. We kept both readings. Neither `show daemons` nor `show running-config` succeeded on any reading.

The [direct routing tests](../guard/README.md) established that the packaged processes could filter updates when started separately. This experiment measured startup only. It did not test a new container, a host reboot, packet forwarding, convergence or hardware.

## Reproduce one trial at a time

Use a disposable lab host with Docker, the pinned local VS image, TUN and Rosetta installed. Stop other network OS guests first. Run from the repository root. Wait for the first command to finish and confirm that the guest was removed before starting the next.

```sh
python -m lab.sonic.rip.startup.run
python -m lab.sonic.rip.startup.run --split-unified
```

The [runner](run.py) uses one CPU, 3 GiB of memory, NET_ADMIN and no external network or host volume. It creates internal Ethernet pairs, starts the packaged supervisor and waits for CONFIG_DB initialization and 32 mapped ports. The [worker](guest.py) samples twice, five seconds apart, on each start. It writes only the test guest’s startup files. The [VS startup script](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/platform/vs/docker-sonic-vs/start.sh#L57-L65) loads the saved switch configuration. No lab command starts routing processes directly.

Each run prints a private output directory. A completed experiment can record a routing failure. Verify the results before interpreting them. The [original](../../../../fixtures/captures/sonic/rip/startup/provenance.json) and [explicit mode](../../../../fixtures/captures/sonic/rip/startup/split-unified/provenance.json) records pin their runner revisions and inputs. The later runner also records metadata and log indicators.

## Help verify a real switch

If you operate a SONiC distribution that supports RIP, [compare saved and active settings offline](../../../../docs/frr-rip.md#check-rip-after-a-restart) after a normally scheduled restart. Please [share a small sanitized example](../../../../CONTRIBUTING.md#share-a-production-example) with the distribution, release, routing mode and whether the filter still blocked unwanted routes. Keep full configurations and logs private.

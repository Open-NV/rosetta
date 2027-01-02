# Which routing settings survived a SONiC restart?

**All seven routing files survived. Only BGP responded.** We ran two trials on SONiC VS `master.1318746-cbd805516`. The switch showed both RIP sections in its running configuration. In the second trial, neither RIP process was running and neither expected UDP port was bound.

This result applies to the packaged supervisor on this image. A different SONiC distribution can start a different set of services. Check service state on the target before relying on its configuration.

## What changed

Each trial started one clean, isolated virtual switch. We staged the [switch database and seven routing files](../../../../examples/sonic-split/) in `split` mode and restarted the same guest. We then changed each routing file, left the database settings alone and restarted the guest again. We took two readings at every stage. Both guests were removed after use.

| Routing file | Change on the second restart | Result in both trials |
|---|---|---|
| `bgpd.conf` | Router ID changed from 192.0.2.2 to 192.0.2.254. Both peers changed from AS 64513 to 64514. | Both active BGP configurations matched. |
| `ripd.conf` and `ripngd.conf` | Update, timeout and garbage collection timers changed from 30/180/120 to 15/90/60 seconds. | Both sections appeared. Neither routing service responded. |
| `ospfd.conf` | Ethernet0 cost changed from 10 to 15. | The file persisted. No OSPF process responded. |
| `ospf6d.conf` | Ethernet0 cost changed from 30 to 45. | The file persisted. No OSPFv3 process responded. |
| `isisd.conf` | Level 2 metric changed from 30 to 45. | The file persisted. No IS-IS process responded. |
| `eigrpd.conf` | Autonomous system changed from 100 to 200. | The file persisted. No EIGRP process responded. |

The [first trial](../../../../fixtures/captures/sonic/split/startup/trial-1.json) verified service registration and responses, file contents and the selected BGP lines. The [second trial](../../../../fixtures/captures/sonic/split/startup/trial-2.json) also checked process names, UDP ports, both local BGP tables, peer settings and the selected RIP lines. After both restarts in each trial, all seven files passed `vtysh -C -f` without diagnostics. The switch database returned the requested routing mode, Ethernet settings and addresses.

The second trial found the following.

- The initial RIP and RIPng readbacks omitted `timers basic 30 180 120`. The changed readbacks included `timers basic 15 90 60` and matched the intended models. Both processes were absent. UDP 520 for IPv4 and UDP 521 for IPv6 remained unbound in the guest's network namespace.
- The IPv4 BGP table contained `203.0.113.0/24` and the IPv6 BGP table contained `2001:db8:34::/64`. Both neighbor entries showed the intended AS after each restart. The lab had no remote BGP speaker. No sessions came up.
- Zebra, the management service, the static routing service and BGP responded at every reading. The other six routing services were absent from the packaged supervisor configuration.

The [SONiC mode definition](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-device_metadata.yang#L75-L82) separates daemon files from integrated FRR configuration. The [previous integrated-file trial](../../rip/startup/README.md) used a different startup path. These trials leave remote route exchange, forwarding, a full host reboot, hardware behavior and direct CONFIG_DB support for the four missing routing topics open.

## Replay without Docker

Run these commands from the checkout with Rosetta installed.

```sh
dir=fixtures/captures/sonic/split/startup
python -m lab.sonic.split.startup.replay "$dir/trial-1.json"
python -m lab.sonic.split.startup.replay "$dir/trial-2.json"
```

A successful replay means the recorded outcomes, including missing services, agree with the test. See [how to check your own selected files](../../../../docs/sonic-split.md#check-after-a-restart).

## Run the virtual switch again

Use the [pinned SONiC VS image](../../README.md) already loaded in Docker. The [runner](run.py) checks the image and input fingerprints before starting a guest.

```sh
work=$(mktemp -d)
python -m lab.sonic.split.startup.run "$work/restart"
python -m lab.sonic.split.startup.replay "$work/restart/trial.json"
```

The guest uses one CPU, 3 GiB of memory, private Ethernet pairs, the TUN device, and the NET_ADMIN and SYS_ADMIN capabilities required by the lab setup and packaged routing service. It has no external network, host mounts or published ports. The [collector](guest.py) records selected lines from the fixed example and counts other lines. It does not save the full running configuration. Use this disposable lab procedure only with the reviewed image and synthetic inputs.

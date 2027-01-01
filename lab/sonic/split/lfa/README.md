# Testing an IS-IS backup path on SONiC VS

**Both routers found the backup path and used the longer route when the direct link failed.** During the first failure one IPv6 echo went unanswered. During the second, every echo returned. A calculated backup and successful pings after convergence cannot tell us how quickly a physical switch repaired the path.

## Replay the examples

Run these commands from the repository root with Rosetta installed. They use saved files and start no containers.

```sh
python -m tools.replay_snippets --platform sonic --feature 'IGP fast reroute'
rosetta parse-sonic-frr-routing lab/sonic/split/lfa/red.cfg > red-lfa.json
rosetta translate-sonic-frr-routing red-lfa.json
```

The [14 examples](../../../../fixtures/supplements/sonic-frr-isis-lfa.json) cover the three routers, two exclusions and nine variations using IPv4, IPv6 or both on physical, aggregated and tagged interfaces. Only the triangle and its exclusions were exercised live. The other nine examples are assumptions for review.

The [FRR 10.7 IS-IS guide](https://docs.frrouting.org/en/stable-10.7/isisd.html) describes a local loop-free alternate (LFA). Rosetta supports this level 2 setting on an active interface and one or more explicit exclusions. The following lines on Ethernet0 enable local repair and prevent Ethernet4 from being chosen as the backup.

```text
 isis fast-reroute lfa level-2
 isis fast-reroute lfa level-2 exclude interface Ethernet4
```

Rosetta preserves these values as `lfa-level2` and `lfa-exclude-interfaces` in its [FRR routing model](../../../../opennv_rosetta/yang/opennv-sonic-frr-routing.yang). The reader rejects a passive protected interface, a level 1 only process, exclusion of the protected port itself and unsupported LFA forms. Verify that excluded ports exist in your topology. The configuration alone does not identify the calculated alternate.

## What the live trials tested

[Red](red.cfg) and [blue](blue.cfg) connect directly over Ethernet0 with cost 30. Each connects over Ethernet4 to [green](green.cfg) with cost 20. Green forwards traffic between the two longer-path links. Each endpoint advertises a loopback with cost 10. The three routers use separate network namespaces and routing processes in one isolated guest.

| Stage | Active path to the other loopback | Backup reported by FRR |
|---|---|---|
| Protect Ethernet0 | Ethernet0, cost 40 | Ethernet4 via green |
| Exclude Ethernet4 | Ethernet0, cost 40 | None |
| Remove exclusion | Ethernet0, cost 40 | Ethernet4 via green |
| Disable red Ethernet0 | Ethernet4 via green, cost 50 | None |
| Restore link and IPv6 addresses | Ethernet0, cost 40 | Ethernet4 via green |

In both trials FRR printed a message saying there were no changes to commit when adding and removing the exclusion. The running configuration and calculated alternate both changed. The [checker](run.py) reports the message independently of both observations.

At each stage the guest compared FRR's selected route with Linux, checked the backup separately and repeated the route check around three echoes per direction and address family. All 120 echoes sent after the changes settled received replies across the two runs. The guest also sent a separate stream from red to blue at 150 ms intervals spanning the link failure.

| Live evidence | IPv4 replies during failure | IPv6 replies during failure |
|---|---:|---:|
| [First run](../../../../fixtures/captures/sonic/split/lfa/run-1.json) | 60/60 | 59/60 |
| [Repeat](../../../../fixtures/captures/sonic/split/lfa/run-2.json) | 60/60 | 60/60 |

The [run records](../../../../fixtures/captures/sonic/split/lfa/provenance.json) include input hashes, timing and findings. Both runs required reapplying the link-local and global IPv6 addresses on red Ethernet0 during restoration. The measurements cannot distinguish immediate local repair from a later route calculation. Hardware programming, node protection, remote LFA, TI-LFA, native SONiC configuration and reboot persistence remain open.

## Repeat the live test

With the [pinned image](../../README.md) available locally, run `python -m lab.sonic.split.lfa.run`. The launcher starts FRR 10.7.1 directly, enables forwarding only inside the disconnected guest and removes the guest on exit. The run uses half a CPU and 512 MiB of memory. It can run alongside the [EIGRP port check](../eigrp/README.md) in a separate container.

Exit code 1 records discrepancies including command messages or lost probes. Exit code 2 indicates an incomplete observation. Use `python -m pytest -q tests/opennv/test_sonic_frr_lfa_lab.py` to check the saved runs offline, including the observed discrepancies.

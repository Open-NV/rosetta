# EIGRP on two Ethernet links

**An extra path remained installed after its neighbor disappeared.** In [trial 5](../../../../fixtures/captures/sonic/split/eigrp/run-5.json) both routers again showed the original configuration and just the intended Ethernet0 neighbor. FRR and the Linux routing table still listed Ethernet4 as a second next hop to the remote loopback. The first check started just over 18 seconds after the change. Repeated checks around three pings in each direction agreed. A follow-up trial checked which link actually carried packets.

The [offline checker](../../../../docs/sonic-frr-eigrp.md) accepts the intended process, running settings, a neighbor table and the installed route. It flags this condition even if the configuration matches. A check without a route file leaves the next hops unverified.

## Which link carried the packets?

**Ethernet4 was still carrying traffic two minutes after rollback.** In [run 1](../../../../fixtures/captures/sonic/split/eigrp-paths/run-1.json) and [run 2](../../../../fixtures/captures/sonic/split/eigrp-paths/run-2.json), we selected the second network, marked its interface passive, then removed both settings. Each run started in a fresh guest. These observations are for each direction in each run.

| When we sampled | Neighbors | Installed paths | Arrived on Ethernet0 | Arrived on Ethernet4 |
|---|---|---|---:|---:|
| Original settings | Ethernet0 | Ethernet0 | 24 | 0 |
| Ethernet4 marked passive | Both | Both | 11 | 13 |
| 5, 18, 60 and 120 seconds after rollback, per sample | Ethernet0 | Both | 11 | 13 |

At each checkpoint each router sent one UDP packet from each of 24 synthetic loopback addresses to the peer's original loopback. The receiving socket recorded the incoming Ethernet interface for each sequence using Linux `IP_PKTINFO`. Both routers returned the same settings, peers and routes before and after their respective bursts. All 576 packets arrived. Each run reported a mismatch because traffic used a link we expected to be idle.

The clocks start after applying each change to both routers. The [records](../../../../fixtures/captures/sonic/split/eigrp-paths/provenance.json) include actual elapsed times for each sender. The first checker also flagged a harmless change in command order. Replaying both reports as structured settings removed those two false alarms. We have no observation beyond the last sample and cannot say when the route clears.

Run `python -m lab.sonic.split.eigrp.paths` to repeat the live check. Exit code 1 flags a discrepancy. Exit code 2 means the trial was incomplete. To replay just the stored measurements, run `python -m pytest -q tests/opennv/test_sonic_frr_eigrp_paths.py`.

## What happens after withdrawal?

**Removing the network left a second forwarding path even when we never configured a passive port.** Two fresh pairs ran at the same time. Each pair used two Ethernet links and two FRR instances in one isolated SONiC VS container. The first started from a [Cisco IOS file](red-ios.cfg) and the second endpoint from an [IOS XE file](blue-iosxe.cfg). Rosetta converted both to FRR. Neither Cisco OS ran in these trials.

| Check on each endpoint | [Passive trial](../../../../fixtures/captures/sonic/split/eigrp-recovery/passive.json) | [Both links active](../../../../fixtures/captures/sonic/split/eigrp-recovery/both-active.json) |
| --- | --- | --- |
| Original settings | 24 packets on Ethernet0 | 24 packets on Ethernet0 |
| Add the second network | Unexpected second neighbor | Expected second neighbor |
| Remove the second network | One neighbor, two installed paths | One neighbor, two installed paths |
| Packets received after removal | 11 on Ethernet0, 13 on Ethernet4 | 11 on Ethernet0, 13 on Ethernet4 |
| Remove the entire EIGRP process in the disposable lab | Route absent, daemon exited abnormally | Route absent, daemon exited abnormally |
| Start fresh routing processes and reload the original files | All 24 on Ethernet0 | All 24 on Ethernet0 |

Each traffic row describes one direction. Both directions gave the same counts. Both virtual links stayed up. The withdrawal samples started at least 18 seconds after the configuration change. The [earlier serial trials](../../../../fixtures/captures/sonic/split/eigrp-recovery/earlier.json) include an incomplete first attempt and a repeat that tracked the process exit.

**Keep production deployment blocked.** Removing the [FRR EIGRP process](https://docs.frrouting.org/en/latest/eigrpd.html) interrupted routing. All four EIGRP daemons in the parallel trials exited with status `-11`. The lab restarted the affected children before restoring the files. We have no evidence that a production system would recover automatically. These tests don't establish the cause of the exit, normal SONiC startup behavior, Cisco interoperability or transit forwarding.

### Repeat the comparison

Replay the archived observations offline with `python -m pytest -q tests/opennv/test_sonic_eigrp_recovery.py`. The [operator example](../../../../docs/sonic-frr-eigrp.md#compare-frr-and-linux-before-accepting-a-rollback) compares the saved neighbor table, FRR paths and Linux routes.

To run both isolated experiments on the pinned image, use `python -m lab.sonic.split.eigrp.recovery`. Each guest is capped at half a CPU and 512 MiB. The command prints measurements as JSON. Exit 1 reports discrepancies, including the unwanted path and process exits observed here. Exit 2 reports an incomplete guest measurement. The offline tests verify that Rosetta detects the recorded problems.

## What the image did

The isolated SONiC VS image contains FRR 10.7.1. EIGRP was disabled in its daemon settings. The [guest program](guest.py) started two independent instances of zebra, mgmtd and eigrpd inside private network namespaces. Each had an Ethernet0 address in 203.0.113.0/30, an Ethernet4 address in 203.0.113.4/30 and a separate 192.0.2.1 or 192.0.2.2 loopback. Both links stayed up. Only Ethernet0 was supposed to form neighbors.

| Stage | What was requested | Observed on both routers |
|---|---|---|
| Restricted | Select the loopback and Ethernet0 subnet | One neighbor and one installed next hop, both on Ethernet0 |
| Default | Make ports passive by default, exempt Ethernet0 and include both networks | The interactive default failed validation. The file command returned zero while reporting that it rejected the transaction. Both routers retained the original settings. |
| Explicit | Mark Ethernet4 passive by name and select its network | The named setting failed before selecting the network. In this disposable guest we tested the reverse order. The returned settings showed Ethernet4 as passive. Both ports nevertheless had neighbors and installed paths. |
| Restored | Remove the second network and its passive setting | The extra neighbor disappeared. The second installed path remained at both reads. |

All 24 loopback pings in trial 5 succeeded. The checks establish endpoint reachability. They do not establish which link carried each packet, switch hardware behavior, transit forwarding, boot persistence, CONFIG_DB support or interoperability with a live Cisco router. Avoid using the sequence as a deployment procedure.

## Reproduce the checks

Run these commands from the checkout with the [pinned VS image](../../README.md) available locally. Both use a temporary guest with no outside network, a read-only root, half a CPU and 512 MiB of memory. Each guest is removed after its run.

```sh
python -m lab.sonic.split.eigrp.syntax
python -m lab.sonic.split.eigrp.run
```

The [syntax check](syntax.py) accepted all [30 file examples](../../../../fixtures/supplements/sonic-frr-eigrp.json) and rejected two invalid controls. The [record](../../../../fixtures/captures/sonic/split/eigrp/syntax.json) includes a digest for each input. No protocol service starts in this step.

For the [live test](run.py), exit 0 means the measured expectations matched. Exit 1 means the comparison found a problem, as it did in trial 5. Exit 2 means the experiment stopped before completing its measurements. The launcher keeps raw command output private and returns selected lab values only. The [automated tests](../../../../tests/opennv/test_sonic_frr_eigrp.py) check that Rosetta reports the recorded problems.

| Earlier attempt | Why it stopped |
|---|---|
| [1](../../../../fixtures/captures/sonic/split/eigrp/run-1.json) | The combined interactive change returned an error. |
| [2](../../../../fixtures/captures/sonic/split/eigrp/run-2.json) | The individual default command failed validation. The strict reader also stopped at the file response. |
| [3](../../../../fixtures/captures/sonic/split/eigrp/run-3.json) | The file response showed a rejected transaction on both endpoints. The named setting then failed before the network was selected. |
| [4](../../../../fixtures/captures/sonic/split/eigrp/run-4.json) | Both peers used the requested passive port. The old check required every installed path to have a current neighbor and stopped during restoration. Trial 5 preserved both observations and reported the difference. |

The [image and runner records](../../../../fixtures/captures/sonic/split/eigrp/provenance.json) identify each revision. Offline tests compare the [IOS example](red-ios.cfg) and [IOS XE example](blue-iosxe.cfg) to the exact [first](red-frr.cfg) and [second](blue-frr.cfg) FRR inputs used here.

## Does the order of changes matter?

**Check the port that actually received each packet.** A ping can succeed while the wrong link carries traffic. The [saved trials](../../../../fixtures/captures/sonic/split/eigrp-withdrawal) start two FRR 10.7.1 peers inside each isolated SONiC VS guest. Rosetta converts a classic [IOS configuration](red-ios.cfg) and an autonomous [IOS XE configuration](blue-iosxe.cfg) into the two starting files. The lab runs FRR on both ends. A Cisco router, the SONiC database and physical switch hardware are outside this test.

Every pair starts with Ethernet0, adds Ethernet4, then changes one setting at a time on both ends. At each step the lab records the selected configuration, link state, neighbors, FRR and Linux routes, and which port received each of 24 numbered UDP packets per direction. The lab sends a ping every 0.2 seconds in both directions from before the first change until the last sample. Both links must have carried packets during the two-link control.

**All 6,243 pings succeeded in the seven-pair run. Five pairs still used the removed link at the final check.** The counts below give the number of packets out of 24 that arrived on that link, first from red, then from blue. The last wait starts after the temporary settings were removed, following an earlier eight-second sample. The first three tests waited two minutes and the other four waited 18 seconds.

| Trial | Order of changes after enabling both links | Final packets on the removed link |
|---|---|---|
| [limit](../../../../fixtures/captures/sonic/split/eigrp-withdrawal/limit.json) | Limit paths to one, remove the Ethernet4 network, restore the default | 0, 0 |
| [reverse](../../../../fixtures/captures/sonic/split/eigrp-withdrawal/reverse.json) | Limit paths to one, remove the Ethernet0 network, restore the default | 0, 0 |
| [late](../../../../fixtures/captures/sonic/split/eigrp-withdrawal/late.json) | Remove the Ethernet4 network, then set and clear the same limit | 13, 13 |
| [variance](../../../../fixtures/captures/sonic/split/eigrp-withdrawal/variance.json) | Set maximum paths and variance to two, remove the Ethernet4 network, clear both settings | 13, 13 |
| [delay](../../../../fixtures/captures/sonic/split/eigrp-withdrawal/delay.json) | Raise the delay on Ethernet4, remove its network, clear the delay | 13, 13 |
| [before](../../../../fixtures/captures/sonic/split/eigrp-withdrawal/before.json) | Shut Ethernet4, remove its network, restore the port | 13, 13 |
| [after](../../../../fixtures/captures/sonic/split/eigrp-withdrawal/after.json) | Remove the Ethernet4 network, shut the port, restore the port | 16, 13 |

**The one-path setting alone did not drain either link.** In both early-limit trials, eight seconds after FRR displayed `maximum-paths 1`, both tables still listed two installed paths and both ports still received traffic. Only after removing a network did the observed paths match the intended outcome. This is a lab finding. Keep automatic rollout blocked.

While Ethernet4 was shut, FRR counted an inactive path as installed and Linux reported only one path. Increasing delay produced a separate inactive entry with the address `0.100.0.0`. The restored port and delay settings looked correct even when traffic and neighbors disagreed. The variance trial used equal-cost links and cannot establish how unequal-cost paths behave.

The [earlier attempts](../../../../fixtures/captures/sonic/split/eigrp-withdrawal/earlier.json) include three first-run stops when the interface commands returned a diagnostic. The next run kept the exit status and presence of output, then checked both endpoints. The [device-only route](../../../../fixtures/captures/sonic/split/eigrp-withdrawal/direct.json) shows why a third path without a gateway must remain visible in the comparison.

### Replay without a guest

```sh
python -m lab.sonic.split.eigrp.withdraw_review
python -m pytest -q tests/opennv/test_sonic_eigrp_withdrawal.py
```

The first command reports the final packet counts by sender and any problems seen throughout the trial. A return code of 1 indicates an observed mismatch. The automated tests pass when Rosetta correctly detects those mismatches. Code 2 indicates incomplete or invalid measurements.

### Run fresh pairs

With the [pinned image](../../README.md) already in Docker, save the combined results outside the checkout and review them offline.

```sh
python -m lab.sonic.split.eigrp.withdraw > "$HOME/rosetta-withdrawal.json"
python -m lab.sonic.split.eigrp.withdraw_review "$HOME/rosetta-withdrawal.json"
```

The live command defaults to seven concurrent guests. Each gets half a CPU, 512 MiB, a read-only root, no external network and a separate name for cleanup. Use `--jobs 2` for a smaller machine or `--variant limit --variant late` to compare just two sequences. Recheck production behavior independently. These trials cannot prove uninterrupted forwarding between probes, behavior after restarting the switch or the effect of a global path limit on unrelated destinations.

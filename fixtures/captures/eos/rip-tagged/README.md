# Tagged RIPv2 on cEOSarm-lab 4.35.8M

**The default and PARTNER routing tables each passed seven RIPv2 checks.** The first three named-table attempts stopped before exchanging routes. [Trial 7](trial-7/observations.json) passed after we corrected the guest’s network permissions. Each run used a fresh, isolated cEOS container. A synthetic peer and a LAN endpoint used private virtual Ethernet links inside it.

The [configuration](../../../../lab/eos/rip/tagged/candidate.cfg) uses local unit 17 on **VLAN 410**. The partner on Ethernet2.17 offers two routes together. The inbound route map permits only `198.51.100.0/24`. The LAN on Ethernet3 is `203.0.113.0/24`. The outbound route map permits only that LAN. These are synthetic test networks. Both links participate in RIP in this isolated traffic experiment. For a real extranet, see the [narrower agreement checks](../../../../docs/ethernet-wan.md#eos-host-advertisements).

## Results

| Run | What changed | What happened |
|---|---|---|
| [1](trial-1.json) | Enabled IPv4 routing in PARTNER | All 25 selected lines matched. Neither endpoint resolved its gateway. The trial stopped before exchanging routes. |
| [2](trial-2.json) | Added global routing after eight checks | Both connected prefixes were absent from PARTNER in all eight checks before the change and eight more afterward. Neither endpoint resolved its gateway. |
| [3](trial-3.json) | Used the default routing table with the same ports, tags, policies and addresses | Both connected routes appeared. The [seven stages](#default-table-forwarding) matched the expected forwarding behavior. |
| [4](trial-4.json) | Enabled global routing first. Waited for PARTNER to report routing before assigning either port | Both ports reported up and assigned to PARTNER. Both reported IPv4 forwarding disabled. Eight checks found neither connected route. Neither endpoint resolved its gateway. |

[Trial 7](trial-7/provenance.json) repeated trial 4 with the same configuration, worker and image. The [updated lab setup](../../../../lab/eos/README.md#named-routing-tables) lets EOS initialize the new network namespace. Both links were forwarding in PARTNER. All seven selections and traffic counts matched the default control below. No test route appeared in the default table. The switch reported no recorded Ira termination or delayed restart. These trials do not test route leaking or physical forwarding.

## Default table forwarding

Each stage sent five probes for each of four paths. The two connected and reverse paths delivered **70 of 70** probes over the full test. The permitted destination delivered **15 of 15** while selected and **0 of 20** while absent. The excluded destination delivered **0 of 35**. These are one-way observations at the other Ethernet endpoint. A missing packet indicates it was not observed there during the test window.

| Stage | Partner sent | Selected partner route | Permitted destination | Excluded destination |
|---|---|---|---:|---:|
| Baseline | None | None | 0/5 | 0/5 |
| Incorrect tag | Metric 1 on VLAN 17 | None | 0/5 | 0/5 |
| Learn | Metric 1 on VLAN 410 | 198.51.100.0/24 | 5/5 | 0/5 |
| Incorrect withdrawal | Metric 16 on VLAN 17 | 198.51.100.0/24 | 5/5 | 0/5 |
| Withdraw | Metric 16 on VLAN 410 | None | 0/5 | 0/5 |
| Recover | Metric 1 on VLAN 410 | 198.51.100.0/24 | 5/5 | 0/5 |
| Final withdrawal | Metric 16 on VLAN 410 | None | 0/5 | 0/5 |

The worker checks the Ethernet addresses, wire tag, one-hop TTL change, IP header and unique probe payload. It accounts for tags supplied by Linux as packet metadata. The peer also received five valid advertisements of the LAN. No reverse probe depended on a return path through the learned prefix.

**Separate syntax check.** Only after the last withdrawal, EOS accepted and returned `distribute-list in route-map PARTNER-IN Ethernet2.17`. The forwarding counts apply to process-wide maps. Test per-interface filters independently before relying on them.

## Moving working ports

[Trial 8](trial-8/observations.json) repeated the commands from trials 5 and 6 with the corrected lab setup. Both ports and both connected routes moved to PARTNER and returned to the default table. Five probes in each direction arrived after each change, 30 of 30 overall including the baseline. We measured connectivity after each step. We did not measure loss during the changes or isolation between two active networks.

The two earlier tests below also removed RIP entirely. Each used one fresh cEOSarm-lab 4.35.8M container. Both ports started in the default table. We shut each port, changed its VRF, reapplied its address and brought it back up. We reversed those steps to return to the default table.

| Stage | Configuration and interface details | Where both routes appeared | Probes received in each trial |
|---|---|---|---|
| Before | Default | Default | 5 each way |
| Move | PARTNER | Default | 5 each way |
| Restore | Default | Default | 5 each way |

[Trial 5](trial-5.json) found the same mismatch in six checks. [Trial 6](trial-6.json) repeated it across 15 checks over 49 seconds. Both interfaces reported IPv4 forwarding enabled. The summary of IPv4 members still listed both in the default table. The successful probes establish connectivity between the endpoints. They cannot identify the routing table used or establish isolation between networks.

The trial 6 driver was interrupted at startup and resumed in the same isolated guest before the baseline measurement. Its [agent counters](trial-6-agent.json) came from a separate read-only check during the move. The switch reported three terminations of the Ira process and a delayed restart. Four agent logs contained an assertion during network namespace setup. This makes the guest environment a concern. The observations do not isolate a root cause or establish behavior on physical EOS. Raw process logs stay private.

[Replay the configuration and routing checks](../../../../docs/eos-vrf.md) without Docker. The [transition runner](../../../../lab/eos/rip/tagged/transition.py) now includes process counters in each stage and rejects a run if the agent fails. A completed observation can contain a failed stage. Inspect `matched` separately from `complete`.

## Repeat the checks

Run the [offline replay](../../../../tests/opennv/test_eos_rip_tagged.py) with `python -m pytest -q tests/opennv/test_eos_rip_tagged.py tests/opennv/test_eos_vrf.py tests/opennv/test_eos_vrf_transition.py tests/opennv/test_eos_vrf_health.py`. It needs no NOS image.

For a fresh run, follow the [cEOS lab prerequisites](../../../../lab/eos/README.md). Each command checks the archive, uses one CPU and 3 GiB with Docker networking disabled, and removes only its own guest on exit. Supply a fresh external cache for each run. Inspect the selected observations even on a nonzero exit. The named VRF trials intentionally fail when connected routes are missing.

```sh
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh rip-tagged-global
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh rip-tagged
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh rip-tagged-staged
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh rip-tagged-transition
```

[Runner](../../../../lab/eos/rip/tagged/run.py) · [Peer](../../../../lab/eos/rip/tagged/worker.py) · [Arista Ethernet subinterfaces](https://www.arista.com/en/um-eos/eos-ethernet-ports) · [Arista RIP configuration](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) · [RIPv2 route metrics](https://www.rfc-editor.org/rfc/rfc2453.html)

The current runner includes the readiness checks added after trial 1. Trial 2 conditionally added global routing. Trial 4 applied it before the hashed candidate and checked VRF state. The default control removes the VRF declaration and membership from that candidate and selects global routing. The capture hash covers the selected candidate and a separate hash covers the bundled peer worker. No packet dumps, unfiltered console text, images, keys or device identifiers are stored.

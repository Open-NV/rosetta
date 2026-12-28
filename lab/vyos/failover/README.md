# VyOS active-backup traffic test

Run `./lab/vyos/run.sh failover` from the repository root with the [signed live ISO](../README.md) and no other network guest. The wrapper uses a single vCPU, a read-only ISO, a read-only test script and no Docker network. The transient guest has four virtio interfaces and two separate internal links.

| Link | VyOS side | Linux peer inside the guest |
| --- | --- | --- |
| First hub | eth0 under bond0 | eth2 on the peer bridge |
| Second hub | eth1 under bond0 | eth3 on the peer bridge |

The [candidate](../bond/candidate.set) puts 192.0.2.10/30 on the bond and sets the configuration history and recovery preferences. The peer uses 192.0.2.9/30 in a separate Linux network namespace. See the [VyOS bonding guide](https://docs.vyos.io/en/rolling/configuration/interfaces/bonding.html) and [Linux bonding documentation](https://docs.kernel.org/networking/bonding.html).

1. Check the private guest topology, boot state, ports and software. Commit and confirm all seven candidate commands in the running configuration.
2. Require both bond members up. Send three ICMP echo requests through the bond.
3. Administratively disable the active guest member. Wait for the other member to become active and the original member to report down. Repeat the traffic check.
4. Bring the member up, confirm both links are up and check traffic again. Remove the peer namespace and discard the guest.

The checker requires three replies in each phase and a verified member change. Measurements happen after each state settles. No packet-loss or convergence timing is inferred for the transition. The virtual links share a kernel and leave independent switch behavior, physical carrier loss, NIC firmware, throughput and recovery under load untested.

The serial reader retains only closed-set milestones and bounded counts. The seven readback bits represent matched command tokens in candidate order. No console transcript or generated hardware addresses are retained. The [separate bond readback](../../../fixtures/captures/vyos/bond/) preserves CLI quoting from a different guest run. Keep failed attempts and their last confirmed stages when interpreting later trials.

## Recorded trials

[Trial 1](../../../fixtures/captures/vyos/failover/trial-1.json) reached the guest and verified the test script. The serial reader never confirmed the start marker. The record has no readback or packet evidence. The next probe starts its launch and result messages on fresh lines so that a terminal redraw without a line feed cannot hide the markers.

[Trial 2](../../../fixtures/captures/vyos/failover/trial-2.json) on the signed 2026.12.24-0014 image confirmed all seven command values after commit. The standby member became active after the original active member was administratively disabled. The probe verified that both members were up after restoration.

| Measurement point | Replies | Requests |
| --- | ---: | ---: |
| Both members up before testing | 3 | 3 |
| Original active member down, other member active | 3 | 3 |
| Both members up after restoration | 3 | 3 |

The [regression](../../../tests/opennv/test_vyos_failover_probe.py) verifies the exact probe and candidate hashes and checks the order and counts in the report. The [console simulations](../../../tests/opennv/test_vyos_failover_runner.py) exercise marker ordering and reject malformed results.

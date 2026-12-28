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

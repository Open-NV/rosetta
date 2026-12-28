# Ethernet RIPv2 partner exchange on VyOS

Run `bash lab/vyos/run.sh rip` from the checkout after [preparing the signed ISO](../README.md). This uses the same single Docker lab slot as all other network operating systems. The guest boots with one emulated CPU. Its four Ethernet interfaces attach to QEMU-only hubs with no host uplink.

The [25 commands](candidate.set) combine [VyOS RIP](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html) with [prefix lists](https://docs.vyos.io/en/rolling/configuration/policy/prefix-list.html). Both directional filters permit a single /24 followed by an explicit deny covering all other lengths.

| Guest port | Role | Expected behavior |
| --- | --- | --- |
| eth0 | Partner handoff, 192.0.2.1/30 | RIPv2 updates with the two interface filters |
| eth1 | Synthetic partner, 192.0.2.2/30 | Sends 203.0.113.0/24 and 198.18.0.0/24 in one update, then withdraws the first with metric 16 |
| eth2 | Local 198.51.100.0/24 | Passive, connected prefix may be exported |
| eth3 | Local 198.19.0.0/24 | Passive, connected prefix must stay out of observed updates |

The partner runs in a dedicated network namespace within the same guest. The probe checks physical interface identities in the virtual machine, a clean routing baseline, the complete committed configuration, and connected routes before starting the partner. The parent and worker use pipes for fixed control messages. The peer verifies the namespace, address and link before opening a socket. See [RIPv2](https://www.rfc-editor.org/rfc/rfc2453) and [FRR RIP](https://docs.frrouting.org/en/latest/ripd.html).

A passing trial requires three observations of the selected route via the partner, an update at the partner containing only the expected export, absence of the denied prefix in sampled routes, three observations of removal after the poison update, a final check, and namespace deletion. The 16-second withdrawal window is shorter than the configured 180-second expiry. No route, packet, guest transcript or interface identity is copied out of the guest. The report reconstructs matched commands from quoting markers and the exact candidate. A failure can preserve verified configuration independently of exchange results.

The test samples the main IPv4 routing table and updates seen on the handoff. It cannot prove continuous absence, the behavior of unrelated interfaces, independent router interoperability, authentication, session recovery or traffic forwarding. It sends no data traffic through the router. The [two-company agreement](../../../docs/ethernet-wan.md#checking-an-extranet-agreement) checks separate Cisco configurations.

## Guest observations

[Trial 1](../../../fixtures/captures/vyos/rip/trial-1/trial.json) reached the in-guest digest check. The runner did not observe the startup marker. No readback or traffic assertions can be made. The archive built from [the first revision](https://github.com/Open-NV/rosetta/tree/4d34fd78f064d8df4abc4c9da73889da12539e80/lab/vyos/rip) printed its first marker without an initial newline. Later probes add a line boundary to isolate the marker from terminal control output. This is a candidate explanation for the missing marker.

[Trial 2](../../../fixtures/captures/vyos/rip/trial-2/trial.json) reached the startup marker and returned [all 25 statements](../../../fixtures/captures/vyos/rip/trial-2/running-readback.set). The synthetic partner received the permitted export. The sampled routing table contained the allowed route through the partner, excluded the blocked prefix and dropped the allowed route after the peer advertised metric 16. The namespace was removed. The test covers a single simulated partner without authentication. It leaves router-to-router interoperability, packet forwarding, restart and failover open.

A separate [VLAN 217 trial](../rip_tagged/README.md) keeps its own candidate and archive digest while sharing the controlled peer and route checks.

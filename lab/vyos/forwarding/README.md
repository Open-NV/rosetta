# VyOS forwarding and DSCP test

Run `lab/vyos/run.sh forwarding` from the repository root. The shared runner
refuses an occupied lab slot. It checks the pinned ISO signature and digest
and uses one transient QEMU guest on one CPU. No interface connects to a
host network. The candidate is committed to the live session only.

| Link | Router | Isolated Linux endpoint | Addresses |
| --- | --- | --- | --- |
| Inside | eth0 | eth2 | 192.0.2.0/24 and 2001:db8:1::/64 |
| Outside | eth1 | eth3 | 198.51.100.0/24 and 2001:db8:2::/64 |

Each pair connects over its own QEMU hub. Namespaces on the live guest
give each endpoint a separate routing table. Router addresses end in 1.
Endpoints use 2. The inside endpoint also has a second address ending in 3.
Each family has an established-state allow rule, a source- and port-specific
UDP allow rule with DSCP rewrite, and a default drop action.

For both IPv4 and IPv6, send three separate UDP requests at each step. Each
has a unique source port and matching payload. The sender sets DSCP 8 with
ECN clear. The receiver reads the full traffic class as ancillary socket
data and returns a matching response to each accepted request.

| Step | Source ending | Destination port | Expected receiver | Packet counter changes for rules 10, 20, default |
| --- | --- | --- | --- | --- |
| Before | 2 | 33001 | Three packets, IPv4 DSCP 46 or IPv6 DSCP 34 | 3, 3, 0 |
| Source control | 3 | 33001 | No packets or replies | 0, 0, 3 |
| Port control | 2 | 33002 | No packets or replies | 0, 0, 3 |
| After | 2 | 33001 | Same as before | 3, 3, 0 |

For each negative control the receiving socket must be bound before the
requests and stay bound beyond the no-reply window. The forward chain must
record exactly three drops. Timeouts alone cannot establish a successful
drop. Each positive control requires new flows and established replies.

The console exports a candidate-relative quote mask and fixed milestones.
The host reconstructs only preapproved statements in candidate order, checks
the guest probe digest, then verifies event order and counter deltas. The
report omits raw terminal streams. An incomplete run can retain successful
earlier steps but cannot satisfy the full test.

## Scope

This exercises software forwarding on one build and two families. It does
not measure ASIC classification, queue selection, shaping, sustained load,
fragments, an external peer, reboot persistence or policy convergence.

## Sources

- VyOS [IPv4 firewall](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html) and [IPv6 firewall](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) describe the forwarding and DSCP commands.
- The [VyOS nftables template](https://github.com/vyos/vyos-1x/blob/current/data/templates/firewall/nftables.j2) supplies the projected chain names. A different rule structure stops the measurement.
- The [VyOS scripting guide](https://docs.vyos.io/en/rolling/automation/command-scripting.html) describes the configuration environment.

## Observed result

The [first trial](../../../fixtures/captures/vyos/forwarding/trial-1.json) on
VyOS rolling 2026.12.24-0014 matched all 22 configuration statements. Twelve
allowed requests reached the receiving socket and returned matching replies.
All twelve controls incremented the drop counter with no delivered payload or
reply. DSCP at the receiving socket was 46 for all six allowed IPv4 packets
and 34 for all six allowed IPv6 packets. The driver retains both review flags
for any deployment on a different device or traffic mix.

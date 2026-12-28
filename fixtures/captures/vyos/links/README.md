# VyOS source validation, MPLS and LDP

The [13-command candidate](candidate.set) was committed to the signed live ISO identified in [provenance](provenance.json). All 13 commands matched the [scoped running configuration](running-readback.set) by token, including the quoted and unquoted interface names. The lab retained explicit IPv4 strict and IPv6 loose validation modes, disabled link detection on eth0, a transit /31 and /127, a loopback /32, a maximum TTL of 32 with TTL propagation disabled, and LDP on eth0 and lo. The router ID and discovery transport use the loopback address.

Use `bash lab/vyos/run.sh links` on an idle lab host. A bounded initial readback identifies unchanged boot defaults. In the final readback, extra commands in the protocol, eth0 and loopback sections fail the comparison. A rejected command or failed commit also fails the trial. Only the allowlisted commands and provenance enter this directory.

See the [Ethernet guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) and [MPLS guide](https://docs.vyos.io/en/rolling/configuration/protocols/mpls.html). This single guest had an isolated NIC and no peer. Forwarding, TTL behavior, reverse-path enforcement, LDP adjacency, actual link events and restart persistence remain unverified.

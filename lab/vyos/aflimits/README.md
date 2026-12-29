# VyOS BGP address-family prefix limits

Run `./lab/vyos/run.sh aflimits` from the repository root when no other lab
guest is running. The fixed six-command candidate checks inbound and outbound
IPv4 limits together on one peer and an outbound-only IPv6 limit on a second
peer. It uses documentation addresses and does not configure interfaces or
connect to either peer.

The runner validates the candidate against the pinned command paths and typed
parser, then starts the signed VyOS live ISO in an isolated QEMU guest. A
successful run commits the candidate and compares the six statements returned by `show
configuration commands`. The [recorded run](../../../fixtures/captures/vyos/aflimits/)
omits peer address quotes on readback. All tokens and typed values agree. Sanitized candidate, readback, ISO identity and provenance
are written under `.lab-cache/vyos-aflimits/<run-id>/`. No adjacency,
advertisement count, enforcement behavior or persistence across reboot is
tested.

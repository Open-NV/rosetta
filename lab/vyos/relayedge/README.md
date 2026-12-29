# VyOS DHCPv4 relay replay

This isolated replay checks the documented DHCPv4 relay configuration syntax,
commit, and exact configuration readback. The fixed candidate uses `eth1` as
the client-facing listen interface, `eth0` as upstream, and documentation-only
addresses from RFC 5737 ranges. It configures the current explicit interface
roles and drops packets that already carry relay-agent information.

The current [VyOS rolling DHCP relay guide](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html)
requires at least one listen interface, upstream interface, and DHCPv4 server
for a successful commit. It says the older `service dhcp-relay interface`
command is deprecated and cannot be combined with the explicit role commands.
The guide's example also configures addresses on both relay interfaces. The
candidate follows these requirements using the fresh guest's two expected
Ethernet ports. Its independent oracle and parser/render round trip are in
`preflight.py`; `sanitize.py` is a bounded exporter for a future guest replay.

The harness accepts one exact fixed candidate, transcript size up to 1 MB,
one exact release marker, ordered command echoes, initial and final
configuration markers, unchanged physical-interface identity, and a final
readback containing every candidate command exactly once. It exports only the
documentation-address candidate, observed readback, and non-identifying
provenance, then removes the private raw transcript. Hardware IDs are used
only for baseline comparison and are not exported.

This replay does not generate DHCP packets or claim relay forwarding,
reachability, or installation. From the repository root with no other network OS
running, launch `sh lab/vyos/run.sh relayedge`. Supply the live ISO console
password at the hidden prompt. Both Ethernet interfaces connect only to
isolated internal QEMU hubs. The runner checks the pinned candidate on
the host, verifies the ISO with Minisign and SHA-256 in the container and
compares the two scoped readbacks. A failed verification requires review.

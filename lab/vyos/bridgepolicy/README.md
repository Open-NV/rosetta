# VyOS static bridge policy probe

This offline seed exercises the typed bridge filter using two Ethernet bridge
members and two namespace peers. `eth0` and `eth1` join `br70`. Namespace A
holds `eth2` on the first isolated QEMU link and namespace B holds `eth3` on
the second. The peers use fixed locally administered unicast MAC addresses
`02:00:00:70:02:02` and `02:00:00:70:03:03` and synthetic IPv4 addresses
`192.0.2.2` and `192.0.2.3`.

The bridge forward filter has a default accept action. Rules 10 and 30
explicitly accept one UDP tuple from each source MAC on its matching ingress
port. Rules 20 and 40 drop a second exact tuple for each direction. Each
direction sends a control, an explicitly accepted packet, the exact drop
packet, then another control. The controls bracket the dropped packet and
exercise traffic that misses the configured numeric port tuple. No DHCP
service, real credentials, or external network is used.

Before the UDP test, each namespace pings its peer through the bridge. IPv6 is
disabled before bringing namespace links up to avoid DAD and link-local
traffic. The probe verifies bridge membership, namespace interfaces, MAC
readback, and both successful ping exchanges. It then captures whether each
UDP case arrived. A mismatch is retained in the report; successful guest
execution still exits zero so the host can distinguish observation from probe
failure.

The readback marker is a comma-separated quote mask with one integer per
candidate line. Each integer marks the quoted token positions for that exact
line. The counter markers report nftables packet counters for rules 10, 20,
30, and 40 after each direction. If counter readback is unavailable, the
probe records `unavailable` and continues with delivery measurements.

The supported bridge firewall syntax and operational packet counters are
documented in the [VyOS bridge firewall guide](https://docs.vyos.io/en/rolling/configuration/firewall/bridge.html).
The [VyOS bridge and firewall example](https://docs.vyos.io/en/rolling/configexamples/fwall-and-bridge.html)
shows interface and UDP port criteria and inspecting accept/drop counters.
Pinned command path checks use the repository's `vyos/vyos-1x` revision
`879ddc3b32f6bc39e50c897b29afe77f919a80dd`.

The bridge forward nftables table and chain naming are visible in the
[VyOS nftables template](https://github.com/vyos/vyos-1x/blob/rolling/data/templates/firewall/nftables.j2#L2014-L2048).
Counter commands are part of the official bridge operational mode guide.
The counter reader is advisory because nft JSON comments or output can vary
across release builds. It accepts only the expected bridge family, table,
chain, four rule IDs, and bounded integer packet counts.

This is a planned bounded guest experiment. It has not been launched against
a VyOS image. Offline tests exercise bundle determinism, candidate readback,
counter decoding, report sequencing, mismatch preservation, and fixed failure
handling.

# VyOS RIPv2 static export behavior

This fixed one guest trial checks the behavior that the static route-map
readback trial could not establish. [`run.tcl`](run.tcl) is sourced by `lab/vyos/macsec/run.exp` after the guest
prints its startup marker. The launcher supplies four NICs on two private QEMU
hubs. No host network, Docker network, bridge, tap, or privileged host setup is
needed.

| Guest interfaces | Purpose |
| --- | --- |
| eth0 / eth1 | RIPv2 exchange and observed exports (192.0.2.1/30, .2/30) |
| eth2 / eth3 | Static next-hop reachability (192.0.2.13/30, .14/30) |

One namespace inside the VyOS guest holds eth1 and eth3. Its RIP socket binds
to eth1 and accepts only RIPv2 packets from 192.0.2.1:520. The second interface
provides the reachable static next hop. Synthetic TEST-NET and benchmarking
prefixes are used. Both static routes stay installed with reachable next hops
throughout the two policy cases. Each route-map has an explicit deny rule for
the complementary prefix. The trial first permits only the /24, replaces the
map to permit only the /25, then deletes only the /25 route while retaining the
route-map and /24 route. It saves a sanitized readback after each commit.

For each positive stage, the peer sends periodic full-table RIP requests and
observes a bounded 18-second window. A pass requires a received update
containing the selected route, at least three valid updates with the
complementary reachable route absent or at metric 16, and both local next hops
via eth2. Any response containing the nonpermitted route at a reachable metric
fails. The final window requires at least one metric-16 poison for the removed
/25 and at least three valid updates with no active /25. During the commit
the observer can queue old periodic advertisements. A queued withdrawal
poison counts and any subsequent recovery fails. Any live /25 during
the new observation window also fails. Every packet considered must be a response
from the fixed guest address and UDP port. No application or transit data is
sent. The peer never forwards traffic.

The guest archive and progress file contain only fixed source, quoting masks,
closed-set failure codes, and small observation counters. No terminal output,
packets, addresses from the host, or secrets are recorded. Run the guest
archive builder with `python lab/vyos/rip_export/bundle.py PATH` from the
checkout. `report.py SCRATCH OUTPUT RETURN_CODE` validates the archive digest,
strict progress order and controls before producing `trial.json` and the
three readback files.

This lab checks one unauthenticated VyOS guest and its in-guest Linux peer. It
does not establish independent router interoperability, authentication,
packet forwarding, reboot persistence, or behavior under peer loss. Sampled
absence is bounded by the observation windows.

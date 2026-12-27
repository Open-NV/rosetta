# EOS switching and relay readbacks

The isolated cEOSarm-lab 4.35.8M guest ran under Docker with one CPU,
3 GiB and no external network. Each case ended in EXEC and the collector
selected only the expected lines in their intended configuration scopes.
Interface headers may already exist at boot. An existing header or global
setting left by an earlier case cannot establish that a failed command ran.

## Trial one

[Recorded outcomes](trial-1.json) correspond to the
[first plan](../../../../lab/eos/campaign/switch-cases-v1.json)
at `45bdaa0`. Run `bash lab/eos/run.sh campaign-switch` after
[preparing the isolated guest](../../../../lab/eos/).

| Case | Result | Interpretation |
|---|---|---|
| DHCP snooping | 8 of 9 lines | Global enablement, Option 82, VLAN 210 and port VLAN appeared. Explicit access mode was absent from the projection. |
| Dynamic ARP inspection | CLI rejection | The VLAN command was unavailable. Both port-specific tests were skipped. |
| DHCPv6 relay | 5 of 5 lines | The scoped destination and source address matched on Ethernet5. |
| Static MAC | 5 of 7 lines | Neither the access-mode line nor the exact MAC statement matched. |
| IP source guard | CLI rejection | The port-level verify command was unavailable. |

A missing string could reflect canonical formatting, combined VLAN ranges
or omitted defaults. Negative results are specific to this release and
image. The experiment did not test leases, bindings, address filtering or
frame delivery.

## Trial two

The [second report](trial-2.json) uses a fresh 4.35.8M guest with the
[targets plan](../../../../lab/eos/campaign/switch-targets-v1.json).
Use `bash lab/eos/run.sh campaign-targets` to repeat it. All three
selections matched. The guest was removed after collecting the result.

| Port | Selected settings | Exact matches |
|---|---|---|
| Ethernet2 | Global snooping and Option 82, VLAN 221 and explicit trunk membership | 9/9 |
| Ethernet3 | VLAN 222 on a trunk with a static unicast MAC and compact interface identifier | 7/7 |
| Ethernet4 | Access VLAN 223 with another static MAC and compact identifier | 6/6 |

The last case never requested an explicit access mode. The collector
omitted bare `switchport` from all three allowlists. The two FDB
projections are reproducible, with port state flagged as unverified
during a [full device check](../../../../docs/static-fdb.md).
The follow-up changed several inputs, so it cannot isolate the cause
of the earlier mismatch. No DAI or source guard retry was attempted.

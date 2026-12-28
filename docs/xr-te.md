# IOS XR RSVP-TE and OSPF fast reroute

The typed `xr-te` profile covers RSVP interface bandwidth using the documented
total/flow/sub-pool Mbps form, MPLS-TE link enablement, numbered dynamic
`tunnel-te` interfaces, named tunnels with dynamic path options, and OSPF
per-link LFA enablement under an area interface. Explicit path definitions,
PCE, RSVP authentication and DS-TE models beyond this one bandwidth form are
intentionally unsupported.

Cisco's [ASR 9000 MPLS-TE guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/mpls/configuration/guide/b-mpls-cg-asr9000-25xx/implementing-mpls-te.html)
documents TE-enabled interfaces, tunnel IDs, dynamic path options, and named
tunnels. Its named path-option preference uses smaller numbers as higher
priority. Cisco's [IOS XR 8000 RSVP guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/26xx/configuration/mpls/b-mpls-cg-cisco8000-26xx/implementing-RSVP-MPLS-TE.pdf)
shows `rsvp interface` bandwidth with total, max-flow, and sub-pool Mbps
values. Cisco's [8000 OSPF guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/78x/b-routing-cg-cisco8000-78x.pdf#page=196)
documents `fast-reroute per-link enable` under OSPF area interface context.

RSVP bandwidth is a network resource commitment. The typed checks ensure
positive values and that flow and sub-pool do not exceed total, but do not
know physical capacity or network-wide reservations. Topology and platform support determine whether a backup path exists.
Review computed alternates and BFD behavior before deployment.

Numbered tunnels may be parsed as a fragment even when their unnumbered source
interface is outside that fragment. Closed-world device review reports an
`xr-te-unnumbered-source` reference unless the candidate includes that
interface with an IPv4 address.

## Verification

Run `.venv/bin/python -m pytest tests/opennv/test_xr_te.py` to check the documented forms and malformed inputs. Confirm reservation accounting, protection coverage and failure recovery with connected routers before use.

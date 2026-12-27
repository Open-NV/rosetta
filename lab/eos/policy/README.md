# Isolated BGP prefix-policy campaign

Run this experiment with `bash lab/eos/run.sh policy`. It starts one new guest using the same verified
local image, one CPU, 3 GiB memory cap, Docker `--network none`, internal
veth-only peer link, and existing owned-container cleanup.

The campaign installs one IPv4 prefix-list and route-map in each direction.
The isolated Python peer advertises `203.0.113.0/25` and
`203.0.113.128/25`.
EOS should accept the first and reject the second. EOS originates
`198.51.100.0/25` and `198.51.100.128/25`. The campaign confirms both routes
are selected locally, then the peer requires the first as the exact export
set and rejects any extra announcement. It then withdraws both
inbound prefixes, and the host requires a live BGP table with the permitted
local route still selected and both peer routes absent.

All values use RFC 5737 documentation networks and private BGP endpoints.
The campaign checks route selection and BGP UPDATEs; it does not test packet
forwarding, production convergence, other address families, hardware behavior,
or policy scale. Readback JSON is sanitized and stored in the external EOS
cache; raw CLI output is not retained by the policy checker.

The policy uses Arista's documented prefix-list and route-map match syntax,
and BGP neighbor route-map application syntax:
[ACLs and Route Maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps),
[BGP](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp).

Run the offline checks with `python -m pytest tests/opennv/test_eos_peer_policy.py`.

## Observed on cEOSarm-lab 4.35.8M

The [submitted commands](../../../fixtures/captures/eos/policy/candidate.txt) include configuration mode transitions. The [verified lines](../../../fixtures/captures/eos/policy/verified-lines.txt) are a sorted set of exact matches from the guest's running configuration. Sorting discards CLI context. Do not apply that file as configuration.

The [BGP exchange](../../../fixtures/captures/eos/policy/readback.json) passed on an isolated guest. The peer advertised both incoming prefixes in the same UPDATE. The default BGP table showed the permitted route through the peer and no entry for the other prefix. Both locally originated routes were selected. The peer received only the permitted export during the observation window. The learned prefix disappeared after withdrawal while both local routes remained selected. This verifies one set of IPv4 policies and peer behavior. It does not establish packet forwarding, timing guarantees or support for other releases.

# VyOS IPv4 BGP redistribution

The VyOS 1.5 BGP guide documents `redistribute connected` and `redistribute static` under `protocols bgp address-family ipv4-unicast`, with an optional `route-map NAME` on each source. The same guide includes the exact static form `set protocols bgp address-family ipv4-unicast redistribute static route-map FILTER-STATIC` and describes the route map as the filter for redistributed routes. See [VyOS 1.5 BGP](https://docs.vyos.io/en/1.5/configuration/protocols/bgp.html).

OpenNV models these global IPv4 AF forms:

```text
set protocols bgp address-family ipv4-unicast redistribute connected
set protocols bgp address-family ipv4-unicast redistribute connected route-map NAME
set protocols bgp address-family ipv4-unicast redistribute static
set protocols bgp address-family ipv4-unicast redistribute static route-map NAME
```

Each source can appear once. A route-map reference must resolve to a route-map definition in the same candidate. The profile binding is recorded on the AF so translation to another platform fails closed. IPv6 redistribution, other source protocols, and per-VRF VyOS BGP redistribution are outside this typed capability.

## Test the complete policy

The [fixed candidate](../lab/vyos/bgpedge/candidate.set) uses two
documentation neighbors, a peer group, a prefix list and an import map.
It sets local preference 200 and two eBGP paths. A separate statement
applies that same policy to static redistribution. A BGP network statement
for a different prefix provides an independent origination example.
There is no static route to redistribute and no connected peer. The lab
cannot show best-path selection, ECMP, redistribution into the RIB or
route advertisement.

The [expected model](../lab/vyos/bgpedge/expected.json) is checked against
the native input, parsed references and a second parse after rendering.
Run the following check from the repository root before a guest trial.

```sh
PYTHONPATH="$PWD" .venv/bin/python lab/vyos/bgpedge/preflight.py lab/vyos/bgpedge/candidate.set
```

To run the isolated test, follow the [VyOS prerequisites](../lab/vyos/README.md#requirements).
With no guest running, use `sh lab/vyos/run.sh bgpedge`. The runner verifies
the signed ISO before boot and compares the complete filtered BGP and policy
configuration with the fixed input after commit.

## What the rolling ISO retained

On 2026.12.24-0014, the [first candidate](../fixtures/captures/vyos/bgpedge/candidate.set)
had 14 exact token matches after commit. VyOS still
[warned](../fixtures/captures/vyos/bgpedge/provenance.json) that the member
192.0.2.2 needed an address family. The second trial added one line.

```text
set protocols bgp neighbor 192.0.2.2 address-family ipv4-unicast route-map import DOC-IN
```

All 15 statements were present in the
[second readback](../fixtures/captures/vyos/bgpedge-af/running-readback.set).
The [specific warning was absent](../fixtures/captures/vyos/bgpedge-af/provenance.json).
A local model check now points out a peer-group member without visible
address-family configuration. Verify any configuration inherited outside
the supplied fragment. Both trials still require a review of redistribution
and import policy before use.

Run the two comparisons individually after [installing Rosetta](../README.md#try-it-offline).

```sh
rosetta check-device vyos fixtures/captures/vyos/bgpedge/candidate.set --readback fixtures/captures/vyos/bgpedge/running-readback.set
rosetta check-device vyos fixtures/captures/vyos/bgpedge-af/candidate.set --readback fixtures/captures/vyos/bgpedge-af/running-readback.set
```

Each command exits with status 1 and reports `equivalent-model`. Only
the first includes `vyos-bgp-peer-group-address-family-review-required`.
The policy and redistribution checks still require review in both runs.
Do not use model equivalence alone to approve an export policy.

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

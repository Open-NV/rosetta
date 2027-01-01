# FRR configuration files on SONiC

Use the optional `opennv_rosetta.frr_split` parser for standalone FRR
files. The ordinary SONiC parser takes CONFIG_DB JSON. The two inputs
have different ownership and persistence requirements.

For [FlowSpec and BGP-LS](../lab/sonic/split/bgp/), use the dedicated
`parse-sonic-frr-bgp` and `translate-sonic-frr-bgp` commands. The example
files configure peers, IPv4 and IPv6 FlowSpec reception, local installation
interfaces and optional BGP topology export. The pinned routing package
rejected the RPKI example.

| Family | Modeled configuration |
| --- | --- |
| [OSPFv3](https://github.com/FRRouting/frr/blob/master/doc/user/ospf6d.rst) | Router ID, interface area, cost, passive setting, hello and dead intervals and three network types |
| [IS-IS](https://github.com/FRRouting/frr/blob/master/doc/user/isisd.rst) | One process, NET ending in 00, levels, topology, dual-stack bindings, passive mode, per-level metrics, hello timers and LSP timers |
| Experimental IS-IS SR-MPLS | `segment-routing on`, one bounded SRGB, accepted local-block syntax, node MSD, IPv4/IPv6 prefix-SID index or absolute label |
| [Policy-based routing](https://github.com/sonic-net/sonic-frr/blob/master/doc/user/pbr.rst) | Sequence 1–700, source or destination prefix, next hop or named group and an interface policy binding |

```python
from opennv_rosetta.frr_split import parse_frr_split, render_frr_split

config = parse_frr_split(
    "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n!\n"
    "router ospf6\n ospf6 router-id 192.0.2.1\n!\n"
)
assert parse_frr_split(render_frr_split(config)) == config
```

[Offline tests](../tests/opennv/test_frr_split.py) check the
[nine recorded examples](../lab/sonic/split/cases.json), invalid
commands, misplaced statements and missing references. This subset
requires explicit, matching address families for policy prefixes and
next hops. Other combinations need separate qualification.

The four positive and two negative fragments in
[`lab/sonic/segment/cases.json`](../lab/sonic/segment/cases.json) also have
a narrow typed parser profile. Prefix-SID indexes must fit the configured
SRGB. Absolute labels must lie inside the effective range. The
[FRR IS-IS model](https://github.com/FRRouting/frr/blob/master/yang/frr-isisd.yang)
defines default global and local blocks of 16000–23999 and 15000–15999
respectively. Rosetta checks these defaults without emitting implicit values.
It rejects duplicate effective labels, equal endpoints and overlapping blocks.
This covers syntax only. [FRR](https://docs.frrouting.org/en/stable-10.3/isisd.html#segment-routing)
documents IS-IS SR-MPLS as experimental, lists SRLB as unsupported despite
accepting its syntax, and calls out dataplane limitations. The packaged
SONiC probe only observed parser acceptance. It does not establish enabled
daemons, SONiC CONFIG_DB ownership, label programming, or forwarding.

The [SONiC VS syntax probe](../lab/sonic/split/README.md) observed
six accepted inputs and three rejections. The startup file disabled
all three daemons. The [separate live pair trials](../lab/sonic/split/interior/)
started the packaged OSPFv3 and IS-IS processes directly. They tested
adjacency, host route loss, endpoint echo and recovery. Native boot,
CONFIG_DB ownership and transit behavior remain open.

The separate [PBR transit trial](../lab/sonic/split/pbr/) started the
packaged policy daemon explicitly. It verified one IPv4 source match,
a control source and return to normal routing after detaching the policy.
The experiment leaves normal SONiC startup and next-hop failover open.
[Native ACL redirects](sonic-redirect.md) have separate CONFIG_DB readbacks.
This daemon test supplies no forwarding evidence for those ACLs.

## Modeling details

Routed interfaces can carry both IP families for the same IS-IS process.
Separate level 1 and level 2 settings are preserved for metrics, hello
intervals and multipliers. The adapter rejects repeated settings or a mix
of unqualified and per-level values for one option. It keeps a lone
generation interval distinct from a complete LSP timer tuple. It never
fills the omitted timer fields using one guest's observed defaults.

OSPFv3 network types include broadcast, point-to-point and
point-to-multipoint. Only the point-to-point link was exercised with a
neighbor in this trial. The [28 CLI cases](../lab/sonic/split/interior/cases.json)
explain the assumptions and deliberate failures. The standalone model
does not enforce agreement between separate routers' timers.

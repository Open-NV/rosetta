# FRR configuration files on SONiC

Use the optional `opennv_rosetta.frr_split` parser for standalone FRR
files. The ordinary SONiC parser takes CONFIG_DB JSON. The two inputs
have different ownership and persistence requirements.

| Family | Modeled configuration |
| --- | --- |
| [OSPFv3](https://github.com/FRRouting/frr/blob/master/doc/user/ospf6d.rst) | Router ID, interface area, cost, passive setting, hello and dead intervals and three network types |
| [IS-IS](https://github.com/FRRouting/frr/blob/master/doc/user/isisd.rst) | One process, NET ending in 00, levels, topology, dual-stack bindings, passive mode, per-level metrics, hello timers and LSP timers |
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

The [SONiC VS syntax probe](../lab/sonic/split/README.md) observed
six accepted inputs and three rejections. The startup file disabled
all three daemons. The [separate live pair trials](../lab/sonic/split/interior/)
started the packaged OSPFv3 and IS-IS processes directly. They tested
adjacency, host route loss, endpoint echo and recovery. Native boot,
CONFIG_DB ownership and transit behavior remain open.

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

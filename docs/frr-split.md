# FRR configuration files on SONiC

Use the optional `opennv_rosetta.frr_split` parser for standalone FRR
files. The ordinary SONiC parser takes CONFIG_DB JSON. The two inputs
have different ownership and persistence requirements.

| Family | Modeled configuration |
| --- | --- |
| [OSPFv3](https://github.com/FRRouting/frr/blob/master/doc/user/ospf6d.rst) | Router ID, interface area, cost and passive setting |
| [IS-IS](https://github.com/FRRouting/frr/blob/master/doc/user/isisd.rst) | One process, NET ending in 00, level, metric style, IPv6 unicast topology and Ethernet interface attachments |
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
all three daemons. Confirm routing mode, daemon availability, process
startup and persistence before testing adjacencies and forwarding.

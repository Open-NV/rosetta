# FRR configuration files on SONiC

If the switch uses `split` mode, [read CONFIG_DB and the routing files together](sonic-split.md). Check which services actually responded after startup before relying on a saved configuration.

Use `rosetta parse sonic` for CONFIG_DB JSON. If your switch also stores
routing settings in separate FRR files, convert those files separately.
Confirm which process loads them at boot and whether a subsequent
CONFIG_DB change replaces them.

For Dell Enterprise SONiC, [convert OSPFv3 settings and preview link changes](sonic-dell-ospfv3.md). The preview shows the forward commands and the rollback for a single Ethernet link.

For [IS-IS backup paths](../lab/sonic/split/lfa/), see the three-router trial with IPv4 and IPv6, a link failure and an excluded alternate.

For [EIGRP on two Ethernet links](sonic-frr-eigrp.md), use the separate file commands. Verify the actual neighbors and installed next hops even when the requested settings appear in the running configuration.

For [OSPFv2 over two Ethernet links](ospf-paths.md), compare the equal-cost path limit, interface costs and the next hops installed at each end.

## Convert a routing file

From the [development checkout](project-guide.md#try-it-offline), try the
[OSPFv3 configuration](../lab/sonic/split/interior/ospf6-red.cfg) used in the lab.

```sh
work=$(mktemp -d)
rosetta parse-sonic-frr-routing lab/sonic/split/interior/ospf6-red.cfg > "$work/red.json"
rosetta translate-sonic-frr-routing "$work/red.json" > "$work/red.cfg"
rosetta parse-sonic-frr-routing "$work/red.cfg" > "$work/check.json"
diff "$work/red.json" "$work/check.json"
```

The [OpenNV YANG model](../opennv_rosetta/yang/opennv-sonic-frr-routing.yang)
keeps interface settings, protocol instances, next hops and policy bindings
in one document. Omit a flag when the command is absent. Values from a
running configuration may differ from the original commands when a daemon
expands or hides default settings. Use only the supported sections below.
An unknown command stops conversion.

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
explain the assumptions and deliberate failures. Use the separate link check below before changing either router.

## Check both ends of a link

```sh
rosetta check-sonic-frr-link lab/sonic/split/interior/ospf6-red.cfg \
  lab/sonic/split/link/ospf6-hello.cfg --protocol ospf6 \
  --interface Ethernet0 --peer-interface Ethernet0
```

This example returns exit status 1 with `hello_interval_mismatch`. Replace
the second file with `lab/sonic/split/interior/ospf6-blue.cfg` for a
matching pair. Use `--protocol isis` for an IS-IS link. Status 0 means the
selected settings passed the offline comparison. Status 2 indicates unreadable
or unsupported input.

| Protocol | What to review |
| --- | --- |
| [OSPFv3](https://docs.frrouting.org/en/latest/ospf6d.html) | Router IDs must differ. Check the area, network type, hello and dead intervals. A passive port cannot form the intended adjacency. Link costs may differ. |
| [IS-IS](https://docs.frrouting.org/en/latest/isisd.html) | Check system IDs, common levels, area for level 1, address families, topology and link type. A level 2 adjacency can span areas. The two ends can use different process names and hello intervals. |

The [live pair trials](../lab/sonic/split/link/README.md) tested changes
while the Ethernet carrier stayed up. Each one-sided OSPFv3 timer
mismatch withdrew both host routes. Making one IS-IS port passive withdrew
all four host routes. Reverting the changes restored reachability.

The routing adapter also accepts VLAN interfaces, PortChannels and
[SONiC subinterfaces](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan-sub-interface.yang)
such as `Ethernet0.100`, `Eth128.4094` and `Po1000.2000`. Names are limited
to 15 characters. Check the physical parent, actual encapsulation tag,
addresses, authentication and MTU separately. In particular, a short
subinterface name alone cannot establish the configured VLAN tag.

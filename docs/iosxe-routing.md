# Dual-stack BGP and OSPF export on autonomous IOS XE

The [test router](../fixtures/devices/iosxe-routing/candidate.cfg) has two
internal reflector clients and an external peer. The external peer inherits a
session template and an inbound policy. The same prefix list and route map
also constrain export from OSPF process 120 into IPv4 BGP. Reusing one
policy deliberately makes a single change affect two consumers.

| Check | Intended configuration | Evidence still needed |
| --- | --- | --- |
| External peer | Session template sets AS 64513. The import map permits 198.51.100.0/24. | Effective inheritance and rejection of all other prefixes |
| IPv4 client | Best two paths, prefix cap 100, warning at 80 percent, warning only | Route reflection, threshold alarms and retention of the session |
| IPv6 client | Best three paths, prefix cap 200, warning at 85 percent, restart after nine minutes, both community types | Peer capabilities, outbound communities and restart behavior |
| OSPF export | IPv4 unicast, global source process 120, route map LAB-IN | Eligible OSPF routes, route type, withdrawal, attributes and loop prevention |

There are no live peer links or OSPF prefix sources in the candidate.
Configuring a selection algorithm alone cannot establish Add-Path
negotiation. The additional [path selection tests](../tests/opennv/test_iosxe_add_paths.py)
model family-wide capabilities, per-neighbor capabilities and per-neighbor
advertisements separately. A neighbor may receive fewer paths than the
router selects. Those examples need a compatible peer and a traffic source.

## Replay the intended configuration

Run from the repository root in the development environment.

```sh
python -m pytest -q tests/opennv/test_iosxe_routing_device.py \
  tests/opennv/test_iosxe_add_paths.py tests/opennv/test_iosxe_bgp_ipv6_paths.py \
  tests/opennv/test_ospf_bgp_export.py tests/opennv/test_c8000v_routing.py
```

The [expected model](../fixtures/devices/iosxe-routing/model.json) must match
all 31 declarations in the [ordered plan](../lab/c8000v/routing.psv).
[Changes](../fixtures/devices/iosxe-routing/changes.json) replace 23 settings
individually. Every setting is also removed separately, including its children
when it opens a section. Swapping the two path counts must produce a difference
even when all references resolve. A structurally invalid readback yields
`unavailable`, never an equivalent configuration.

The OSPF reference must resolve to a global process. An identically numbered
VRF process does not qualify. The presence of a named route map proves neither
that it filters anything nor that it prevents redistribution loops. The export
always requires review. Omitting the map adds an unfiltered export warning.
These forms are limited to the global IPv4 unicast family on autonomous XE.

The [exhaustive combination test](../tools/add_path_matrix.py) generates
4,608 distinct configurations across the modeled choices. Each family and
peer independently selects one of four capability settings and one of
twelve method combinations, including absence. Both unicast families are
tested. It checks typed values and scope before rendering. The test also
requires every rendering to be unique and to parse back to the same model.
Some combinations intentionally lack effective negotiation. These
generated combinations are separate from primary inventory counts.

## Compare with a disposable Catalyst

Use the [isolated runner](../lab/c8000v/README.md#routing) on a fresh snapshot.
The probe first checks for preexisting routing declarations. Each parent is
entered and checked before sending children. A rejected parent blocks its
subtree. Each full read must include the known hostname, both Ethernet port
headings and the end marker. The reader matches children under their exact
parents and ignores banner content. It saves fixed IDs and result codes.
The source plan is the only source of command text for a reconstructed view.

A prompt with no recognized rejection is provisional. Credit requires an
empty baseline and two matching reads of a command or a listed alternative
under the same confirmed parents. A missing line can be a default, a delay,
a different spelling or an actual omission. Keep it unconfirmed until a
separate check resolves it. Never use the selected lines as a device backup.

## References

Cisco's IOS XE 17.x guides describe [BGP templates](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html),
[route reflection](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-int-features-0.html),
[prefix limits](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-max-prefix.html),
[additional paths](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-additional-paths.html) and
[redistribution with route maps](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iri-ip-prot-indep-0.html).
The [research inventory](../fixtures/research/iosxe.json) identifies the
assumptions for each independent variation.

## What the isolated Catalyst returned

The [first attempt](../fixtures/captures/iosxe/c8000v-routing/trial-1/provenance.json)
stopped when the IPv6 family command returned the parent prompt. None of
the 24 previous prompt matches counts as a successful readback. The
[initial input](../fixtures/devices/iosxe-routing/initial.cfg) did not
include global IPv6 unicast routing.

The [second attempt](../fixtures/captures/iosxe/c8000v-routing/trial-2/provenance.json)
enabled IPv6 unicast routing before the routing processes on a fresh
Catalyst 8000V 17.18.05. This run entered the IPv6 family. The pair of
attempts does not isolate the cause of the first failure.

After a clean baseline, both reads contained all 31 selected declarations
in the expected contexts. The [projection](../fixtures/captures/iosxe/c8000v-routing/trial-2/projection.txt)
records 24 literal matches and seven allowed spelling changes. IOS XE
omitted the unicast qualifier in two address family headers and used
uppercase IPv6 text in five neighbor commands. The [selected configuration](../fixtures/captures/iosxe/c8000v-routing/trial-2/selected.cfg)
uses the plan order and generated section endings. It parses to the same
model as the input. The [replay tests](../tests/opennv/test_c8000v_routing_observations.py)
check the saved results without an image. Review flags still apply.

This trial verified selection counts only. It did not exercise the distinct
peer advertisement and capability combinations in the offline matrix,
negotiate a session, inject OSPF routes or save startup configuration.

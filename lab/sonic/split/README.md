# SONiC packaged FRR split-mode syntax probe

This probe checks the `vtysh` syntax parser in the pinned `docker-sonic-vs` image for split-mode FRR configuration fragments covering OSPFv3, IS-IS and PBR. Positive and deliberate negative inputs are fixed in [cases.json](cases.json). The runner stores only exit status and diagnostic-presence booleans. It never saves parser output.

The cases are FRR-native configuration fragments, not CONFIG_DB JSON. SONiC documents `docker_routing_config_mode` values `split` and `split-unified` as modes where FRR configuration is not generated from CONFIG_DB. Actual protocol use requires the corresponding daemon to exist, be enabled by the target image and have usable interfaces. The probe reports the packaged daemon executable and default selection. It does not start protocol daemons, apply split configuration, establish adjacencies, route traffic or test ASIC behavior.

FRR syntax references are [OSPFv3](https://github.com/FRRouting/frr/blob/master/doc/user/ospf6d.rst), [IS-IS](https://github.com/FRRouting/frr/blob/master/doc/user/isisd.rst) and [PBR](https://github.com/sonic-net/sonic-frr/blob/master/doc/user/pbr.rst). The SONiC mode definition is in the [pinned device metadata YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-device_metadata.yang).

The [separate OSPFv3 and IS-IS pair trials](interior/) load four fixed
candidates into directly started daemons and exercise route loss and
recovery. The PBR examples here remain syntax checks. The [separate forwarding trial](pbr/) uses a source match and a control over two possible next hops.

The [three-router IS-IS trial](lfa/) compares a calculated backup with the path used after losing a link. The [EIGRP trial](eigrp/) identifies the receiving port of each packet after rollback. The two labs can run concurrently in separate containers.

## Offline tests

Run `python -m pytest -q tests/opennv/test_sonic_split_frr.py`. Tests exercise fixture hashes, expected parser outcomes, no-configuration claims and the owned-container lifecycle through a mocked Docker CLI. No guest starts during those tests.

## Isolated probe

With the pinned VS image available and the fixed container name unused, run from the repository root:

```sh
python lab/sonic/split/probe.py
```

The probe uses no network, host mounts or published ports. It runs one Python process as `frr` in a read-only container with all capabilities dropped, no-new-privileges, a 0.5 CPU and 512 MiB memory limit. Each fixed input is checked with packaged `vtysh -C -f` under a subprocess deadline. The runner verifies container identity and ownership, removes its container by immutable ID on all post-create exits and writes a sanitized result into `~/Library/Caches/opennv-rosetta/sonic-split/`.

## Observed results

On 2026-12-28 UTC the [saved parser report](../../../fixtures/captures/sonic/split/vtysh.json)
matched all nine expectations on build `master.1318746-cbd805516`.

| Family | Clean syntax checks | Rejected input |
|---|---|---|
| OSPFv3 | Ethernet area and cost, passive loopback | Unknown interface option |
| IS-IS | Level 2 point-to-point, IPv6 topology | Unknown router option |
| PBR | IPv4 source and next-hop group, IPv6 destination and next hop | Sequence 701 |

All three packaged daemon binaries were executable and the startup file
selected `no` for each. Check generated startup state on the target device.

The [BGP trials](bgp/) cover FlowSpec table updates and BGP-LS topology export on the pinned build.

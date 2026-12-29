# SONiC VS FRR BGP large-community syntax probe

This is an offline, parser-only probe for the FRR package inside the pinned SONiC VS image. It runs fixed `vtysh -C -f` inputs in one isolated, owned container through the safeguards in [`lab/sonic/split/probe.py`](../split/probe.py). It has no network, mounts, daemon startup, SONiC CONFIG_DB application, or traffic generation. Its results prove syntax acceptance by this packaged FRR parser only; they do not prove route-map behavior, BGP advertisement, neighbor negotiation, or SONiC management support.

The thirteen hash-pinned cases cover standard and expanded large-community lists, route-map matching, additive and replacing set actions, a `none` negative control, selective deletion by a standard list, neighbor `send-community large`, and malformed commands. FRR documents the standard and expanded list forms, route-map match and set forms, and send-community option in its [BGP manual](https://docs.frrouting.org/en/stable-10.3/bgp.html). The `set large-comm-list delete` action is listed in the [FRR command index](https://docs.frrouting.org/en/latest/genindex.html) and defined in the [BGP manual source](https://github.com/FRRouting/frr/blob/master/doc/user/bgp.rst). The FRR docs describe `none` for ordinary communities (`set community none`), but do not document `set large-community none`; that input is intentionally a negative syntax control.

The source URLs document FRR grammar, not the exact version packaged in SONiC. The probe’s image digest and build are inherited from the pinned manifest in `lab/sonic/campaign-wan-6.json`; the parser run is what establishes whether these inputs are accepted by that image’s package.

## Run

From the `rosetta` repository root, with Docker and the pinned image already available locally:

```sh
.venv/bin/python lab/sonic/largecomm/probe.py
```

The probe uses `--pull never`, creates at most one container with network disabled and no mounts, executes only the fixed manifest, checks ownership and isolation, and removes its own container. It refuses to use the shared fixed container name if anything already occupies it. The result is a sanitized JSON capture in the OpenNV cache, and includes `mode: bgp-large-community-frr-syntax-only` plus explicit false values for CONFIG_DB, daemon startup, and traffic.

## Offline checks

These exercise the manifest, safety boundary and result handling with a mocked runner. They can run without Docker.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_largecomm_probe.py
```

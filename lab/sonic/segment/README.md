# SONiC packaged FRR SR-MPLS syntax probe

This is a separate parser-only candidate for experimental FRR IS-IS SR-MPLS. It invokes the packaged `vtysh -C -f` parser inside the pinned SONiC VS image against fixed positive and negative FRR configuration fragments. It is not a SONiC CONFIG_DB feature claim. The runner does not apply CONFIG_DB, start routing daemons, establish adjacencies, configure MPLS forwarding, or send traffic.

FRR stable 10.3 documents IS-IS SR-MPLS as **experimental** and lists limits including no SR Mapping Server, no SRLB, one SRGB, and default SPF algorithm. Its syntax reference is [FRR IS-IS Segment Routing](https://docs.frrouting.org/en/stable-10.3/isisd.html#segment-routing). FRR's generic docs do not establish that this pinned SONiC image enables `isisd` or supports the dataplane.

Cases are fixed in [cases.json](cases.json) and their SHA-256 is checked by the runner. Each case records a source and assumption. The runner shares isolation, ownership validation, output sanitization and cleanup with [the split-mode probe](../split/README.md). It records the pinned SONiC build/image metadata and whether the `isisd` binary is present and selected by `/etc/frr/daemons`. It does not claim a particular FRR package version.

## Offline tests

Run the offline tests from the repository root.

```sh
python -m pytest -q tests/opennv/test_sonic_segment_lab.py tests/opennv/test_sonic_split_frr.py
```

These tests only inspect fixed cases and mock the Docker CLI. They do not create a container or read a saved report.

## Isolated parser probe

Confirm that the pinned image is present and the shared lab slot is free. Run the probe from the repository root.

```sh
python lab/sonic/segment/probe.py
```

Expected output is a new JSON capture under `~/Library/Caches/opennv-rosetta/sonic-segment/` (or `$ROSETTA_CACHE_DIR/sonic-segment/`). The container uses network `none`, 0.5 CPU, 512 MiB memory, read-only root, no added capabilities, all capabilities dropped, no-new-privileges, no host mounts, and runs as `frr`. The input only reaches `vtysh -C -f`. It is not committed to device configuration. A parser pass says only that this image's FRR parser accepted the fragment.

## Pinned probe result

The [VS parser report](../../../fixtures/captures/sonic/segment/vtysh.json) for master.1318746-cbd805516 records four accepted fragments and two rejected negative controls. The [inputs](cases.json) exercise SRGB and SRLB ranges, maximum label depth, IPv4 and IPv6 Prefix-SIDs and an absolute label. The image ships an executable isisd with its packaged setting disabled. No routing daemon was started. A separate lab would have to establish configuration ownership, running state, adjacency formation and label forwarding.

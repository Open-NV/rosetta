# VyOS EVPN Ethernet segment declaration

Use [the signed ISO and isolation requirements](../README.md) from an idle lab. The test uses one CPU, two Ethernet ports on separate internal QEMU hubs and no host uplink. The single bond member has no LACP partner. Run from the repository root.

```sh
sh lab/vyos/run.sh evpnbond
```

The [candidate](candidate.set) has five lines. Its [preflight](preflight.py) checks the digest, the [pinned VyOS command definitions](../../../inventory/schema/vyos.json), the expected typed settings and a round trip. The run records initial state, submits the fixed lines to the disposable guest, commits once, checks the release and reads the active configuration. It never saves startup configuration.

The [sanitizer](sanitize.py) rejects an existing bond, missing member interface, changed or duplicate declarations, and unrecognized settings in the selected scope. It checks the boot Ethernet identity in memory and keeps it out of the public data. The five permitted statements may have a single-quoted final value. They are exported in candidate order after matching. Review only the allowlisted files under `.lab-cache/vyos-evpnbond/` for the public archive. Leave raw logs private.

See the [syntax and release limits](../../../docs/vyos-evpn-bond.md). Confirming stored segment settings cannot establish a remote PE, an elected designated forwarder, mass withdrawal, traffic delivery or behavior across restart. Check these separately on the target release and topology.

The [first trial](../../../fixtures/captures/vyos/evpnbond/provenance.json) matched all five declarations after commit. Replay the [candidate and readback comparison](../../../tests/opennv/test_vyos_evpn_bond_capture.py) with `python -m pytest -q tests/opennv/test_vyos_evpn_bond_capture.py`.

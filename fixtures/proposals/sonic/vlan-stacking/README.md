# Proposed SONiC VLAN stacking grammar comparison

**Status: proposal only.** These are two alternative draft encodings surfaced in upstream SONiC VLAN Stacking HLD PR #915. They are not supported by this repository's community SONiC profile, do not establish a released CONFIG_DB schema, and must not be used as device configuration. The existing SONiC parser is expected to reject both tables.

## Upstream source and pin

The authoritative source for these examples is the discussion and changed-file history in [sonic-net/SONiC PR #915](https://github.com/sonic-net/SONiC/pull/915), “Add VLAN Stacking HLD”. GitHub shows the PR still open. Its last listed proposal commit is [`656ce8e1d280ddf5754c3764488f7120059149e4`](https://github.com/sonic-net/SONiC/commit/656ce8e1d280ddf5754c3764488f7120059149e4), dated March 9, 2022. The `c_vlanids` example is in the PR conversation and the schema/CLI examples are in the PR's changed files; the per-C-VLAN action example is also in the PR conversation. These sources are proposal history, not a release tag or evidence of implementation in an image.

The PR itself distinguishes VLAN stacking/QinQ (adding/removing an outer service tag) from VLAN translation (rewriting a VLAN ID). It also records open implementation dependencies and hardware-specific constraints. Do not conflate these models with IOS, IOS XR, or EOS EVC/service-instance syntax.

## Alternative A: service VLAN with a C-VLAN list

The PR conversation shows this `VLAN_STACKING` row form:

```json
{
  "VLAN_STACKING": {
    "Ethernet1|100": {
      "c_vlanids": ["1..4095"],
      "s_vlan_priority": "0"
    }
  }
}
```

This draft keys by interface and S-VLAN and supplies a C-VLAN list plus S-tag priority. The range example is taken from the PR; it is not evidence that a particular SONiC build accepts that range, that priority behavior is uniform, or that the feature is installed in hardware.

## Alternative B: direction and action per C-VLAN

An earlier PR conversation example uses direction and C-VLAN in the key, with an action and S-VLAN in each row:

```json
{
  "VLAN_STACKING": {
    "Ethernet52|INGRESS|10": {"action": "PUSH", "s_vlanid": "30"},
    "Ethernet52|INGRESS|20": {"action": "PUSH", "s_vlanid": "30"},
    "Ethernet52|EGRESS|30": {"action": "POP"}
  }
}
```

This is a distinct draft representation from Alternative A, not a second supported spelling. Keep the key layouts and field sets separate during any future schema review.

## Manual validation still required

Before promoting either form, inspect the exact target release's YANG model and CONFIG_DB schema, the SWSS consumer and generated CLI/management path, and the target SAI/ASIC support. Resolve key direction, tag matching, TPID, priority inheritance/override, native/untagged handling, ranges, VLAN references, and push/pop/swap semantics from that release's implementation. Then validate config readback and packet behavior on the specific hardware. The PR's examples alone do not resolve these items.

Current repo boundary: community SONiC typed fixtures and parser remain authoritative for supported syntax. See [`docs/sonic-ethernet-variants.md`](../../../../docs/sonic-ethernet-variants.md) and [`inventory/schema/sonic.json`](../../../../inventory/schema/sonic.json) for the repository's pinned YANG snapshot; the index is not proof of runtime support.

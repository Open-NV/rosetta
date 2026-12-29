# Closed-world reference checks

Native fragments often refer to definitions in separate files or to objects
already present on a device. Standard parsing, validation, merge, and render
behavior remains unchanged for those fragments. `opennv_rosetta.references`
adds an explicit, opt-in check for workflows that have assembled a complete
candidate and want all locally modeled references resolved.

```python
from opennv_rosetta import parse
from opennv_rosetta.references import check_references, require_resolved

candidate = parse("iosxe", full_candidate_text)
issues = check_references(candidate)
if not issues:
    require_resolved(candidate)
```

Both APIs first run ordinary YANG and project validation. `check_references()`
returns a tuple of `ReferenceIssue(code, item)` values. `item` is a one-based
position in the source collection. Multiple failures of one kind in a collection item share one issue. The
issue and exception formats never include supplied names, addresses, or other
values. `require_resolved()` returns the validated candidate or raises a
`ConfigError` listing static issue categories.

The checker covers these references.

- Route-map IPv4/IPv6 prefix-list, community-list, and AS-path-list matches.
- [Configured minimums](aggregation-labs.md#checking-configured-minimums) for
  IOS XR Bundle-Ether, VyOS bonds and SONiC PortChannels. A shortfall points
  to the aggregate interface. An administratively disabled member can still
  be declared. Verify active links on the target.
- GRE source interfaces and SONiC NVGRE VLAN mappings.
- VyOS operator group membership.
- VyOS BFD source interfaces, VRFs and named profiles.
- IOS XR route-policy prefix-set references.
- BGP route-map references in default, VRF, and neighbor address families,
  IOS XR neighbor address-family route-policy references and OMP route-map
  references.
- Interface access-group bindings to a candidate ACL with matching native
  platform, address family, and name.
- VRF references from interface configuration, BGP VRF address families,
  VRF static routes, DHCP relay options, and scoped resolvers.
- OSPFv2/v3 interface process references, DHCP relay interface references,
  and DHCP relay source/listen/upstream interface references.

- BGP template route maps, update-source interfaces and EOS neighbor route maps.
- RADIUS and TACACS+ server and group VRFs.
- NAT44 IPv4 ACLs, pools, egress and matching interfaces, and CGN VRFs.
- MACsec policy references and VyOS MACsec source interfaces. Key chains and
  key material remain external.

By default, each named VRF requires a local definition. Pass
`implicit_vrfs=("default", "Mgmt-intf")` only for names known to exist on
the intended target. Matching is literal, including interface abbreviations
and case. This is a closed-world policy, so an object
that exists only on a device or in another file is reported unresolved until
the caller includes its definition. The checker does not prove that a target
release accepts the configuration, that an ACL or policy is attached where
intended, or that policy behavior is safe. It does not inspect operational
state or source device configuration.

Use `check_references()` for structured review output and
`require_resolved()` at a boundary where incomplete local references should
fail. Keep ordinary `parse()` and `translate()` for fragment workflows where
external definitions are expected.

## Fixture dependencies

[Unresolved references](../inventory/unresolved-references.csv) identifies
which typed fragments rely on definitions outside the example. One fragment
may have several rows. The generator checks the stored typed vectors, typed
research models and typed hardware/controller models. It skips native-only
examples. An absent row is therefore insufficient to claim completeness.
Use the collection, platform and case ID to find the original input. Run
`make inventory` to refresh the report.

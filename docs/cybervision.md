# SD-WAN Manager Cyber Vision profiles

Use `rosetta check-cybervision` to check a single Cyber Vision profile offline before reviewing it in Manager. The command expects just the `payload` object for the SD-WAN Other profile. Omit the response wrapper, audit data and credentials. Work with a sanitized local copy. The report contains counts and review requirements only.

```sh
cd fixtures/manager-cybervision
rosetta check-cybervision routed.json --bindings routed-bindings.json
rosetta check-cybervision vlan.json
rosetta check-cybervision example-shape.json  # expected status 1
```

| Exit | What it means |
| --- | --- |
| 0 | The selected schema fields, supplied values and relationships passed offline checks. |
| 1 | The documented sample uses a different shape. Resolve the discrepancy on the target release. |
| 2 | Input was invalid, unsupported or unresolved. |

## Source and scope

The [Manager 20.18 Cyber Vision GET definition](https://developer.cisco.com/docs/sdwan/20-18/get-cybervision-profile-feature-for-other-configuration-feature-profile-sdwan-5303/) shows two incompatible representations of the monitored sources. The schema wraps each source in `monitoringSourceInterface` under `monitoringSourceInterfaces`. The sample places each option directly under `multipleErspanSourceInterfaces`. Both are captured as synthetic variations. The checker retains the spelling through a round trip and rejects a payload containing both. Neither representation proves write compatibility. No HTTP calls are made.

The model handles global Ethernet or VLAN sources, per-device variables, a center UUID, the capture and collection addresses and masks, VPG5 and preset VPG6. It accepts a conservative subset of names, full interface spellings, dotted IPv4 masks with usable host space and simple double-brace variables. A bindings file maps bare variable names to strings. Missing or unused inputs, duplicate resolved sources, unexpected keys, per-variable defaults and overrides to preset VPG6 require manual review. Python callers can use `parse_cybervision(text).payload()` to reconstruct a supported profile before binding. Those returned objects contain the original configuration.

## What to verify on hardware

The [Cisco integration guide, pages 8–18](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/integrations/integrations-guide.pdf#page=8) describes Manager-generated monitor sessions. Confirm the model, Manager and cEdge releases, sensor image and available monitoring resources. Check the actual Layer 2 or Layer 3 role of each interface. A VLAN name alone cannot determine which mode the device uses.

1. Establish and verify center reachability before enabling the feature. Check the service VPN, unique addresses across devices, availability of VPG5 and VPG6, and VLAN 2340 where Manager provisions it for Layer 2 monitoring.
2. Review the generated session, source directions and destination in Manager's preview. Stop on an unrelated interface change. Handle installation and onboarding material outside this repository.
3. In an authorized lab, compare the deployed configuration and sensor state with the preview. Exercise both intended and excluded traffic with synthetic packets, check for loss, then verify rollback and resource cleanup.

The [fixtures](../fixtures/manager-cybervision/) are documentation-derived profile tests. No cEdge, controller or sensor participated. The inventory keeps the generic native SPAN and ERSPAN row open pending qualified CLI or readback evidence.

## Platform prerequisites

Use `--context` to test a declared deployment against the
[controller release and monitoring table](sdwan-coverage.md#interface-monitoring-on-industrial-routers).
The context is local metadata for Rosetta. Keep it separate from the Manager payload.

```sh
cd fixtures/manager-cybervision
rosetta check-cybervision routed.json --bindings routed-bindings.json --context context-ir1101.json
rosetta check-cybervision dual-source.json --context context-ir8340.json
rosetta check-cybervision dual-source.json --context context-ir1835.json  # expected status 2
```

Supply exactly four fields as shown in [the IR8340 example](../fixtures/manager-cybervision/context-ir8340.json).
The `monitoring` value is `layer-2`, `layer-3` or `both`. The checker requires
at least two distinct resolved sources for `both`. This conservative rule
keeps the routed and switched examples separate. A port name alone cannot
prove which role the device actually uses. The IR1835 case deliberately
requests Layer 2 monitoring outside its documented scope.

Rosetta checks the documented lower bounds for Control Components and Center
for a limited set of release trains. The supported input format uses three
or four numeric components. The Control Components trains checked here are
20.15, 20.16, 20.18, 26.1 and 26.2. Center input is limited to 5.x, starting
at 5.0.0. Other trains remain unreviewed. A version comparison cannot establish
that a build exists or that it is compatible with the device, Manager, sensor
or Center. The result always leaves controller readiness unverified. The
schema and sample conflict still returns status 1 after a valid context check.

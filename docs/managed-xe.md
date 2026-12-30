# Controller-managed IOS XE

Select `iosxe_sdwan` for a Catalyst SD-WAN cEdge. The autonomous `iosxe` profile rejects the `sdwan` tree. The offline renderer emits a native configuration fragment for review. It has no access to Cisco SD-WAN Manager and does not onboard an edge.

## Scope

- [Secure internet gateways](managed-sig.md) explains how to check service routes, weighted tunnel pairs, Manager CLI add-on syntax and the scope of a Controller policy.
- [System commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html) cover the modeled hostname, system IP, site ID, organization and Validator IP or DNS name. Routers at one site share a site ID. Each system IP must be unique. The local option assigns the Validator role and is excluded from the edge profile.
- [Tunnel interface commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html) cover selected encapsulations and colors, explicit service enables and disables, loopback binding and TLOC extension. A color restriction stays on the color command. This profile does not infer which services are enabled by default. A service rule by itself is a fragment. Check the effective service list and exposure before approving a change.
- [OMP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html) cover explicit shutdown and graceful restart settings, IPv4 and IPv6 global connected, static and BGP advertisements. VRF-specific OMP redistribution and route policy require additional mappings.
- [Controller examples](../fixtures/hardware/iosxe_sdwan.json) include site-based centralized policy. The edge profile recognizes selected [prefix objects](routing-policy.md) under `policy lists`. It rejects centralized control-policy definitions and apply-policy activation.

## Qualification

Start with the [research cases](../fixtures/research/iosxe_sdwan.json) and [expected models](../fixtures/typed/iosxe_sdwan.json). These contain synthetic values. The commands and dependencies vary by release and management workflow. A collection of snippets cannot replace a complete bootstrap or template.

Use an isolated claimed cEdge with the intended Manager, Validator and Controller releases. Record the management mode, configuration group or template revision, effective variable values after sanitization, and previous state. Preview the full rendered diff, check dependencies on transport and service VPNs, and reject unrelated changes. Verify the intended device is selected before lab deployment.

Confirm the resulting system identity, control connections, authorized TLOC colors, BFD paths, OMP advertisements and traffic disposition. Test failure and recovery, then restore the previous revision and compare configuration and operational state. Store only a reviewed, sanitized subset with references to the exact builds. None of those controller or traffic tests has been performed here.

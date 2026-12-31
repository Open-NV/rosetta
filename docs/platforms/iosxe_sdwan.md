# Cisco IOS XE Catalyst SD-WAN

## Scope and release boundaries

Catalyst SD-WAN is an IOS XE operating mode with overlay control, management and policy semantics. Examples show native cEdge device CLI fragments. A working overlay also needs provisioned identity, certificates, control components, transport reachability and compatible management releases.

See [local IPv4 and IPv6 filters](../managed-policy.md) and [compare two saved configurations with a Manager preview](../../fixtures/manager/local-acl/README.md). These examples use synthetic data. An onboarded router is still needed to test enforcement.

## Lab constraints

Use a licensed Catalyst 8000V controller-mode image or supported edge hardware with SD-WAN Manager, Validator and Controller services. Autonomous IOS XE lacks Catalyst SD-WAN overlay control and management. Commands can be restricted or reconciled by attached templates. Controller-managed devices can be in Manager mode or CLI mode. Verify the qualified-command reference and manager/device release pairing.

## Documented syntax variations

Feature templates, device templates, CLI templates and centralized policies have distinct management roles. CLI writes can be locked or overwritten in Manager mode. CLI template command qualification and syntax vary by device and release. Manager 20.12.x documentation describes a change in where controller CLI policies are configured.

## Cisco source references

- [IOS XE Catalyst SD-WAN CLI templates](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html)
- [SD-WAN overlay bring-up](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/cisco-sd-wan-overlay-network-bringup.html)
- [SD-WAN device configuration modes](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/configure-devices1.html)
- [CLI add-on templates and release floor](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-add-on-feature-templates.html)


## Additional Cisco references

- [IOS XE SD-WAN system commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html)
- [IOS XE SD-WAN BGP guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html)
- [IOS XE SD-WAN OMP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html)
- [IOS XE SD-WAN interface commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

## Fixture coverage

The matching `fixtures/research/iosxe_sdwan.json` file contains original, synthetic CLI fragments. Values use documentation/example ranges, key and community fields use explicit lab placeholders. Every record states its scope and dependencies.

## How to read the command evidence

The [profile inventory](../../inventory/platforms/iosxe_sdwan.md) links individual features to selected headings in Cisco's [qualified CLI reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-introduction.html). A link covers the indicated form only. Check each command history, restrictions and parent mode, then verify the target product ID, Manager version and device release. Some guides span multiple release trains. A command introduced in a later train can contradict an older general statement, as in [managed HSRP](../first-hop.md).

Use a disposable onboarded branch with a rollback path for template preview and attachment. Compare the preview, controller job result, effective device configuration, operational state and restoration of the baseline. Never infer controller delivery from standalone IOS XE, a shared YANG path or a successful offline parse.

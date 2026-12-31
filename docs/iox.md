# Cisco IOx enablement

For classic IOS on IR809 and IR829 routers, see [IR800 guest controls](ios-ir800.md). The rest of this page covers IOS XE.

On IOS XE, the `iox` projection models only the affirmative global command `iox` on autonomous IOS XE and Catalyst SD-WAN IOS XE. It renders `iox` and returns the profile-bound data `{"profile": "iosxe", "enabled": true}` or the equivalent `iosxe_sdwan` profile value.

Cisco documents `iox` as global configuration enablement in the [IOS XE 17.13 Programmability Command Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/command/1713/b_1713_programmability_cr/programmability.html). Cisco's [Catalyst SD-WAN qualified command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appqoe-commands.html) qualifies the same command for IOS XE Catalyst SD-WAN 17.5.1a and says it enables DRE or UTD containers. The [Catalyst SD-WAN integration guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/integrations/integrations-guide/3rd-party-integration-sdwan/3rd-party-integration-sdwan-config-hi-level.html) describes IOx activation as a separate prerequisite for custom applications in Manager 20.16.x, and says it is not required from 20.18.1. Confirm target release and Manager behavior before using this setting.

The model stops at service enablement. It does not create or install an application, set resource limits, configure virtual interfaces, attach a workload, or activate or start an application. The setting requires compatible platform hardware and available IOx resources. Validate platform support, remaining capacity, and the resulting device configuration before deployment.

## Synthetic profile variants

- Autonomous IOS XE: `iox`
- Managed Catalyst SD-WAN IOS XE: `iox`
- Both produce only the profile-specific enabled state. No app package or workload is implied.

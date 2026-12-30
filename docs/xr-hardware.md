# IOS XR firmware and chassis settings

Rosetta reads and writes selected settings from a saved IOS XR configuration. It never installs software, programs firmware, turns off a card or restarts a router. The [examples](../fixtures/hardware/iosxr.json) come from Cisco documentation. The [expected results](../fixtures/hardware-baseline/iosxr.json) describe what Rosetta should preserve. None of these cases has been verified on hardware.

## Automatic firmware upgrades

A field-programmable device (FPD) can need new firmware during a software upgrade. These three settings answer different questions.

| Setting | What it controls |
|---|---|
| `fpd auto-upgrade enable` or `disable` | Whether the router automatically upgrades eligible components |
| `fpd auto-upgrade include pm` or `exclude pm` | Whether power modules participate on supported Cisco 8000 models |
| `fpd auto-reload enable` or `disable` | Whether an eligible line card can restart automatically after a successful upgrade |

For example, this fragment allows automatic upgrades, leaves power modules out and turns off automatic line card reload.

```text
fpd auto-upgrade enable
fpd auto-upgrade exclude pm
fpd auto-reload disable
```

Omitted settings stay unspecified. A disabled automatic reload can leave newer firmware waiting for activation. Check the maintenance window, card redundancy and active and programmed firmware versions separately. A power module override or an enabled reload without an explicit enabled upgrade needs review against the full configuration.

The [Cisco 8000 command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html) describes a change to the default power module policy in 24.3.1. The [8000 upgrade guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/b-setup-and-upgrade-cisco8k/m_upgrading_fpd_on_cisco_ios_xr_software-8k.pdf#page=10) identifies affected models. Verify both the release and the part number. For ASR 9000, use the [64-bit XR command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/system_management/command/reference/b-system-managment-cr-asr9000/hardware-redundancy-and-node-administration-commands.html) and [upgrade guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/system-setup/configuration/guide/b-system-setup-cg-asr9000-26xx/m_upgrading_fpd_on_cisco_ios_xr_software.html). The examples use the explicit XR switches. Bare System Admin commands, installation steps, session commits and manual reloads are outside the saved configuration.

## Cisco 8000 power and monitoring

| Saved setting | What to check on the router |
|---|---|
| `hw-module npu-power-profile` | A Q200-based 8200 takes one router-wide profile. On a Q200-based 8800, the fabric cards share a profile and individual line cards can differ. |
| `power-mgmt configured-power-capacity` | Compare the chassis ceiling in watts with minimum demand and installed supply capacity. |
| `power-mgmt feed-redundancy` | Check single or dual fault protection and watts **per feed** against wiring and supply specifications. |
| `hw-module shutdown location` | A specified line card loses power. Verify the rack, slot and affected links before planning an outage. |
| `hw-module fabric-fec-monitor disable` | Check fabric alarms separately from error correction on Ethernet ports. |

This modular example requests distinct profiles for the fabric and the line card in slot 1.

```text
hw-module npu-power-profile card-type FC high
hw-module npu-power-profile card-type LC low location 0/1/cpu0
```

Rosetta writes `CPU0` for either spelling of the processor name. It rejects duplicate locations within a list and combinations of fixed and modular profiles. It accepts positive watt values that fit in an unsigned 32-bit number. The router's limits depend on the supplies and chassis.

The [Q200 hardware guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html) calls for a chassis restart for a fixed or fabric profile and a card reload for a line card profile. It excludes Q100 systems and rules out high mode on 88-LC0-36FH-M and 88-LC0-34H14FH. A slot number cannot establish which card is installed. Compare each requested mode with the active mode on matching hardware.

Check the [hardware command history](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html) for availability. Cisco lists node shutdown from 7.0.12, the power ceiling from 7.11.1, feed redundancy from 24.1.1 and fabric monitor control from 24.2.11. [ASR 9000 System Admin slice power settings](xr-slice.md) use a separate configuration context.

## What a passing offline test means

The tests check that Rosetta can read the saved settings, reproduce them and reject conflicting input. `check-device` still flags the need for human review. The tests cannot verify the power budget, service continuity, hardware activation or rollback. No virtual router result substitutes for checking card state, supply redundancy and recovery on a disconnected chassis.

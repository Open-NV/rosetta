# Recovery and restart settings

The examples use disposable systems and documentation-backed assumptions. Keep an independent console and a verified way to restore service. Rosetta performs no reset, activation, switchover or key provisioning.

## VyOS

The [configuration history and rollback cases](../fixtures/research/vyos.json) set the number of retained revisions and choose the action for an unconfirmed commit. The [CLI guide](https://docs.vyos.io/en/rolling/cli.html) distinguishes restoring the last completed configuration with `reload` from restarting with the saved configuration through `reboot`. These actions can lead to different configurations if a previous commit was never saved. The modeled preference does not issue a commit or start a timer.

| Explicit option | Typed system config field | Scope |
| --- | --- | --- |
| `config-management commit-revisions` | `vyos-commit-revisions` | 1–65535 revisions |
| `config-management commit-confirm action` | `vyos-commit-confirm-action` | reload or reboot |
| `watchdog module` | `vyos-watchdog/module` | A single driver name. Verify that the kernel provides it. |
| `watchdog timeout` | `vyos-watchdog/timeout` | 1–65535 seconds |
| `watchdog shutdown-timeout` and `reboot-timeout` | Corresponding leaves under `vyos-watchdog` | 60–65535 seconds each |

Bounds follow the [pinned configuration management definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_config-management.xml.in) and [watchdog definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_watchdog.xml.in). Rosetta leaves omitted options absent. It requires at least one explicit watchdog attribute. The [watchdog guide](https://docs.vyos.io/en/rolling/configuration/system/watchdog.html) warns about short timeouts. A platform may enforce a tighter interval or lack the requested device.

A virtual kernel with softdog can test a software timer. The [physical watchdog case](../fixtures/hardware/vyos.json) depends on firmware, driver support and a hardware watchdog. For either test, compare the effective intervals with the requested values and verify a normal shutdown first. Record boot cause, traffic loss and recovery in an isolated lab. The [offline device checks](device-check.md) flag both watchdog settings and the unconfirmed-commit fallback for review.

## Switch hardware

The [EOS chassis cases](eos-chassis.md) require compatible hardware. Verify synchronization and protocol recovery separately. The [classic IOS stack case](../fixtures/hardware/ios.json) selects an existing entitlement for one member of a Catalyst 3750-X stack, following the [IOS 15.0(1)SE reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html). Review licensing, member numbering and boot behavior before any hardware experiment.

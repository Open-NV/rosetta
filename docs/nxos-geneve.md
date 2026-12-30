# Nexus GENEVE hardware setting

The [Nexus 9000 command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_g_cmds.html) lists `geneve enable` in two places. Rosetta preserves each one separately. A missing command leaves that setting unspecified. An explicit `no` records a disabled setting.

| Where the command appears | Field under `nxos-geneve` |
|---|---|
| Global configuration | `global-enabled` |
| Under `analytics` | `analytics-enabled` |

The global form can appear on its own.

```text
geneve enable
```

The following example includes [analytics feature activation](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x.pdf#page=527) and explicitly disables the setting in that context.

```text
feature analytics
analytics
 no geneve enable
```

When the analytics section appears alone, `check-device` reports that feature activation needs confirmation. Rosetta does not insert it. The two settings can be recorded together for review. The command reference does not establish how a given switch resolves conflicting scopes.

## What to verify on a switch

The [examples](../fixtures/hardware/nxos.json) cover the hardware setting only. They provide no tunnel, virtual network identifier, GRETAP interface or forwarding configuration. Check the switch model, ASIC, release and analytics support first. Compare the saved configuration under both scopes with the original input, including whether negation restores an omitted default. Use a controlled traffic source and compare packet handling before and after the change. Retain the observed results and restore the previous state. The [offline tests](../tests/opennv/test_nxos_geneve.py) exercise syntax and review warnings only.

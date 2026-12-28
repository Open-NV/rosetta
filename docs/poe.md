# Ethernet port power

Rosetta models the administrator's requested settings in `interfaces/interface/config/ethernet/poe`. The platform on the Ethernet container controls accepted forms. An omitted limit leaves the effective limit unknown. `check-device` flags changes for physical review, including a standalone Nexus feature activation. The offline merge rejects changes within a populated Ethernet settings block so a reviewer can see the entire replacement.

| Scope and source | Supported input in this subset | What a reviewer should check |
|---|---|---|
| [Catalyst 3750-X IOS](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/12-2_53_se/command/reference/3750xcr/cli1.html) | Auto or static, optional maximum 4,000–30,000 mW, never, policing with an omitted action or explicit log or errdisable | Power reservation under supply failure and actual overdraw action |
| [Autonomous Catalyst 9300 IOS XE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/int_hw/b_1718_int_and_hw_9300_cg/configuring_poe.pdf#page=9) | The same modes with the 4,000–60,000 mW UPOE range | Model, power supply and per-port rating. Higher-power SKUs need separate evidence. |
| [Managed XE qualified commands for 17.4.1a](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html) | Automatic negotiation, optional 4,000–60,000 mW ceiling, or never | Check the Manager preview and power sourcing capability of the exact Ethernet port. The [ISR 1100 flex ports](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/bridging/ios-xe-17/bridging-book-xe.pdf#page=24) cannot provide PoE. The upper CLI value is a syntax bound. |
| [Nexus 93108TC-FX3P NX-OS](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/power-over-ethernet/configuration/configuring-power-over-ethernet.pdf#page=11) | Feature activation, UPOE limits 4,000–60,000 mW, auto, static, never, explicit policing actions | Feature state, interface administrative state and budget across powered ports |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-ethernet-ports) | Disable power, class 0–6 or whole watts 0–60 | Class 0 and a zero-watt limit have different meanings. Explicit limits can change LLDP power negotiation. |

[Examples and bench plans](../inventory/hardware.md) include the exact hardware assumptions for every case. [Tests](../tests/opennv/test_poe.py) cover boundary values, omitted limits, incompatible syntax, duplicate settings, model mutations and round trips. These controls are scoped to the named Ethernet port forms. A syntactic match cannot identify a copper port, power controller, line card or the device attached.

## Validation on a load bench

1. Identify the switch, release, port hardware, active supplies and endpoints. Check controller status and record available power with full and reduced redundancy.
2. Keep unrelated equipment disconnected. Use an approved test load and an independent measurement device. Static reservation can consume the budget before detection. Disabling power or triggering the error action can cut service.
3. Compare running and saved settings, advertised class, actual draw, controller logs and power state. Include load changes and verify the expected policing and recovery behavior.
4. Restore the initial settings, then verify the power budget, link state and endpoint recovery. Keep sanitized evidence by port and release. Virtual guests do not close these checks.

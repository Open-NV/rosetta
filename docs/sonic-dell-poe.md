# Dell Enterprise SONiC PoE subset

This offline adapter models a small, explicit subset of the Dell Enterprise
SONiC PoE CLI. It is separate from community SONiC CONFIG_DB and does not
claim that a platform, interface, power budget, or attached powered device has
been hardware validated.

Dell's article says PoE is supported in Dell Networking Edge Standard SONiC
4.0 and later. For Dell SONiC 4.1 it specifically names N3248PXE-ON,
E3248PXE-ON, and E3248P-ON. PoE can only be enabled on copper ports, and port
eligibility varies by platform. Check the exact release and hardware support
before applying a rendered configuration.

The examples select class-based or dynamic power management. A port can
explicitly enable or disable PoE, select dot3bt or dot3bt+legacy detection
and request critical, high, medium or low priority.

The parser accepts up to 64 ports to bound input size. Actual power-sourcing
capacity depends on the switch. The documented port spelling is
`Eth slot/port[/subport]`. This profile uses one to three digits per
positive component.

The following fragment enables PoE on a single port.

```text
poe power management dynamic
interface Eth 1/1
 no poe disable
 poe detection dot3bt
 poe priority high
 exit
```

Dell says PoE is enabled on all ports by default, the default detection mode
is `dot3bt+legacy`, and default port priority is `low`. The model preserves
omissions. A port with only a priority setting does not gain
an explicit `no poe disable`, and a global-only configuration has no empty
port list. An explicitly supplied `no poe disable` stays distinct from the
default enabled state. At least one global or per-port setting is required.
An interface block with no PoE setting is rejected. It does not model watt
limits, class reservations per port, timers, faults, counter resets, or
power-cycle operations.

For operational checking, Dell documents `show poe` and
`show poe port info Eth 1/1`. Validate available and consumed system power,
port eligibility, requested and assigned class, delivered power, and fault
status on the supported physical switch. These fixture tests check parsing,
YANG validation, and canonical render round trips only. They do not test PoE
hardware or forwarding behavior.

Source: [Dell Networking SONiC: Power Over Ethernet, article 000218146](https://www.dell.com/support/kbdoc/en-us/000218146/dell-networking-sonic-power-over-ethernet)

## Offline replay

Save the example as `switch.cfg` and run these commands with Rosetta installed.

```sh
rosetta parse-dell-poe switch.cfg > switch.json
rosetta translate-dell-poe switch.json > rendered.cfg
```

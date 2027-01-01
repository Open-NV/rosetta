# Cooling controls and sensor polling

An Arista switch can remove a line from its running configuration when an
operator restores automatic protection. A configuration comparison needs to
account for both the command the operator issued and the state the switch
reported afterward.

## Arista EOS

This example restores automatic fan control and shutdown on both faults.

```text
environment overheat action shutdown
environment insufficient-fans action shutdown
environment fan-speed auto
```

Rosetta preserves the explicit commands in its OpenNV YANG extension.

```json
{
  "opennv-rosetta:device": {
    "eos-environment": {
      "profile": "eos",
      "overheat-action": "shutdown",
      "insufficient-fans-action": "shutdown",
      "fan-speed": {"mode": "auto"}
    }
  }
}
```

The two shutdown policies are independent. Rosetta also recognizes the
`no` and `default` forms of each command and preserves which form was used.
A missing line does not tell Rosetta which reset was issued. When an input
contains conflicting instructions for the same control, check the changes in
sequence. Combining them in one desired configuration would lose their order.

**Review any override before deployment.** Rosetta flags each shutdown
override and manual fan speed for review, even if the switch returned
the same setting. It recognizes fixed speeds from 30 to 100 percent.
[Arista’s environment guide](https://www.arista.com/en/um-eos/eos-environment-commands)
warns that overriding thermal protections can damage equipment and requires
vendor guidance. The override cases in this repository are synthetic tests.

On [cEOSarm-lab 4.35.8M](../fixtures/captures/eos/environment/trial-1/provenance.json)
we tested each of the three controls with all three reset forms. Each pair
started with a clean configuration, set an override and restored normal
control. The [two reads after each change](../fixtures/captures/eos/environment/trial-1/observations.json)
showed each override and then its removal. An empty result alone cannot
pass a reset check. The test must first observe the corresponding override.

## SONiC

In CONFIG_DB, `ASIC_SENSORS` controls the poller for the switch chip.
The [SONiC model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-asic-sensors.yang)
allows intervals from 1 to 999 seconds. A saved interval can coexist with
a disabled poller. Rosetta keeps an omitted administrative setting distinct
from an explicit enable or disable.

The [first nine cases](../fixtures/captures/sonic/campaigns/sonic-chassis-9/manifest.json)
and [four additional cases](../fixtures/captures/sonic/campaigns/sonic-thermal-4/manifest.json)
ran in a single SONiC virtual switch alongside cEOS. All 13 matched the
submitted fields in CONFIG_DB. Together the eight sensor examples cover
both endpoints with each administrative state, both endpoints with status
omitted, an intermediate interval and a status-only change.

## Repeat the checks

Run saved examples without Docker from a [development checkout](project-guide.md#try-it-offline).

```sh
python -m tools.replay_snippets --feature 'Environmental alarms' --jobs 4
```

With the [local lab images](../lab/README.md#parallel-lab-batches) installed,
run this fixed batch. Both guests fit in 6 GiB plus the runner’s memory
reserve. It takes command input only from the checked-in test plans.

```sh
python -m lab.batch --eos environment \
  --sonic campaign-chassis-9.json --sonic campaign-thermal-4.json
```

These results cover configuration handling. On real hardware, compare
sensor inventory and polling times, fan status and alarm delivery against
the hardware guide for that model. Use vendor-approved diagnostics. Do
not obstruct cooling, disconnect fans or induce an overheat condition.

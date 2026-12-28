# SONiC chassis and thermal polling

Rosetta maps explicit CONFIG_DB settings to `device/sonic-chassis`. The [nine-case plan](../lab/sonic/campaign-chassis-9.json) uses [synthetic data](../fixtures/research/sonic.json). These tests belong in disposable databases. Applying the examples on physical equipment could change module power state, stop thermal polling or disrupt forwarding.

| Table and pinned model | Scope and assumptions |
|---|---|
| [ASIC_SENSORS](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-asic-sensors.yang) | Preserve explicit enable or disable and poll intervals of 1 through 999 seconds independently. This controls polling only. Alarm thresholds, sensor availability and service cadence need platform checks. |
| [CHASSIS_MODULE](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-chassis-module.yang) | Administrative state belongs to a named line card, fabric card, DPU or switch host. Power-on delay and graceful shutdown timeout apply only to SWITCH-HOST. A zero timeout requests immediate power-off and must remain distinct from an omitted value. |
| [SYSTEM_PORT](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-port.yang) | Preserve hostname, ASIC namespace and physical Ethernet interface as a composite key. Each row carries both core indices, queue count, speed, switch ID and global port ID. Check physical topology and the actual number of queues separately. |

The [common type definitions](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-templates/sonic-types.yang.j2) allow one or two digits after ASIC with mixed case. The adapter narrows the model to Ethernet port names, simple hostnames, complete system port rows, canonical decimal strings and unique system port IDs in a single input. It preserves explicit fields without expanding defaults. These assumptions exclude partial updates.

## Reproducing the database trial

Use the [isolated SONiC VS runner](../lab/sonic/) after the previous guest is removed. Use a fresh cache for each rerun with the pinned image and locally verified build ID. The exporter refuses to overwrite historical captures.

```sh
spec=lab/sonic/campaign-chassis-9.json
bash lab/sonic/run.sh campaign "$spec"
bash lab/sonic/run.sh export-campaign "$spec" fixtures/captures/sonic/campaigns/sonic-chassis-recheck
```

The schema snapshot and VS build have separate revisions. Even a matching database readback leaves service consumption, reboot persistence, sensor readings, BMC timing, inter-ASIC communication and forwarding behavior open.

## Observed result

[Docker VS master.1318746-cbd805516](../fixtures/captures/sonic/campaigns/sonic-chassis-9/) retained the selected keys and values in all nine cases. The test covered four thermal polling configurations, three module policies and two pairs of system ports.

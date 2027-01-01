# Test LLDP on a private Ethernet link

Use the [local cEOS image](../README.md) and [SONiC VS image](../../sonic/README.md) with the checked-in launchers. To replay saved examples without a guest, run `python -m tools.replay_snippets --feature LLDP`.

```sh
python -m lab.batch --eos lldp --sonic campaign-lldp-10.json --plan
python -m lab.batch --eos lldp --sonic campaign-lldp-10.json
```

The guests can run simultaneously. Each has one CPU and 3 GiB of memory. They have independent private links. This check does not connect the two systems. The launcher removes each guest after its batch. Omit the SONiC option for the Ethernet trial alone.

## What went over the link

The switch applies a five-second send interval, a 37-second advertised lifetime and a three-second restart delay. Ethernet1 connects to a synthetic peer entirely inside the isolated guest. Each step allows eight seconds to settle, then measures for 12 seconds. The peer announces a new identity every step. The check looks for that specific name in the switch’s neighbor table so a stale entry cannot satisfy the next step.

| Ethernet1 setting | Announcements at the peer | New neighbor on the switch |
|---|---:|---|
| Both directions on | 3 | Yes |
| Sending off | 0 | Yes |
| Receiving off, sending back on | 2 | No |
| Both directions restored | 3 | Yes |

All eight received frames advertised a 37-second lifetime. These short windows do not measure exact send intervals, entry expiry or hardware forwarding. See the [observations](../../../fixtures/captures/eos/lldp/trial-4/observations.json) and [image and runner details](../../../fixtures/captures/eos/lldp/trial-4/provenance.json).

## Why the earlier checks stopped

1. [The first check](../../../fixtures/captures/eos/lldp/trial-1/observations.json) expected every applied command to reappear.
2. [A persistent CLI session](../../../fixtures/captures/eos/lldp/trial-2/observations.json) showed that normal configuration output omitted `lldp run`. The check now rejects an explicit disable and tests the effect independently.
3. [A socket inside the switch](../../../fixtures/captures/eos/lldp/trial-3/observations.json) counted zero outgoing frames. The final trial measured frames at the other end of the link and tested incoming advertisements separately.

[The SONiC results](../../../fixtures/captures/sonic/campaigns/sonic-lldp-10/manifest.json) cover ten CONFIG_DB writes and reads in the first batch. They leave packet behavior and daemon support open. The [offline tests](../../../tests/opennv/test_eos_lldp_lab.py) compare the saved cEOS settings with the indexed examples and check that a wrong neighbor or unexpected transmission fails the corresponding step.

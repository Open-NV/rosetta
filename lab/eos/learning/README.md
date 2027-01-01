# When does a switch send a reply to other ports?

A switch normally remembers which port sent a frame. In this test, when we turned learning off for one port, replies to new devices on that port also reached two other ports. Turning learning off for the VLAN affected both test devices. Turning it back on restored delivery to the intended port.

[Switch observations](../../../fixtures/captures/eos/learning/observations.json) · [Image and test details](../../../fixtures/captures/eos/learning/provenance.json) · [Parallel run](../../../fixtures/captures/batch/mac-learning.json) · [Supported settings](../../../docs/mac-learning.md)

## What we observed

The Arista cEOSarm 4.35.8M switch had ports 2, 3, 4 and 5 in VLAN 314 and port 6 in VLAN 315. Each step used fresh source addresses on 2 and 3. Both devices sent four broadcasts each. Port 4 received all eight, then sent four replies per device. We read the running configuration before and after the traffic and checked the dynamic MAC table.

| Change | Sources learned on ports | Ports receiving replies to device 2 | Ports receiving replies to device 3 |
| --- | --- | --- | --- |
| Initial settings | 2, 3 | 2 | 3 |
| Disable port 2 learning | 3 | 2, 3, 5 | 3 |
| Also disable VLAN 314 learning | None | 2, 3, 5 | 2, 3, 5 |
| Re-enable port 2 only | None | 2, 3, 5 | 2, 3, 5 |
| Re-enable VLAN 314 | 2, 3 | 2 | 3 |
| Disable port 3 learning | 2 | 2 | 2, 3, 5 |
| Reset port 3 and disable learning on empty Port-Channel21 | 2, 3 | 2 | 3 |
| Reset Port-Channel21 | 2, 3 | 2 | 3 |

Each listed receiver got four copies per destination, one per transmitted reply. Of 64 replies, 40 went to one port and 24 went to three ports. Port 6 received none. All eight pairs of configuration reads matched. Restoring defaults removed the corresponding disable lines. Port-Channel21 had no active members, so we could only check its configuration. Existing entries, aging, restarts and hardware forwarding need separate tests.

## Repeat the check

For a parser change, use `python -m tools.replay_snippets --feature mac-learning`. The [offline tests](../../../tests/opennv/test_learning_batch.py) also check the saved traffic counts, table entries and recovery.

For a live run, prepare the [Arista](../README.md) and [SONiC](../../sonic/README.md) images locally. From the development checkout, preview which guests fit together.

```sh
python -m lab.batch --eos learning --sonic campaign-learning-7.json --plan
python -m lab.batch --eos learning --sonic campaign-learning-7.json
```

Both guests ran in parallel on separate private networks. The batch took 171.4 seconds, including startup and cleanup. The [SONiC guest](../../../fixtures/captures/sonic/campaigns/sonic-learning-7/manifest.json) finished its seven database checks in 57.5 seconds while Arista was running. Use `--eos learning` alone to repeat the traffic check. The switch waits for its private ports to become ready before the first sample.

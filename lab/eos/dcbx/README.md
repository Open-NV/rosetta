# What did the switch advertise?

Two independent trials used the local [cEOSarm-lab 4.35.8M image](../README.md).
Each disposable guest used one CPU and 3 GiB of memory with no outside network.

## Replay the observations

Run these checks from the repository root. They need no image.

```sh
python -m pytest -q tests/opennv/test_eos_dcbx.py tests/opennv/test_eos_dcbx_lab.py
python -m tools.replay_snippets --platform eos --feature "Storage Ethernet" --feature "Lossless Ethernet"
```

The regression tests require Rosetta to report the known mismatches.
[The configuration guide](../../../docs/eos-dcbx.md) shows the model and its limits.

## Final configuration versus intermediate changes

The [first run](../../../fixtures/captures/eos/dcbx/campaign.json) submitted
[ten changes](../campaign/dcbx-v1.json). All were accepted. Eight still
matched the final configuration, including the class and bandwidth commands.
Later assignments to individual ports superseded the common iSCSI priority
and CEE replaced IEEE. That single final read could not verify the earlier settings.

The [second run](../../../fixtures/captures/eos/dcbx/observations.json)
recorded the selected configuration and inspected LLDP advertisements at the
peer after **each** change. It waited seven seconds after the commands, then
observed the isolated peer port for twelve seconds. LLDP was configured with a
five-second interval and a 37-second lifetime. The receiver recorded only
application tuples, the PFC enable bitmap, CEE presence and the lifetime.

| Step | Frames | Observed at the peer |
|---|---:|---|
| LLDP alone | 2 | Ordinary LLDP without DCBX |
| IEEE mode with iSCSI shorthand | 3 | TCP/SCTP ports 860 and 3260 both at priority 5 |
| Individual priorities | 2 | The two ports at 3 and 4, EtherTypes 35078 and 35092 at 3, UDP 4791 at 3 and the combined transport selector for port 443 at 6 |
| Request priority 3 no-drop | 2 | Same six assignments. PFC enable bitmap 0 instead of 8. |
| CEE mode | 2 | CEE information present. The CEE application payload was not decoded. |
| Disable DCBX | 2 | LLDP continued without the selected DCBX information |
| Clear applications and return to IEEE | 3 | Empty application table. PFC enable bitmap still 0. |

The switch accepted both PFC commands. Neither appeared in the selected
configuration after that step or in the three subsequent reads. Check the
exact target hardware before using any of the examples. The peer is a
passive observer. No storage session, negotiation, queue scheduling,
congestion or pause-frame response was tested.

The [receiver](frames.py) decodes IEEE application and PFC information using the
[LLDP TLV layout](https://github.com/wireshark/wireshark/blob/master/epan/dissectors/packet-lldp.c).
The [review](review.py) checks every observation against the requested model.
Loss of the ordinary LLDP control cannot count as successful removal.

## Repeat on a fresh guest

```sh
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh campaign-dcbx
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh dcbx
```

Each command returns 1 on the recorded discrepancies. Inspect the new
`captures/campaign` and `captures/dcbx` directories under the respective
private cache roots. Keep session logs private and compare the selected
settings with a sanitized capture from your own switch.

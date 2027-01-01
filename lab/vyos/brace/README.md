# Compare the two VyOS configuration views

The [seven commands sent to the guest](candidate.set) match the recorded third trial and its runner. The readback audit compares those commands with the saved configuration.

The [nested example](expected.cfg) and [command example](expected.set) are **expected outputs** for a synthetic seven-command lab. Both are hand-written. Neither came from a guest. They cover an Ethernet port, a description with spaces, IPv4 and IPv6 on VLAN 410, a loopback, a discard route and an NTP server.

## What happened in the lab

Three isolated guests ran in sequence. Docker removed each before the next started. The host slept during the first two attempts.

| Attempt | Observed result |
|---|---|
| [First](../../../fixtures/captures/vyos/brace/trial-1.json) | The runner timed out. No stage record survived, so the point of failure is unknown. |
| [Second](../../../fixtures/captures/vyos/brace/trial-2.json) | The ISO passed signature and digest verification. The runner timed out waiting for the login prompt. |
| [Third](../../../fixtures/captures/vyos/brace/trial-3.json) | The verified image booted, returned both configuration views after commit and shut down. All seven selected paths matched. |

The third guest used the same plan as the second. After commit, [nested configuration](../../../fixtures/captures/vyos/brace/running-readback.cfg) matched the hand-written tree. The [command list](../../../fixtures/captures/vyos/brace/running-readback.set) printed the NTP server address without quotes. The first host export stopped at that difference. We added this exact spelling to the allowed list and reprocessed the same two saved outputs. No additional boot was needed.

Both views contain the same seven settings as the commands sent to the router. This confirms the selected paths in running configuration. It leaves full boot-file replacement, restart persistence, packet forwarding and time synchronization untested.

```sh
rosetta check-device vyos fixtures/captures/vyos/brace/running-readback.cfg \
  --readback fixtures/captures/vyos/brace/running-readback.set
```

## Reproduce

Run the [offline tests](../../../tests/opennv/test_vyos_brace_lab.py) with `python -m pytest -q tests/opennv/test_vyos_brace_lab.py`. To check the example files directly, run the following from the repository root.

```sh
rosetta check-device vyos lab/vyos/brace/expected.cfg --readback lab/vyos/brace/expected.set
```

For a fresh lab attempt use an idle host with the [VyOS lab image, rolling ISO and detached signature](../README.md) already available. Run `python lab/vyos/brace/capture.py` from an interactive terminal. The runner uses the local image, a single CPU, an isolated virtual Ethernet interface and no Docker network. It checks the ISO before boot and removes its own container on exit. It never installs VyOS.

The runner prints the path of a private directory. The `stages` file contains only milestone names. Leave unfiltered console output and the password out of the repository. When both views are available, the runner checks selected paths against a fixed list and writes two files under `selected/`. Check their exact contents and compare them with `rosetta check-device vyos running-readback.cfg --readback running-readback.set` from that directory. A mismatch needs review before publishing evidence. The [VyOS CLI guide](https://docs.vyos.io/en/1.5/cli.html) describes both commands.

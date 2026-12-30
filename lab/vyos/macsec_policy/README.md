# VyOS MACsec policy changes

On the [2026.12.24-0014 rolling guest](../../../fixtures/captures/vyos/macsec-policy/trial-1/provenance.json), we read the nonsecret settings after four commits. The last change restored the five original lines exactly. These are observations from one live boot.

| Commit | Change | Selected lines |
|---|---|---|
| [Initial](../../../fixtures/captures/vyos/macsec-policy/trial-1/initial.set) | Bind macsec0 to eth0, assign 192.0.2.1/30, enable encryption with GCM-AES-128 and set MKA priority 10. | 5 |
| [Priority](../../../fixtures/captures/vyos/macsec-policy/trial-1/priority.set) | Change priority to 20 and leave everything else in the selection alone. | 5 |
| [Extended](../../../fixtures/captures/vyos/macsec-policy/trial-1/extended.set) | Add 2001:db8:20::1/64, description LAB-WAN, MTU 1400 and replay window 64. | 9 |
| [Restored](../../../fixtures/captures/vyos/macsec-policy/trial-1/restored.set) | Set priority back to 10 and explicitly delete the four additions. | 5 |

The [initial public input](../../../fixtures/captures/vyos/macsec/candidate.set) and [edits](../../../fixtures/captures/vyos/macsec-policy/trial-1/changes.json) follow the [VyOS rolling MACsec configuration guide](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html). A rollback here means the listed edits returned the selected settings to their starting values. We did not restore a checkpoint or restart the router.

## Replay offline

From the repository root, run the following focused tests without Docker.

```sh
python -m pytest -q tests/opennv/test_vyos_macsec_policy{,_observations}.py
```

The [guest probe](probe.py) checks the isolated environment and starts with no existing MACsec interface. It uses the original lab's key generation and configuration process. Key material is ephemeral and stays inside the guest. After each commit, a new shell reads the active configuration. The probe sends only indexes of recognized public lines and the positions of single quotes. [The decoder](report.py) reconstructs the selected lines in the observed order from the [bounded record](../../../fixtures/captures/vyos/macsec-policy/trial-1/progress.txt). Duplicate rows, missing fields, unexpected public values, out-of-order stages and a missing final restoration fail the comparison.

Rosetta parses the returned fragments, regenerates the same settings and verifies that the priority change preserved the other settings. Each fragment references eth0, whose full configuration is outside this selection. These files omit key material and cannot provision an authenticated link by themselves.

## Run a new isolated trial

Follow the [VyOS lab prerequisites](../README.md) and use `sh lab/vyos/run.sh macsec-policy` with no other lab running. The runner verifies the ISO, boots one guest with one CPU and no external network, and removes its container on exit. Review the private output before adding a new capture.

This trial measures configuration only. The [software traffic test](../macsec/README.md) and [link recovery test](../macsec_recovery/README.md) used different guests. They do not establish traffic behavior for these edits. Key replacement, enforcement on physical ports, encrypted traffic during changes and persistence across reboots still need dedicated tests.

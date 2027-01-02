# How EOS reports two MACsec settings

[Attach, remove and reattach a translated profile](../../../docs/openconfig-macsec.md#what-happened-without-keys) with `python -m lab.batch --eos macsec-attachment`. The switch returned both keyless attachments and delivered unchanged Ethernet frames. The batch reports two failed isolation checks.

[Translate seven Cisco policies in one cEOS boot](../../../docs/openconfig-macsec.md) with `python -m lab.batch --eos macsec-portable --sonic-macsec`.

See the [license and status trials](../../../docs/eos-licensing.md) for a separate comparison of a saved profile, the license indicator and the number of secured interfaces.

**cEOS returned an explicit permission for unprotected traffic in the running configuration.** It removed that line when we withdrew the permission. It also kept the secure channel identifier (SCI) setting independent. Both reads agreed at every step.

We tested one detached profile called LAB on cEOSarm-lab 4.35.8M. No port used the profile. The lab had no keys, connected peers or test traffic. The [recorded commands and responses](../../../fixtures/captures/eos/macsec-profile/observations.json) contain only approved settings. The [run record](../../../fixtures/captures/eos/macsec-profile/provenance.json) identifies the image, runner and cleanup result.

| Step | Change in the detached profile | Lines present in both running configuration reads |
|---|---|---|
| 1 | Set the key server priority to 32 | Priority only |
| 2 | Add the SCI | Priority and SCI |
| 3 | Allow unprotected traffic | Priority, permission and SCI |
| 4 | Remove the SCI | Priority and permission |
| 5 | Withdraw the permission | Priority only |
| 6 | Delete the profile | No profile |

The switch returned the permission line before the SCI line even though we requested SCI first. The filtered profile status showed the profile name and priority. We used the running configuration to check both options. The absence of a line in a saved file cannot tell us whether someone explicitly removed it. Rosetta keeps that distinction when reading change requests.

## What still needs hardware

The [Arista EOS guide](https://www.arista.com/en/um-eos/eos-data-plane-security) explains that both peers must permit unprotected traffic for that fallback to work. It excludes the 7500E-6CFPX-LC from this feature. Actual packet protection, SCI transmission, recovery and behavior after restart remain open. Check the license and card model. On an isolated pair with an approved test plan, confirm that a link intended to require encryption stops forwarding user traffic when a secure session cannot form. Verify recovery with the device counters and a receiving endpoint.

## Repeat the checks

Replay the saved results locally without Docker.

```sh
python -m pytest -q tests/opennv/test_eos_macsec_profile.py
```

To repeat the device trial, use the [verified local cEOS image](../README.md) in its own isolated container. The runner launches one isolated switch with a one-CPU limit and removes it on exit.

```sh
cache=$(mktemp -d)
ROSETTA_CACHE_DIR="$cache" bash lab/eos/run.sh macsec
```

Review `$cache/captures/macsec/observations.json`. Check command outcomes and compare the two reads per step. A successful runner exit means the trial finished. See [how the endpoint check interprets permission for unprotected traffic](../../../docs/macsec-pair.md#arista-eos-fallback-to-unprotected-traffic).

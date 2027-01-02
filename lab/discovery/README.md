# Does an Ethernet neighbor actually see CDP?

For Cisco list selection and the isolated Arista VM Tracer trial, see [outgoing discovery filters](../../docs/cdp-filters.md).

VyOS and the discovery daemon shipped with SONiC VS both learned a synthetic peer and answered in the peer's CDP version. **VyOS used its normal configuration commands. SONiC required a manual daemon option in this trial.** We still need a supported SONiC setting that survives a service restart.

| What the peer tested | [VyOS live ISO](../../fixtures/captures/discovery/vyos-2.json) | [SONiC VS](../../fixtures/captures/discovery/sonic-1.json) |
| --- | --- | --- |
| LLDP before CDP activation | LLDP seen, no CDP reply | LLDP seen, no CDP reply |
| CDPv2 peer | Learned, one v2 reply | Learned, two v2 replies |
| CDPv1 peer | Learned, one v1 reply | Learned, two v1 replies |
| Neighbor after 22 seconds of silence | Both entries absent at their checks | Both entries absent at their checks |
| CDPv2 peer after removal | LLDP seen, no CDP learning or reply | LLDP seen, no CDP learning or reply |

The [peer](exchange.py) used a private Ethernet link inside each guest. It requested an LLDP update, listened for 2.5 seconds, sent three matching CDP frames 0.4 seconds apart, requested another update and listened for 3.5 seconds. The advertised peer lifetime was 18 seconds. A later sample establishes absence at the check, without measuring the precise expiry time. Counts cover these short windows only. The two systems used different timers.

## VyOS left an empty line of configuration

The [first trial](../../fixtures/captures/discovery/vyos-1.json) stopped because the original command list did not return after deletion. On a fresh boot the [repeat](../../fixtures/captures/discovery/vyos-2.json) compared the active commands with each expected state and continued observing the wire.

| Step | Command or observed result |
| --- | --- |
| [Select the port](../vyos/cdp_wire/plain.set) | `set service lldp interface eth0` |
| [Enable CDP](../vyos/cdp_wire/enabled.set) | `set service lldp legacy-protocols cdp` |
| Remove CDP | `delete service lldp legacy-protocols cdp` |
| [Extra line returned](../vyos/cdp_wire/restored.set) | `set service lldp legacy-protocols` |

Rosetta keeps the empty container as `vyos-lldp-legacy-parent`. That value does not enable CDP. A comparison with the original port-only configuration still reports a difference. The lab removed the parent **only after checking it was empty**. Deleting a populated parent could remove other services.

The following [six commands](../vyos/cdp_wire/med.set) set an Ethernet address, an LLDP management address and four location fields. All six matched after commit. Checking the advertisement requires a location-aware peer. The separate offline examples for SNMP, ELIN and additional coordinates follow the [VyOS LLDP guide](https://docs.vyos.io/en/rolling/configuration/service/lldp.html), [command definitions](https://github.com/vyos/vyos-1x/blob/rolling/interface-definitions/service_lldp.xml.in) and [configuration checks](https://github.com/vyos/vyos-1x/blob/rolling/src/conf_mode/service_lldp.py). No emergency services were contacted. Use synthetic locations and telephone numbers in contributions.

## What SONiC stored and what it advertised

1. [Twelve CONFIG_DB examples](../../fixtures/captures/sonic/campaigns/sonic-lldp-identity-12/manifest.json) covered the name, description and explicit settings for advertising a management address or system capabilities. All twelve read back correctly. The [LLDP model for this build](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-lldp.yang) defines the fields.
2. With identical synthetic device metadata, `sonic-cfggen` generated the same combined output from the two shipped LLDP startup templates for all twelve examples and the baseline. The [separate manager trial](#sonic-kept-advertising-its-management-address) tested delivery on a private Ethernet link. [Rosetta's device check](../../docs/lldp.md) flags these fields for review.
3. The packet test used only the baseline templates. It launched the packaged `lldpd` 1.0.16 afresh for each stage, adding [the daemon's CDP option](https://manpages.debian.org/bookworm/lldpd/lldpd.8.en.html) only for the two enabled stages. The test shortened the transmit interval to two seconds and set the hold multiplier to three. The monitor reported running as root in this restricted container on every launch. These are lab conditions. No production startup files were changed.

## SONiC kept advertising its management address

**Check the wire before relying on these settings for privacy.** On SONiC VS build `master.1318746-cbd805516`, the peer continued seeing the management address and system capabilities when the configuration asked to hide them. It even saw an advertisement after the test requested `enabled=false` along with the identity and suppression settings. Rosetta flags a request to disable LLDP for independent review even when the database matches.

| Requested change | Examples | Peer observation in each trial |
| --- | ---: | --- |
| Change the system name, description or both | 3 | The peer kept seeing the control name and original description |
| Hide one or both fields, including combinations with explicit advertisement settings | 5 | Both fields stayed visible |
| Disable LLDP and change identity and advertisement settings | 1 | The peer still saw an advertisement |
| Allow fields already present | 3 | No change needed, so these do not demonstrate delivery |

### How the service was tested

Both runs used the image's own `lldpmgrd`, `lldpd` and a private Redis instance. The test launched the processes directly and supplied synthetic port initialization events. A private pair connected `Ethernet0` to the observer. For each example the test cleared the previous global LLDP entry and assigned a different hostname through `DEVICE_METADATA`. The peer saw all twelve control names in turn and a final control name after cleanup. This confirmed the service could deliver a change to the wire.

The test then wrote the corresponding [LLDP fields](../sonic/campaign-lldp-identity-12.json) directly to the Redis key `LLDP|GLOBAL` in CONFIG_DB. It compared every stored field before and after sampling. Both runs used a two-second transmit interval and a hold multiplier of three for the baseline.

- The [first run](../../fixtures/captures/discovery/manager/run-1.json) requested an update after 2.2 seconds. Its exit code records collection only.
- The [repeat](../../fixtures/captures/discovery/manager/run-2.json) used a fresh guest and reversed the order. It waited 12 seconds for the disabled case and 2.2 seconds for the others. The peer then listened up to four seconds for an unsolicited advertisement. The runner exited with status 1 because the comparisons found differences.

[Revisions and image checksums](../../fixtures/captures/discovery/manager/provenance.json) identify both runs. This test checks the first matching frame in each window. It does not establish long-term behavior, restart persistence, timer accuracy, receive mode or behavior on another build. The complete switch supervisor and physical ports remain untested. A full switch trial should trace which component consumes the LLDP table and verify advertisements after a cold start.

Run `python -m lab.sonic.lldp_manager.run` for the periodic test. To replay both saved results offline use `python -m pytest -q tests/opennv/test_sonic_lldp_manager.py tests/opennv/test_discovery_lldp.py`.

## Repeat the checks

Replay the saved configurations locally without starting a guest.

```sh
python -m tools.replay_snippets --feature LLDP --feature CDP
python -m pytest -q tests/opennv/test_discovery_captures.py tests/opennv/test_discovery_runner.py tests/opennv/test_cdp_wire.py
```

For a live run, prepare the [VyOS](../vyos/README.md) and [SONiC](../sonic/README.md) images. Check [available capacity](../README.md#parallel-lab-batches) and then remove `--plan` to launch the guests. Each guest has its own private network. The two systems can run together.

```sh
python -m lab.batch --vyos cdp-wire --sonic campaign-lldp-identity-12.json --plan
```

The batch checks four protocol stages, exact rollback and the final management and location settings. **Expect five passes and one failure on the recorded VyOS build** if the empty parent remains. The guest's zero exit status means it finished collecting samples. The batch then reports the mismatch and exits unsuccessfully.

Run the separate SONiC template and packet trial with `python -m lab.sonic.cdp.run`. The exit status checks protocol behavior. Inspect `template_matches_baseline` separately. A true entry means the new settings produced no change in the generated startup text.

[Builds, input checksums, runner revisions and trial times](../../fixtures/captures/discovery/provenance.json) show that the SONiC packet trial ran entirely inside the first VyOS trial's time window. The saved files omit console sessions and raw packet contents. These trials do not establish reboot persistence, physical switch behavior or compatibility with every peer.

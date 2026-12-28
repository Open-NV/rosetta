# Replaying stored configuration evidence

Run from the repository root after installing Rosetta.

```sh
PYTHONPATH=. python tools/readback_audit.py
PYTHONPATH=. python tools/readback_audit.py --details
python -m pytest -q tests/opennv/test_readback_audit.py
```

The [audit](../tools/readback_audit.py) uses only the public fixture tree. It has no device connections or credential inputs. Its output includes record paths, input and observation digests, comparison classes, and review codes. It omits configuration values. The digests represent the compared text, with sorted JSON object keys for SONiC. Use each original capture manifest for the hashes of files or commands used during the live run.

## Scope

The audit discovers EOS, autonomous IOS XE and VyOS `running-readback` files paired with actual inputs. Some VyOS inputs live under the corresponding lab phase. A planned file without a confirmed input, such as [Catalyst trial 11](../fixtures/captures/iosxe/c8000v-trial-11/), cannot identify which lines the guest received. These cases stay outside this comparison. The audit also checks paired `expected_config` and `sanitized_readback_config` objects from SONiC. It compares only the recorded fields. Other packet, topology, controller, rejection and boot evidence is covered by the [lab ledger](../lab/README.md).

For each eligible pair, the comparison requires both typed inputs to round-trip. A model-equivalent result can have different command spelling or ordering. A review requirement or an external dependency can hold the offline device check even when the configurations match. An observed omission is a difference in the two selected configurations. It cannot establish default state on the device by itself.

The [exception ledger](../inventory/readback-exceptions.psv) records each known difference or unavailable comparison with a specific reason. The test checks both directions. Investigate a changed result and update the ledger only with evidence. Never change a historical readback to make the comparison pass.

## SONiC release boundaries

- The [resolver model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) specifies a search list. The [virtual switch observation](../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dns-resolver-options.json) stored one scalar. Rosetta retains that distinction and flags it for review. Resolver options use bounded decimal strings. Confirm the configured nameserver and generated resolver file.
- The [NTP model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang) permits pool and server associations. The [pool record](../fixtures/captures/sonic/campaigns/sonic-research-21/sonic-clock-ntp-pool.json) contains a reserved test name and a repeated address. Rosetta keeps explicit fields separate from defaults. Test resolution and time synchronization on a compatible release.
- The [route-map model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) includes MED and inline community actions. The [MED](../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-route-map-set-med.json) and [community](../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-route-map-set-community.json) observations establish stored values. The typed actions stay SONiC-specific. Retain list order and verify policy attachment and actual exported attributes with a peer.
- [PortChannel QoS](sonic-paths.md#strict-qos-translation) and the two [VXLAN](../fixtures/captures/sonic/sonic-vxlan-tunnel.json) [map observations](../fixtures/captures/sonic/sonic-vxlan-evpn-vlan.json) remain outside strict translation. The [capture image schema](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-vxlan.yang) requires the VLAN field. A map key that resembles a VLAN name cannot provide that reference.

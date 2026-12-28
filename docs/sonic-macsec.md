# SONiC MACsec policy templates

The [pinned MACsec schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-macsec.yang)
defines the profile fields. The [community MACsec design](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md)
explains how a port refers to a profile. Rosetta links
`PORT/Ethernet0/macsec` to the named `sonic-macsec-profile` object in
the same candidate. Missing local definitions remain visible in
`check_device`. Separate generic MACsec policy and SONiC profile
definitions cannot be combined.

## What is preserved

| CONFIG_DB field | Offline check |
| --- | --- |
| `priority` | Decimal string in 0–255 |
| `cipher_suite` | GCM-AES-128, GCM-AES-256 and their XPN variants |
| `policy` | Security or integrity-only, with an explicit review for the latter |
| `enable_replay_protect`, `send_sci` | Lowercase true or false strings |
| `replay_window` | uint32, only with explicit replay protection enabled |
| `rekey_period` | uint32, including zero |
| Primary and fallback fields | Fixed public template designators only |

Absent settings stay absent. A replay window cannot implicitly enable
replay protection. The template stores a marker style and optional
fallback flag. No secret input field is copied into the model. The
reader requires one of the exact marker pairs in the fixtures and
declines literal credentials, arbitrary variables, incomplete pairs,
unexpected fields and non-string database values. A cipher change may
require different placeholders. Review policy replacement separately.

**Never send the rendered placeholders to a device.** They are deliberately
invalid credentials. Every template triggers provisioning and hardware
review. Raw native documents can still contain sensitive information.
Do not check an unsanitized document into the repository.

## Evidence and limits

[Four isolated CONFIG_DB comparisons](../fixtures/captures/sonic/macsec/metadata.json)
checked profile and Ethernet port storage inside SONiC VS. The
[replay tests](../tests/opennv/test_sonic_macsec_templates.py) add public
markers in memory, round-trip the candidate and remove the markers to
compare against the saved non-secret fields. The original
[probe](../lab/sonic/macsec/README.md) used disposable guest-local values.
The placeholder examples themselves were never applied to VS.

The tests do not establish key validity, MKA participation, peer
selection, encrypted forwarding or recovery. Verify those independently
on a supported physical port pair with appropriate credentials, traffic,
counters and controlled peer loss.

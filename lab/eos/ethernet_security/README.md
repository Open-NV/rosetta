# What the Arista switch actually enforced

On a fresh cEOSarm-lab 4.35.8M switch, a two-address limit stopped the third source. Raising the limit to three let that source through. **The violation counter stayed at zero.** The test measured delivery on the receiving port as well as reading the switch status.

We ran each trial on its own isolated switch and removed it before starting another. These are software observations. Physical enforcement, logging, persistence and MACsec protection still need separate testing.

## Port security on Ethernet2

The first [configuration attempt](../../../fixtures/captures/eos/access/trial-1.json) had flagged a missing access-mode command. Both new trials reported static access mode on Ethernet2, even though the running configuration omitted the mode line. The switch also saved the protect action and address limit without a separate enable line.

```text
interface Ethernet2
 switchport access vlan 314
 switchport port-security violation protect log
 switchport port-security mac-address maximum 2
```

The [first trial](../../../fixtures/captures/eos/ethernet-security/trial-1/observations.json) configured a separate enable line. The [second trial](../../../fixtures/captures/eos/ethernet-security/trial-2/observations.json) used the shorter form above on a fresh port. Both showed protection enabled. Rosetta now preserves either spelling. See the [port-security guide](../../../docs/port-security.md) and [Arista commands](https://www.arista.com/en/um-eos/eos-data-transfer).

The sender on Ethernet2 used three synthetic source addresses in order, then repeated the first. Each column counts frames that reached Ethernet3 out of four sent per batch. Both ports used VLAN 314.

| Trial | Limit | Addresses before sending | First | Second | Third | First again |
|---|---|---:|---:|---:|---:|---:|
| 1 | 2 | 1 | 4 | 0 | 0 | 4 |
| 1 | 3 | 2 | 4 | 4 | 0 | 4 |
| 1 | Removed | — | 4 | 4 | 4 | 4 |
| 2 | 2 | 0 | 4 | 4 | 0 | 4 |
| 2 | 3 | 2 | 4 | 4 | 4 | 4 |
| 2 | Removed | — | 4 | 4 | 4 | 4 |

An address already occupied one slot when trial 1 began. Its identity and cause are unknown. Trial 2 disabled automatic IPv6 traffic on the private test endpoints before bringing them up. We confirmed the starting count was zero. In each trial the first source continued to pass after a drop. After removal the switch reported port security disabled and all 16 frames crossed. The final two configuration reads showed the original empty selection.

## MACsec on a separate port

No test keys were installed. The frames above never traversed Ethernet4. This part checked profile settings and attachment only.

| Profile setting | Initial | After change |
|---|---|---|
| Cipher | AES-128-GCM-XPN | AES-256-GCM-XPN |
| MKA key-server priority | 32 | 7 |
| Rekey period in seconds | 600 | 60 |
| Replay window in packets | 100 | 200 |

The running configuration omitted the 128-bit cipher in both trials. In trial 2, `show mac security profile LAB` confirmed all four settings at each stage. Rosetta leaves an omitted cipher unspecified when parsing a file. Check the profile directly before interpreting the omission.

- [Trial 1](../../../fixtures/captures/eos/ethernet-security/trial-1/provenance.json) returned the profile binding on physical Ethernet4. The binding and profile were later removed.
- [Trial 2](../../../fixtures/captures/eos/ethernet-security/trial-2/provenance.json) returned the routed parent and VLAN 20 on Ethernet4.10. Both the profile attachment and its removal were unavailable there. This limits the conclusion to the tested image. [Arista documents tagged MACsec](https://www.arista.com/en/um-eos/eos-data-plane-security). Use the [tagged pair example](../../../docs/macsec-pair.md#arista-eos-on-a-tagged-ethernet-handoff) to check configuration files offline.

On compatible hardware, confirm per-VLAN protection with a real peer, encryption and replay counters, key rollover, link failure and recovery. Keep keys and device identifiers private.

## Repeat the checks

Run the [offline tests](../../../tests/opennv/test_eos_ethernet_security.py) with `python -m pytest -q tests/opennv/test_eos_ethernet_security.py`. They replay both stored trials without starting Docker.

The current [probe](probe.py) and [guest frame counter](frames.py) implement trial 2. For trial 1 use the runner revision in its record. With an authorized [local image](../README.md) and no other network guest running, use a new private directory from the repository root.

```sh
cache=$(mktemp -d)
ROSETTA_CACHE_DIR="$cache" bash lab/eos/run.sh ethernet-security
```

Inspect `$cache/captures/ethernet-security/observations.json`. A zero runner exit means the trial finished. Review the command outcomes, repeated reads and receiver counts before deciding which settings worked. The report stores selected configuration lines, status values and counts. It excludes raw console output and packet data.

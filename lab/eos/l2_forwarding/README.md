# EOS MACsec on an Ethernet handoff

**The EAPoL destination changed for the whole switch.** On cEOSarm-lab 4.35.8M, entering an address while editing a profile returned the terminal to its parent mode. Two running configuration reads placed the address above the profile. Removing the address from the same starting prompt also changed the global setting.

EAPoL carries the messages that MACsec peers use to establish their session. On a provider Ethernet circuit, the intended destination may depend on how the carrier handles control frames. Check every affected port and both ends of the handoff before proposing a change. Rosetta keeps the global setting in `macsec/eos-global/eapol` and rejects a saved configuration that nests it inside one profile.

## What the switch returned

During [the completed WAN trial](../../../fixtures/captures/eos/macsec-wan/trial-4/observations.json), the input used dotted notation.

```text
mac security
   eapol mac destination 0100.5e7f.1234
   profile LAB
      mka key-server priority 32
```

The switch returned the same address in colon notation.

```text
mac security
   eapol mac destination 01:00:5e:7f:12:34
   profile LAB
      mka key-server priority 32
```

The [Arista command reference](https://www.arista.com/en/um-eos/eos-data-plane-security) describes explicit transmit and receive selectors. Its example also shows a bare destination. Rosetta keeps the two spellings distinct because the switch accepted only one of them in this test.

| Check | cEOS 4.35.8M observation |
|---|---|
| Multicast and unicast destinations | Both appeared in colon notation. Reapplying the multicast address in colon notation worked. |
| Explicit `tx`, `rx physical only`, or both | The global context rejected all three requests. The separate transmit and receive requests also failed at the profile prompt. |
| Removing the destination | The setting disappeared. The saved profile stayed in place. |
| Immediate key retirement | The detached profile retained the setting, then omitted it after removal. Its priority stayed at 32. |
| Flow control encryption and FIPS restrictions | After profile deletion, the switch retained the encryption request and then both global settings. |
| Forwarding MACsec frames through the switch | The global `l2-protocol` command was unavailable at the start and on retry. The detail query was rejected. None of its child commands or port bindings were tested. |

The [peer comparison](../../../docs/macsec-pair.md) flags directional differences for review. Each end might deliberately send to a different address. An omitted setting leaves its value unknown. A reset request and an omitted setting remain distinguishable. Rosetta also keeps a request for immediate key retirement separate from periodic rekeying.

## Evidence and limits

The first trial checked [the transit command](../../../fixtures/captures/eos/macsec-wan/trial-1/provenance.json). The [second reader](../../../fixtures/captures/eos/macsec-wan/trial-2/provenance.json) stopped on an unfamiliar address format. The [third](../../../fixtures/captures/eos/macsec-wan/trial-3/provenance.json) stopped when the profile prompt changed. Both incomplete results remain in the repository. The [fourth run](../../../fixtures/captures/eos/macsec-wan/trial-4/provenance.json) collected 19 changes and attempted changes in one boot. Each had two matching reads, including unchanged state after rejected commands. The `complete` flag means the collection finished. Check the command outcomes and saved settings separately.

This isolated guest used no keys and had no active secure peer. We still need to confirm EAPoL delivery across the provider network, key server election, retirement and rekey behavior, protected traffic and flow control on physical ports. A saved FIPS restriction cannot establish certification. Use the separate [frame transit check](../../../docs/eos-l2-forwarding.md) for switches that carry MACsec frames between endpoints.

## Repeat the checks

From a [development checkout](../../../docs/project-guide.md#try-it-offline), replay the saved data first.

```sh
python -m pytest -q tests/opennv/test_eos_macsec_wan.py tests/opennv/test_eos_forwarding_status.py
python -m tools.replay_snippets --platform eos --feature 'MACsec policy' --feature 'MACsec forwarding'
```

For a new isolated run, use the [verified local image](../README.md). The runner uses a disposable switch and removes it on exit.

```sh
cache=$(mktemp -d)
ROSETTA_CACHE_DIR="$cache" bash lab/eos/run.sh l2-forwarding
```

Inspect `$cache/captures/l2_forwarding/observations.json`. Review it for sensitive data before sharing. Keep images, logs, credentials and key material private.

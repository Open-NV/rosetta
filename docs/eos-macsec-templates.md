# EOS MACsec template review

Use only the synthetic placeholder files in this repository. Keep keys out of fixtures, command arguments and review output. Both templates always return `deployment_blocked: true`. Ordinary device parsing rejects them.

```sh
rosetta audit-macsec-template eos-macsec-mka-profile fixtures/macsec-templates/eos-mka-rekey.cfg
rosetta audit-macsec-template eos-macsec-static-sak-xpn fixtures/macsec-templates/eos-static-rx.cfg
```

A successful exit means the approved marker grammar survived an offline round trip. The command reports the template ID, platform, review reasons and deployment block. It omits profile and port names, commands and key fields. Unsupported IDs or non-marker key values fail. The Python API is `opennv_rosetta.template_audit.audit_template(template_id, text)`.

## MKA profile

The [rekey example](../fixtures/macsec-templates/eos-mka-rekey.cfg) binds Ethernet10 to a profile with AES-256 GCM XPN, priority 10 and a rekey interval of 600 seconds. Accepted cipher spellings are `aes128-gcm-xpn` and `aes256-gcm-xpn`. The parser requires the literal name marker `${LAB_CKN_HEX}` and a `${LAB_CAK_128_HEX}` or `${LAB_CAK_256_HEX}` authentication key marker. It retains an omitted priority as absent. The documented EOS priority default is 16. Explicit priority is 0–255 and rekey interval is 30–100000 seconds.

The original research example deliberately stays unchanged. Its 128-bit marker paired with the AES-256 cipher raises an additional size review. The auditor never infers the length or validity of actual keys.

The MKA template also preserves `sci`, `traffic unprotected allow` and their explicit `no` forms. Permission for unprotected traffic triggers `eos-macsec-unprotected-traffic-allowed` even if a backup key is present. See [how Rosetta checks both ends](macsec-pair.md#arista-eos-fallback-to-unprotected-traffic).

The backup key uses its own CKN and CAK markers. Rosetta checks both marker sizes against the cipher and preserves the order of the optional commands. A replay window can range from zero to 4,294,967,295 packets. Rosetta flags explicit disablement separately. The following [offline example](../fixtures/macsec-variants/variants.json) stays blocked for deployment.

```text
mac security
   profile LAB-MACSEC
      cipher aes256-gcm-xpn
      key ${LAB_CKN_HEX} 0 ${LAB_CAK_256_HEX}
      mka key-server priority 10
      key ${LAB_FALLBACK_CKN_HEX} 0 ${LAB_FALLBACK_CAK_256_HEX} fallback
      replay protection window 100
interface Ethernet10
   mac security profile LAB-MACSEC
```

Omitted settings stay absent from the report. The parser accepts only the listed markers. It rejects actual keys. EOS documents fallback CAKs and replay protection in its [Data Plane Security manual](https://www.arista.com/en/um-eos/eos-data-plane-security).

## Static SAK

The [receive example](../fixtures/macsec-templates/eos-static-rx.cfg) models association number 1 on the receive channel. The static profile uses `aes128gcm-xpn` or `aes256gcm-xpn` and literal markers `${LAB_SAK_128_HEX}` or `${LAB_SAK_256_HEX}`. Receive and transmit retain separate channel identifiers and association numbers. The parser permits up to four distinct receive associations (0–3) and one transmit association. It limits transmit to the documented example's AN 0 until another value is confirmed.

## Required lab evidence

See Arista's [EOS Data Plane Security manual](https://www.arista.com/en/um-eos/eos-data-plane-security) for the platform, licensing, XPN and channel constraints. Check the exact release, port and peer first. A physical two-ended trial must confirm reciprocal channels, establishment, rekey, replay handling, counters and forwarding under failure. Template review never establishes link behavior. The [peer checks](macsec-pair.md) address a separate subset of explicit link settings.

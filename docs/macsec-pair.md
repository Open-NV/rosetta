# Offline MACsec pair comparison

On EOS, check the [switch-wide EAPoL address](../lab/eos/l2_forwarding/README.md) before changing a single port. Rosetta compares the transmitter addresses after normalizing dotted and colon notation. A difference can be intentional when the peers send to each other’s unicast address. Verify MACsec key server election and immediate retirement on the physical link.

Run the command on two sanitized endpoint fragments. Use `iosxe` for autonomous XE, `iosxe_sdwan` for managed XE, `nxos` for Nexus, `iosxr` for XR, `eos` for Arista EOS and `vyos` for a logical MKA interface on an Ethernet parent.

```sh
rosetta check-macsec-pair iosxe left.cfg nxos right.cfg
```

To replay a cross-platform case from the root of the source tree, run this Python example.

```python
import json
from pathlib import Path
from opennv_rosetta.macsec_pair import check_macsec_pair

def endpoint(profile, side):
    cases = json.loads(Path("fixtures/hardware", profile + ".json").read_text())
    return next(case["native"] for case in cases
                if case["id"] == f"{profile.replace('_', '-')}-macsec-link-{side}")

print(check_macsec_pair("iosxe", endpoint("iosxe", "a"), "nxos", endpoint("nxos", "b")))
```

The result contains `passed_pair_checks`, issue codes and review codes. It omits interface, policy and key-chain identifiers, addresses and native text. Check the boolean even when the issue list is empty. Exit code 0 indicates the selected checks passed. Code 1 records a failed or incomplete comparison and 2 indicates invocation or file errors.

| Setting | Decision |
| --- | --- |
| Attachment | Require exactly one MACsec attachment per side with a recognized physical port name, a locally resolved policy and a successful typed round trip. Explicit shutdown fails. Review implicit administrative state. |
| Cipher | Require an explicit common cipher. An NX-OS enforcement list contributes only the ciphers it explicitly allows. If several intersect, verify actual selection on the devices. |
| Key server | Require different explicit priorities for this test. A missing priority blocks a pass. Verify the actual elected server. |
| Failure policy | Conflicting explicit settings fail. Missing settings need review. Confirm fail-closed behavior under the intended policy on both devices. |
| Replay and fallback | Review missing or different receive windows, asymmetric fallback references and applicable link roles. |
| Confidentiality offset | Different explicit byte counts fail. An offset on only one end blocks a pass, even when the value is zero. |
| Visible tags and control frames | Differences in the number of exposed tags, including a missing setting on one end, fail. Review one-sided XR exceptions for LACP, LLDP or pause frames. |
| EAPoL | Different explicit EtherTypes fail. Review a missing EtherType on one end. Review one-sided or different destinations. Each address describes the local transmitter’s intended destination. |
| Key chains | A name is local to its device. Provision both endpoints outside the repository. The checker has no access to key material. |

For EOS, the selected profile exposes the cipher, key-server priority, receive window and MKA session rekey period when present. Key source and platform-specific behavior remain open. The cross-vendor regression pairs `eos-macsec-endpoint-a` with a Nexus policy allowing XPN ciphers. The original non-XPN Nexus case fails the cipher comparison. Verifying an explicit common option still leaves actual negotiation and traffic protection open.

The source scopes are
[Arista EOS data plane security](https://www.arista.com/en/um-eos/eos-data-plane-security),
[Catalyst 9500 IOS XE MACsec](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html),
[Nexus 9000 NX-OS 10.7 MACsec](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html),
and [Cisco 8000 IOS XR MACsec](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf).
They show cipher selection, key-server priority, security policy, and replay
window configuration, but do not make interface names or key-chain identifiers
portable across operating systems.

This is an offline metadata comparison. It does not prove that the physical
ports support MACsec, that the peer uses matching CAK/CKN material, that MKA
forms, or that protected traffic forwards. Secret material is intentionally
not accepted or compared. Hardware, license, authentication, key provisioning,
peer negotiation, and forwarding remain separate deployment checks.


## Arista EOS fallback to unprotected traffic

**Matching settings can still permit unencrypted traffic.** On EOS, `traffic unprotected allow` permits unprotected traffic if MACsec key agreement fails. Both peers need that permission for fallback to work. A backup authentication key has a different purpose. It gives the peers a second way to establish a protected session. See [Arista’s MACsec guide](https://www.arista.com/en/um-eos/eos-data-plane-security).

Compare two authorized, sanitized endpoint files offline. Keep keys and license details out of both files.

```sh
rosetta check-macsec-pair eos left.cfg eos right.cfg
```

- If either attached profile allows unprotected traffic, the check returns exit code 1 and names the side in the review. Two matching permissions still block a pass.
- If one EOS side explicitly removes the permission and the other grants it, the report also lists `eos-unprotected-fallback-mismatch`.
- An omitted command leaves the setting unknown. The explicit `no` form requests removal. [The cEOS trial](../lab/eos/macsec/README.md) showed the permission line disappear after removal.
- The `sci` setting includes a secure channel identifier in outbound packets. Different explicit values trigger a directional review. A difference alone does not prove a peer failure.

The [saved endpoint examples](../fixtures/research/eos.json) have IDs beginning with `eos-macsec-fallback-`. No physical peer or encrypted traffic was tested. Rosetta keeps these two EOS settings separate from other vendors’ policy commands.

## Arista EOS on a tagged Ethernet handoff

The [first port](../fixtures/devices/macsec/eos-vlan-a.cfg) uses subinterface 10. The [other port](../fixtures/devices/macsec/eos-vlan-b.cfg) uses subinterface 410. Both carry VLAN 20. The [EOS example](https://www.arista.com/en/um-eos/eos-data-plane-security) also uses different numbers for the local interface and the tag on the wire.

```sh
rosetta check-macsec-pair eos fixtures/devices/macsec/eos-vlan-a.cfg eos fixtures/devices/macsec/eos-vlan-b.cfg
```

The pair passes the configuration checks. **Our [cEOS 4.35.8M trial](../lab/eos/ethernet_security/README.md) rejected the profile on a tagged subinterface.** Both the pair and device reports flag this limitation. Rosetta compares the two explicit VLAN tags. It requires a routed Ethernet parent on each side and rejects a shutdown parent, missing tag, multiple tags or a physical attachment paired with a tagged one. Keep any carrier VLAN translation outside this direct-link comparison. The [tests](../tests/opennv/test_eos_macsec_policy.py) change one endpoint at a time.

Each receiver has its own replay window. Rosetta distinguishes an omitted window, zero and explicit disablement. A disabled check gets a separate warning. Different windows and different rekey periods need review. For fallback key references use the [offline placeholder templates](eos-macsec-templates.md). A hardware test must still confirm the intended VLAN is protected while other VLANs keep their original behavior.

## Compare a WAN link

Run this from the repository root. The Nexus policy sets an offset of zero. The IOS XE policy leaves the offset unspecified. The result asks for review before the pair can pass.

```python
import json
from pathlib import Path
from opennv_rosetta.macsec_pair import check_macsec_pair

cases = json.loads(Path("fixtures/macsec-variants/variants.json").read_text())
configs = {case["id"]: case["native"] for case in cases}
result = check_macsec_pair(
    "nxos", configs["macsec-nxos-eapol-ethernet"],
    "iosxe", configs["macsec-iosxe-wan-eapol-enable"],
)
assert not result.passed_pair_checks
assert "macsec-offset-bytes-not-explicit-on-both" in result.reviews
```

The standalone XE comparison requires a physical port, a named local policy, a primary key-chain reference and either `macsec network-link` or explicit WAN `macsec` activation. Check EAP-only fragments and tagged XE subinterfaces individually. Verify [which frames remain visible](macsec.md#what-stays-visible-on-a-wan-link) on the actual equipment.

## Replaying all selected endpoint combinations

The [comparison table](../inventory/macsec-pairs.csv) pairs each of 18 fixed inputs with every other input. It includes ordinary and fallback autonomous XE links, managed XE, NX-OS, XR and EOS [hardware examples](../fixtures/hardware), [SONiC and VyOS examples](../fixtures/devices/macsec) and two classic IOS LinkSec controls. Every row identifies both files, case IDs, UTF-8 SHA-256 digests, and the exact issue and review codes. The report omits native text. Use the case ID to locate the input inside a hardware JSON file.

| Offline result | Rows | Meaning for this selection |
| --- | ---: | --- |
| `metadata-aligned` | 52 | The explicit metadata passed. Every row still has review items. |
| `conflict` | 68 | No common cipher or equal key-server priorities. This test requires distinct priorities. Actual election remains a lab check. |
| `outside-pair-profile` | 33 | A classic IOS LinkSec access policy alone cannot supply this MKA peer comparison. Its native parsing remains covered separately. |

The runner also distinguishes incomplete evidence such as an omitted priority. The [regression test](../tests/opennv/test_macsec_matrix.py) removes that setting and checks that the pair loses its passing result. The test runs both endpoint orders and requires identical results including the side attached to each code. Cross-platform results apply only to the chosen settings. Keep the [physical qualification checks](macsec.md#qualification-sequence) open.

```sh
python -m tools.macsec_matrix --check
python -m pytest -q tests/opennv/test_macsec_matrix.py tests/opennv/test_xe_macsec_fallback.py
```

After a reviewed fixture change, regenerate with `python -m tools.macsec_matrix` and inspect the CSV diff.

## Managed IOS XE

Use the `endpoint` helper above with the [source-linked cEdge pair](../fixtures/hardware/iosxe_sdwan.json).

```python
edge = "iosxe_sdwan"
result = check_macsec_pair(edge, endpoint(edge, "a"), edge, endpoint(edge, "b"))
assert result.passed_pair_checks
print(result.reviews)
```

Supply one physical binding per side. The comparison requires explicit MACsec enablement, `must-secure`, a local named MKA policy, a key-chain reference, compatible cipher and distinct explicit key-server priorities. Conflicting clear-tag policies or different explicit EAPoL EtherTypes fail. An EtherType on only one side and destination rewriting require review. Check [Manager delivery and inheritance](macsec.md#managed-service-side-ethernet) separately. A managed channel-group member is outside the standalone pair check. Use the device check with an independent member list. Explicit mismatches in confidentiality offset, ICV indication or Ethernet header format block a managed pair. One-sided options, directional delay protection, rekey intervals and zero replay windows require review.

## VyOS encrypted Ethernet link

```sh
rosetta check-macsec-pair vyos fixtures/devices/macsec/vyos-a.set \
  vyos fixtures/devices/macsec/vyos-b.set
```

The [first](../fixtures/devices/macsec/vyos-a.set) and [second](../fixtures/devices/macsec/vyos-b.set) endpoints are synthetic, key-free fragments. The [VyOS MACsec reference](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html) distinguishes authentication from explicit encryption. A VyOS endpoint for this check needs `security encrypt`, a declared Ethernet source interface, one logical MACsec interface, an explicit cipher and an MKA priority. The checker rejects disabled logical or physical interfaces and static peers. A static association has no MKA priority election.

A passing result compares the declared settings only. The examples deliberately leave MKA provisioning outside source control. Verify traffic actually uses the protected logical device, the negotiated parameters match deployment policy, and cleartext is suppressed during failure. The [separate software exchange](../lab/vyos/macsec/) used a Linux peer in the same guest. It does not validate this pair against two independent systems or Cisco hardware.

The [VyOS configuration trial](../lab/vyos/macsec_policy/README.md) separately verified a priority change, four additional settings and explicit restoration of the original public settings. The four captured configurations are suitable for offline regression tests. The trial did not establish a peer connection.

## SONiC CONFIG_DB examples

Use the [first](../fixtures/devices/macsec/sonic-a.json) and
[second](../fixtures/devices/macsec/sonic-b.json) redacted templates to
exercise the same checks for two Ethernet ports. They follow the
[pinned SONiC profile schema](sonic-macsec.md) for policy metadata only.

```sh
rosetta check-macsec-pair sonic fixtures/devices/macsec/sonic-a.json \
  sonic fixtures/devices/macsec/sonic-b.json
```

The comparison requires an explicit security policy, cipher, priority
and local profile reference. An integrity-only endpoint or a missing
encryption policy blocks the pair check. Replay settings are directional.
The sample pair deliberately uses different local profile names. Matching
placeholder text is never evidence that two peers have matching keys.
Only the [fixed non-secret markers](sonic-macsec.md) are allowed. A
successful comparison still requires separate provisioning, MKA and
physical-port verification. Neither template is valid device input.

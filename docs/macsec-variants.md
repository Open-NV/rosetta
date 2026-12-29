# Offline MACsec configuration variants

`fixtures/macsec-variants/variants.json` adds two synthetic, secret-free examples for each of eight vendor/profile families. The fixtures record the vendor source, profile, bounded platform scope, and configuration text. The tests use Rosetta's current typed parser/renderer for IOS, IOS XE, managed IOS XE, IOS XR, NX-OS, SONiC, and VyOS. EOS uses the existing marker-only `eos_macsec_template` parser. None of these checks proves hardware capability, MKA peer agreement, key provisioning, protected forwarding, or successful deployment.

## Coverage added

| Profile | Added examples | Parser path |
| --- | --- | --- |
| IOS | LinkSec `must-not-secure`; `should-secure` | Existing classic IOS interface policy parser |
| IOS XE | XPN-128 strict replay/network-link; AES-256 fallback chain with `should-secure` | Existing Cisco MACsec policy/interface parser |
| Managed IOS XE SD-WAN | XPN-256 rekey/ICV policy; EAPoL and single clear VLAN tag | Existing qualified managed MACsec parser |
| IOS XR | XPN-128, strict replay; XPN-256 and 1024 replay window | Existing IOS XR policy and interface parser |
| NX-OS | Enforced peer cipher list with SCI; XPN-256 and zero replay window | Existing NX-OS policy/interface parser |
| EOS | Marker-only XPN-256 MKA with high rekey; XPN-128 low-priority MKA | Existing strict EOS template parser |
| SONiC | XPN-256 with fallback, replay and rekey; integrity-only with replay disabled | Existing CONFIG_DB metadata parser |
| VyOS | MKA encryption with strict replay; authentication-only MKA with reordering window; `vymka` typed vectors for fixed-marker AES-256 MKA and static SAK | Existing VyOS MACsec parser |

## Vendor sources

- [Cisco Catalyst 3750-X/3560-X IOS command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/command/reference/3750xcr.pdf#page=72) documents `authentication linksec policy` and its `must-secure`, `should-secure`, and `must-not-secure` modes.
- [Cisco Catalyst 9500 IOS XE MACsec guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) documents MKA policy/cipher, network-link attachment, security choice, replay configuration, and fallback key-chain form.
- [Cisco IOS XE Catalyst SD-WAN qualified MACsec reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html) documents qualified policy options including XPN suites, rekey, ICV, delay protection, EAPoL values, access control, and dot1q-in-clear.
- [Cisco 8000 IOS XR MACsec configuration](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000/fundamentals-of-macsec-encryption/configure-macsec-encryption.html) documents XPN policy, security policy, key-server priority, replay window, and interface attachment.
- [Cisco Nexus 9000 NX-OS 10.7 MACsec guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) documents policy and interface forms, SCI, and peer cipher enforcement.
- [Arista EOS Data Plane Security](https://www.arista.com/en/um-eos/eos-data-plane-security) documents MKA profiles, XPN suites, key-server priority and rekey periods, as well as static-SAK mode. These new EOS cases use only the existing offline marker parser; they do not contain usable key values.
- [Upstream SONiC MACsec HLD](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md) documents MACSEC_PROFILE fields and CONFIG_DB port binding. Exact fields and dataplane support depend on SONiC release, SAI/ASIC, and driver.
- [VyOS 1.5 MACsec documentation](https://docs.vyos.io/en/1.5/configuration/interfaces/macsec.html) documents `gcm-aes-128` and `gcm-aes-256`, MKA CAK/CKN, static TX/RX SAK, peer configuration, optional encryption, and replay-window behavior. The [pinned VyOS 1.5 command definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_macsec.xml.in) specifies MKA CAK as 32 hex digits for AES-128 or 64 for AES-256 and CKN as 2–64 hex digits; its [shared static-key definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/interface/macsec-key.xml.i) gives the corresponding 32/64-hex lengths for static keys. The rendered 1.5 prose says “64-byte” for static AES-256 keys, which conflicts with its pinned command definition and the 32-byte/64-hex form; the model uses only opaque fixed markers and does not validate or emit literal key bytes.

## Limits and architecture gaps

The profiles do not share a portable MACsec policy. IOS LinkSec is modeled only as an interface security-choice leaf; this work does not model its AAA, RADIUS, or full 802.1X authorization workflow. IOS XE and managed IOS XE have different key-chain and attachment dialects. EOS MKA and static SAK use a narrow offline parser that accepts only fixed public markers and always reports deployment blocked. SONiC parses metadata and binding only; CAK/CKN provisioning, MACsec SAI/ASIC support, and dataplane readback remain outside the model. VyOS accepts only fixed public 128-bit and 256-bit MKA CAK or static SAK markers, with a fixed 64-hex CKN marker; it accepts no caller-supplied key values. All template-bearing VyOS configurations remain deployment-blocked. Parser round trips mean only that bounded marker text is represented and reproduced.

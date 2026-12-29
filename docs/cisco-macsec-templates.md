# Cisco MACsec offline templates

The ordinary IOS XE and NX-OS parsers keep MACsec key chains external. They
model public policy and interface references, not key contents. The separate
`opennv_rosetta.macsec_template` API handles four fixed example forms with
approved, visibly invalid placeholders:

- `iosxe-macsec-policy` from `fixtures/research/iosxe.json`
- `nxos-macsec-enable` from `fixtures/research/nxos.json`
- `nxos-macsec-keychain-rotation` from `fixtures/research/nxos.json`
- `nxos-macsec-keychain-scheduled` from `fixtures/macsec-templates/nxos-keychain-overlap.cfg`

Use `parse_template(template_id, native)` and `render_template(template)`. The
returned artifact is marked `deployment_blocked=True` and its kind is
`offline-placeholder-template`. It is not accepted by normal `parse()` and is
not a deployment payload. The template API accepts only these exact placeholder
slots: `<LAB-PSK-HEX>`, `<LAB-PSK-HEX-1>`, and `<LAB-PSK-HEX-2>`. It rejects
real key material and unknown placeholders without echoing the input.

Public names, the IOS XE interface name, policy data, key identifiers,
algorithms, and scheduled key lifetimes are represented as typed fields. Public
policy and interface portions go through the standard parser and translator.
Key-chain fragments remain in a separate offline template structure; there is
no template-to-device-model or deploy path.

The existing NX-OS key-chain-rotation fixture has two keys but no lifetimes, so
it does not specify rollover. Cisco documents that an omitted key lifetime is
unlimited. The separate scheduled sample uses two finite `send-lifetime`
periods with a one-day overlap. The parser validates the interval arithmetic,
but this synthetic example does not establish clock synchronization, peer
agreement, platform support, licensing, or operational hitless behavior.

Cisco documents IOS XE PSK/MKA key-chain syntax in the [Catalyst 9500 IOS XE
17.18 MACsec guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html).
The [NX-OS 10.7 Nexus 9000 MACsec guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html)
documents `key-octet-string`, `send-lifetime`, key rollover, licensing, and
platform constraints. Both use genuine hexadecimal material on-device; the
angle-bracket values here are deliberately not valid keys.

# Scoped TLS and trust profile projection

`opennv_rosetta.trust_profiles` models a deliberately small set of declarative TLS and PKI settings found in the existing native research examples. It does not enroll a certificate, generate a key, validate a live trust chain, configure service reachability, or handle certificate and private-key contents.

## Supported settings

| Profile | Supported native scope | Notes |
| --- | --- | --- |
| [Managed IOS XE](managed-edge.md) | Strict CA checking, selected revocation and self-signed enrollment settings | Keep Manager ownership and release checks separate. |
| IOS and autonomous IOS XE | `crypto pki trustpoint`, enrollment terminal or URL, subject name, revocation check | Enrollment and authentication actions are rejected. IOS XE 17 documentation includes `revocation-check none`. Rosetta preserves and flags this setting because it disables revocation checking. |
| IOS XR | `crypto ca trustpoint`, enrollment URL, subject name | Only the trustpoint skeleton is modeled. Enrollment methods and certificate state remain platform-specific. |
| NX-OS | NX-API enablement, SUDI selection, TLS 1.2/1.3 protocol list | TLS 1.3 starts in Nexus 9000 NX-OS 10.2(4)M. SUDI server certificates are not supported with TLS 1.3. NX-API certificate installation and client CA policy are not represented. |
| EOS | HTTP Commands API HTTPS client-certificate request | `protocol https certificate` requests a client X.509 certificate. This projection does not define trust anchors, accepted issuers, or service availability. |
| VyOS | TCP remote syslog TLS using CA and peer-name validation | Requires provisioned local PKI objects. No certificate contents or fingerprints are modeled. TLS syslog over UDP is rejected. |

The model validates the exact scope it understands and rejects extra fields. It keeps profile identity in the data, so a trust configuration cannot be rendered as another network operating system. Unrelated native commands are returned to the main parser.

The [EOS API management guide](https://www.arista.com/en/um-eos/eos-session-management-commands) describes the default disabled state and both explicit administrative commands. The projection keeps an explicit `shutdown` distinct from omission. The lab candidate requires shutdown. Any candidate with `no shutdown` receives a separate API exposure review.

## Security and validation limits

No certificates, keys, passwords, tokens, fingerprints, or enrollment operations belong in these examples. IOS/IOS XE `revocation-check none` is accepted as an offline negative example. The device check reports disabled revocation checks. VyOS `auth-mode name` checks the server certificate against a configured CA and compares its common name to the configured peer name, but the parser cannot establish that those external PKI objects exist or are correct. NX-API TLS compatibility and EOS HTTPS authentication still require target-version and client testing.

The [NX-API guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-106x/m-nx-api-cli.html) warns that SUDI selection can overwrite a custom key and certificate, and that configuration rollback may fail to recover them. It also identifies a FIPS-mode restriction starting in 10.5(2)F. Rosetta flags the replacement hazard for manual review and rejects SUDI with TLS 1.3. The [NX-OS examples](../fixtures/research/nxos.json) separate SUDI with TLS 1.2 from a protocol list permitting 1.2 and 1.3 without SUDI. The [rejection tests](../tests/opennv/test_trust_and_mirror_integration.py) retain the incompatible combination. No trial should replace a live identity.

## Primary references

- Cisco IOS XE 17.x documents trustpoint declaration, enrollment URL, subject name, and revocation options in [Network Services Configuration Guide, “Enabling NETCONF over BEEP”](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services.pdf#page=116).
- Cisco Nexus 9000 documents TLS protocol selection and its SUDI/TLS 1.3 limitation in [NX-API CLI, NX-API Management Commands](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-106x/m-n9k-nx-api-cli-101x.pdf#page=11).
- Arista documents the HTTPS client-certificate request in [EOS 4.37.1F Session Management Commands](https://www.arista.com/en/um-eos/eos-session-management-commands).
- VyOS documents TCP-only remote syslog TLS, CA configuration, auth modes, and peer-name matching in [Syslog](https://docs.vyos.io/en/rolling/configuration/system/syslog.html).
- Cisco IOS XR 8000 trustpoint command scope is documented in [Secure Shell and Secure Sockets Layer Commands](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/secure-shell-and-secure-sockets-layer-commands.html).

The references establish command grammar and stated release limits. They do not certify support on every hardware model or complete a deployment's PKI and service policy.

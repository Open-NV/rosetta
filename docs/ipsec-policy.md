# Profile-specific non-secret IKE and IPsec policies

The `ipsec` projection models explicit non-secret policy definitions for
classic IOS, autonomous IOS XE, managed IOS XE Catalyst SD-WAN and EOS.
It preserves the native profile for rendering and checks references to
other modeled policy objects. A typed policy is an intentionally bounded
configuration fragment; it cannot itself establish a VPN.

## Identity and dead peer detection on autonomous IOS XE

The [IOS XE 17 IKEv2 guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-ikev2-flex.html) distinguishes the local identity from the selector used to accept a remote identity. Rosetta keeps an exact DNS name separate from a domain selector. A domain can match more peers. It requires additional review. The local identity can also be an IPv4 address, an IPv6 address or the certificate distinguished name. The examples contain no authentication material.

```text
crypto ikev2 dpd 30 6 on-demand
crypto ikev2 profile LAB-GATEWAY
 match identity remote fqdn domain partner.example
 identity local fqdn branch.example
 dpd 20 5 periodic
```

The first timer belongs to the router and the second to the profile. The [IOS XE 17.18.1 model](https://github.com/YangModels/yang/blob/main/vendor/cisco/xe/17181/Cisco-IOS-XE-crypto.yang#L3424-L3447) specifies 10 through 3600 seconds for the interval and 2 through 60 seconds for the retry timer. Rosetta preserves whether the router checks periodically or on demand. These are documentation examples. The [combined lab plan](iosxe-security.md) checks profile availability separately and cannot establish peer failure timing.

## Cisco IOS and IOS XE

The Cisco policy model supports selected IKEv2 proposals, ordered policy
proposal references, IPv4 identity selectors, explicit authentication
methods, lifetime, non-secret keyring and trustpoint references, and
selected IPsec transform sets and profile references. The autonomous
profiles also cover qualified front-door VRF/local-address scope. The
autonomous XE proposal
subset includes AES-GCM with explicit PRF and without separate integrity.

The native syntax differs by profile. Managed XE accepts a qualified
subset of Cisco proposal algorithms, remote IPv4 identity, authentication
method, keyring reference, profile and transform settings. Its policy
review also requires Manager preview, deployment qualification and
confirmation that the policy is separate from overlay key management.

A non-secret IKEv2 policy example is:

```
crypto ikev2 proposal LAB-IKE-VERIFY
 encryption aes-cbc-256
 integrity sha256
 group 14
!
crypto ikev2 policy LAB-IKE-POLICY-VERIFY
 proposal LAB-IKE-VERIFY
!
```

Policy reference verification covers proposal, transform and IKE profile
dependencies and modeled VRFs/trustpoints. A named external keyring or
certificate map remains unresolved because credential-bearing definitions
are intentionally excluded. Referencing a trustpoint does not establish
that live certificates or key material are valid. IPsec/peer authentication,
transport paths, attachment and algorithms need device review.

Primary references:
- [Classic IOS IPsec and IKEv2 transform sets](https://www.cisco.com/en/US/docs/ios-xml/ios/sec_conn_vpnips/configuration/15-1mt/sec-cfg-vpn-ipsec.html)
- [IOS XE 17 IKEv2 configuration](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-ikev2-flex.html)
- [Cisco security command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/security/a1/sec-a1-cr-book/sec-cr-c3.html)
- [Managed XE qualified crypto reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html)

## IOS XR applicability

The Cisco 8000 IOS XR source referenced by the existing inline
transform-set research example describes operational display commands.
Historical XR 12000 configuration documentation describes a different
two-level hierarchy with `transform` in transform-set submode. The ASR
9000 command reference separately states that IPsec is supported only for
OSPFv3 and requires the applicable security package. The inline research
capture therefore remains native-only pending suitable platform and
release evidence. Existing modeled OSPFv3 attachment settings are unaffected.

- [Cisco 8000 IOS XR IPsec commands](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/ipsec-commands.html)
- [Historical XR 12000 transform-set grammar](https://www.cisco.com/en/US/docs/routers/xr12000/software/xr12k_r3.9/security/command/reference/sr39ipsc.html)
- [ASR 9000 IOS XR IPsec restrictions](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/security/command/reference/b-system-security-cr-asr9k/b-system-security-cr-71x-asr9k_chapter_011.html)

## EOS

The `ip security` parent supports explicit key-length alignment,
selected IKE and SA policy algorithm/group settings, and non-secret
profile bindings to those named policies. The model retains the EOS
policy hierarchy and rejects Cisco commands or unsupported policy
nesting. It bounds explicit lifetime settings and preserves the selected
unit. The Arista reference documents SA lifetimes in hours or minutes.
When key-length alignment is enabled, referenced explicitly selected
IKE and SA encryption algorithms are checked against the documented
alignment matrix. Enabling this setting may reset existing sessions.

- [EOS data plane security configuration and IPsec commands](https://www.arista.com/en/um-eos/eos-data-plane-security)

## Offline review and qualification

`check-device` identifies incomplete external authentication and tunnel
dependencies, native policy references, legacy cryptographic suites,
absent confidentiality or explicit integrity for ESP transforms,
EOS alignment effects, and managed XE deployment review. DES, 3DES, MD5,
SHA-1 and legacy DH groups retain their explicit native representation
for reviewed configurations. Supported algorithms vary with hardware,
release and configured security mode.

The projection excludes key definitions, shared secrets, private keys,
certificate bodies, crypto map/virtual-template attachment, and
controller/device state. It does not materialize implicit defaults.
Unsupported commands and profile-crossing renders fail closed.

## Release-specific result

The [Catalyst 8000V 17.18.5 trial](../fixtures/captures/iosxe/c8000v-trial-15/result.json)
rejected the first proposal command in the otherwise valid offline example.
The exact boot level was not captured. See the [runner notes](../lab/c8000v/README.md)
for the rejection boundary and target qualification checks. This result is
specific to the isolated autonomous guest and provides no managed-cEdge evidence.

# IOS XR NCS 540 IKEv2 and IPsec policy subset

`xr-ike` models three non-secret global policy declarations for the Cisco NCS 540, including named IKEv2 proposals, named IKEv2 policies that reference those proposals, and tunnel-mode IPsec transform sets. It does not model a keyring, peer credentials, X.509 material, an IKEv2 profile, an IPsec profile, or tunnel attachment.

The syntax source is Cisco's [System Security Configuration Guide for NCS 540, IOS XR 26.1.x–26.4.x](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/system-security/26xx/b-system-security-cg-26xx-ncs540/m-ipsec-ncs540.html). Its feature history lists support from IOS XR 26.3.1 on N540-ACC-SYS, N540X-ACC-SYS, N540-24Z8Q2C-SYS, and N540X-16Z4G8Q2C-A/D. It also lists prior support for N540X-12Z16G-SYS-A/D from 7.8.1. The guide limits this feature to management-plane traffic, IPv4, local-source traffic, and tunnel mode.

The [NCS 540 IPSec command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/security/b-system-security-cr-ncs5500/m-ipsec-commands-ncs540.html) documents the proposal algorithm names and command shapes. This subset accepts the enumerated AES-CBC IKE encryption alternatives, SHA PRF/integrity alternatives, DH groups 19–21, and the documented ESP AES/HMAC transform names. It intentionally leaves AES-GCM out because this model requires an explicit integrity list alongside encryption.

## Synthetic NCS 540 example

```text
ikev2 proposal LAB-IKE-PROP prf sha-256
ikev2 proposal LAB-IKE-PROP dh-group 20
ikev2 proposal LAB-IKE-PROP integrity sha-256
ikev2 proposal LAB-IKE-PROP encryption aes-cbc-256
ikev2 policy LAB-IKE-POLICY match address local 198.51.100.1
ikev2 policy LAB-IKE-POLICY match fvrf any
ikev2 policy LAB-IKE-POLICY proposal LAB-IKE-PROP
ipsec transform-set LAB-ESP mode tunnel
ipsec transform-set LAB-ESP transform esp-256-aes esp-hmac-sha-256
```

The selected command reference also supports comma-separated proposal alternatives and repeated proposal references in policy. The projection preserves their order and checks each policy reference against a defined proposal. A transform set must contain exactly one documented ESP encryption algorithm and one documented ESP integrity algorithm.

A usable tunnel also needs an externally configured keyring with peer identity and authentication material, a credential-bearing IKEv2 profile, an IPsec profile that binds the IKEv2 profile and transform set, and a tunnel interface with valid underlay endpoints. A matching peer configuration and compatible cryptographic parameters are also required. The full Cisco examples include a pre-shared key, which is deliberately not copied here.

The historical `crypto ipsec transform-set LAB-ESP esp-aes 256 esp-sha-hmac` research fragment remains unconsumed. Its source is an operational Cisco 8000 command reference and does not establish that inline IOS-style configuration mode. This NCS 540 syntax is a distinct, platform-scoped documented alternative; it does not reclassify the historical fragment.

## Offline checks

```sh
.venv/bin/python -m pytest -q tests/opennv/test_xr_ike.py
.venv/bin/ruff check opennv_rosetta/xr_ike.py tests/opennv/test_xr_ike.py
```

# C8000V TLS proxy applicability

Cisco documents this workflow for a C8000V running IOS XE 17.14.1a in the SD-Routing role. The router uses the autonomous routing personality and Cisco SD-WAN Manager manages the policy. The source leaves standalone, unmanaged configuration unresolved. The [feature inventory](../inventory/features.psv) marks partial virtual testability only for the enrolled SD-Routing role. The [status query](../fixtures/operations/iosxe.json) follows Cisco’s [TLS proxy verification procedure](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/26-x/sd-routing-cisco-ssl-proxy-26-x.html). No Manager policy or local inspection test is implied.

## Evidence and release scope

| Evidence | What it establishes | Limits |
|---|---|---|
| [C8000V install/config guide: product and mode overview](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/cisco-catalyst-8000v-virtual-routers/introduction.html) | Separates **Controller mode** from **SD-Routing mode**. SD-Routing is an autonomous routing C8000V instance managed by Cisco Catalyst SD-WAN Manager. The guide also calls the standard IOS XE CLI workflow “autonomous mode.” | Mode terminology alone does not prove a specific feature is available in an unmanaged image. |
| [C8000V IOS XE 17.14.x release notes](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/Release-Notes/c8000v-releasenotes-17-14.html) | Announces “Configure SSL/TLS Proxy for Decryption of TLS Traffic on SD-Routing Devices,” describing an autonomous device transparently proxying TLS so UTD can inspect decrypted traffic. IOS XE 17.14.1a is the first 17.14 release. | It associates the feature with SD-Routing and points to Manager policy groups; it does not document a standalone classic-autonomous CLI configuration recipe. |
| [SD-Routing Security Configuration Guide: TLS proxy](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html) | Feature support table lists IOS XE 17.14.1a and Catalyst 8000V/Catalyst 8300. Workflow is explicitly through SD-WAN Manager: configure time, configure CA, create/associate configuration group, configure security policy. | A Manager workflow, not a portable local CLI block or API/YANG payload. |
| [Using Policy Groups for SD-Routing Devices, Release 17.18.x](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/1718x/sd-routing-policy-groups-1718x.pdf) | Release-specific Manager UI material includes TLS/SSL decryption policy fields, including policy name, certificate checks, revocation handling, unsupported protocol/cipher handling, failure mode, certificate bundle, minimum TLS version and proxy certificate attributes. This confirms that the Manager policy workflow is documented for the 17.18.x generation. | It documents UI fields and choices, not an API payload or full native configuration schema. |
| [C8000V 17.18.x release notes](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/Release-Notes/c8000v-releasenotes-17-18.html) | Identifies the current C8000V release family being evaluated. | Its visible 17.18 release notes do not by themselves provide an unmanaged-autonomous TLS proxy CLI recipe. The 17.18 SD-Routing policy-group guide above is the relevant current Manager configuration source. |

## Preconditions to record

- Device/platform: Cisco Catalyst 8000V Edge Software. The cited 17.14.1a support table also lists Catalyst 8300, but that does not broaden this C8000V-specific assessment.
- Release: IOS XE 17.14.1a is the feature’s documented introduction release. The 17.18.x SD-Routing Policy Groups guide documents the continuing Manager workflow for that release family.
- Operating/management profile: autonomous routing device configured/onboarded as an SD-Routing device and managed by Cisco SD-WAN Manager. Controller mode is a distinct product personality and is outside this conclusion.
- C8000V resource baseline in the cited guide: at least 8 GB DRAM and 8 vCPUs.
- Manager prerequisites: time synchronization; a configured certificate authority option (enterprise CA, enterprise CA with SCEP, SD-WAN Manager CA, or SD-WAN Manager intermediate CA); TLS/SSL decryption policy; association to the embedded security policy/policy group and target device.
- Treat TLS proxy output and status commands as readback aids only. Cisco lists `show sslproxy status`, `show sslproxy statistics`, `show crypto pki status`, and `show sd-routing running-configuration | section utd-tls-decrypt`; these do not make the Manager policy a guessed CLI payload.

## Limits worth preserving

Cisco’s TLS proxy guide lists no IPv6 traffic support, no TLS session resumption, renegotiation, or client-certificate authentication, and supports RSA-family cipher suites. OCSP can be used, but CRL checking for server-certificate validation and OCSP stapling are not supported. If the proxy crashes, recovery may take up to two minutes; configured failure behavior determines whether flows bypass or drop during that interval. Preserve policy-specific settings and product-release restrictions when constructing a future test case.

## Evidence needed for a fixture

The guide describes a Manager workflow. Before adding a machine-readable policy example, obtain a supported schema or sanitized export for the target Manager release. Record policy references, generated device commands and object dependencies. Omit certificates, traffic and credentials.

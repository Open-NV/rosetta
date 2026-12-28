# Cisco TrustSec typed subset

The typed `cisco-trustsec` subtree covers IOS manual static SGTs, NX-OS manual static SGTs, and Catalyst 9300 IOS XE global SGACL monitor mode. Static SGTs are restricted to Ethernet interface stanzas. The examples are synthetic and the adapter never configures credentials, AAA, SAP keys, dynamic identity, ACL contents, or policy enforcement.

| Profile | Accepted configuration | Verified scope |
| --- | --- | --- |
| IOS | `cts manual` then `policy static sgt <decimal> [trusted]` | IOS 15SY TrustSec guide, decimal SGT 1–65533 |
| NX-OS | `cts manual` then `policy static sgt <decimal-or-hex> [trusted]` | Nexus 7000 NX-OS 7.x guide, decimal 2–65519 or hex 0x2–0xffef |
| IOS XE | `cts role-based monitor enable` or `cts role-based monitor all` | Catalyst 9300 IOS XE 17.18.x, global SGACL monitor mode with CTS and counters enabled |

For IOS and NX-OS, `trusted` preserves an incoming SGT instead of replacing it with the configured static value. NX-OS static and dynamic policies are mutually exclusive. The NX-OS guide notes manual-mode activation may require an interface state change. This adapter leaves the administrative state alone. Validate hardware, release, TrustSec enablement, link role, and resulting tag behavior before use.

The Catalyst 9300 guide uses `all` in step 3 of the procedure and `enable` in the worked example. Rosetta retains the explicit `all` form using the optional `monitor-keyword` leaf. The existing representation without that leaf continues to emit `enable`. Neither spelling has been verified on a physical switch. The procedure and its example also disagree on per-cell command syntax, which remains outside this adapter.

The Catalyst monitor command selects observation mode. It does not install the SGACL policy or authorize enforcement. The example omits SGACL policy mappings and permits no change to enforcement state.

## Configuration guides

[Cisco TrustSec Configuration Guide for IOS 15SY](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cts/configuration/15-sy/sec-cts-15-sy-book.pdf#page=57), [Cisco Nexus 7000 NX-OS 7.x TrustSec guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/security/configuration/guide/b_Cisco_Nexus_7000_NX-OS_Security_Configuration_Guide__Release_7-x/b_Cisco_Nexus_7000_NX-OS_Security_Configuration_Guide_chapter_011011.html), [Cisco Catalyst 9300 IOS XE 17.18 TrustSec SGACL guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/cts/b_1718_cts_9300_cg/configuring_security_group_acl_policies.html).

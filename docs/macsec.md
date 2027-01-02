# MACsec profile boundaries

[Translate a Cisco policy to Arista EOS through OpenConfig](openconfig-macsec.md). The example carries the cipher, key server priority and SCI setting. It contains no keys. See [why a saved profile alone cannot establish protection](openconfig-macsec.md#what-happened-without-keys).

[The Arista Ethernet WAN test](../lab/eos/l2_forwarding/README.md) found that a destination entered from a MACsec profile affected the entire switch. Rosetta separates EOS global EAPoL settings, flow control encryption and FIPS restrictions from profile-specific key retirement.

**IOS XR satellite exception.** Cisco [excludes MACsec on ASR 9000-hosted 8011 satellite port extenders in XR 26.2.1](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=57). Check the [satellite model, host line card and release](xr-satellite.md) independently of local port capabilities.

Rosetta models explicit policy fields under `device/macsec/policy[name]/config` and the attachment under `device/interfaces/interface[name]/config/macsec` or the managed XE `managed-macsec` sibling. A binding may refer to a policy or key chain provisioned in another configuration. A matching name does not prove that the object exists. The renderer orders policy definitions before bindings. The model leaves unspecified properties absent, including the security policy. Never infer a fail-closed default from absence.

| Platform and source | Typed scope | Outstanding checks |
|---|---|---|
| [Catalyst 9500 IOS XE 17.18](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) | MKA cipher, key-server priority, policy and key-chain references, network-link, interface replay window and explicit interface access control (must-secure or should-secure) | Check port mode, device role, EAP versus PSK and replay window at the interface. |
| [WAN MACsec on autonomous IOS XE 17.x](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_wan_macsec_MKA_support_enhancements.html) | Explicit WAN activation, key-chain references, EAPoL destination and EtherType, one visible VLAN tag | Confirm parent settings and tagged service behavior on the actual link. |
| [Nexus 9000 NX-OS 10.7](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) | Feature enablement, key-chain and policy references, selected cipher or ordered enforce-peer ciphers, include-sci, priority, security policy, confidentiality offset, EAPoL settings, replay window 0 through 596000000 | Check ASIC-specific combinations, SCI restrictions, restart and port-channel behavior. |
| [Cisco 8000 IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=23) | Key-chain, fallback and policy references, cipher, priority, security policy, confidentiality offset, visible tags, control frame exceptions and replay window 0 through 1024 | Resolve supported ciphers per line card, port and release. Verify fallback and transaction behavior on a lab target. |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-data-plane-security) | Physical and [tagged](macsec-pair.md#arista-eos-on-a-tagged-ethernet-handoff) profiles, XPN cipher, MKA priority, rekey period, replay policy, [SCI and permission for unprotected traffic](macsec-pair.md#arista-eos-fallback-to-unprotected-traffic) | Confirm platform support, key source, peer capability and replay behavior. |
| [SONiC](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md) | PORT binding and [offline MACSEC_PROFILE templates](sonic-macsec.md) | Only fixed public marker pairs round-trip. Provision credentials separately. Four separate [metadata probes](../lab/sonic/macsec/) matched the entire profile and port tables in VS. No MKA or forwarding test. |
| [VyOS 1.5](https://docs.vyos.io/en/1.5/configuration/interfaces/macsec.html) | Logical interface, Ethernet source, 128/256-bit cipher, explicit encryption, replay window, MKA priority and static peer MAC or disable | Only fixed public markers represent key-bearing fields; material remains outside the typed model. The [guest software trial](../lab/vyos/macsec/) leaves physical ports untested. |
| [Classic IOS 3750-X and 3560-X](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swmacsec.html) | Explicit authentication LinkSec policy on the interface | Verify hardware, EAP-capable supplicant and separate authentication policy. |
| [Managed IOS XE 17.12.1a](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html) | Explicit activation, policy name, rekey interval, primary and fallback key-chain references, access control, VLAN tag visibility, replay window and EAPoL settings | Verify template preview and actual delivery. Cisco's access-control descriptions are internally inconsistent. Record behavior on the target instead of inferring it from the command name. |

The typed model excludes CAKs, CKNs, SAKs and all key strings. A fragment containing unsupported commands fails strict parsing. Native inspection retains input verbatim and can reveal sensitive data. Never send production configuration to the fixture generator. The reference [community example](https://community.cisco.com/t5/networking-knowledge-base/configuring-macsec-switch-to-switch-with-pre-shared-key/tac-p/5257540) illustrates a separate Catalyst family. Check the guide for the exact target.

The [hardware cases](../inventory/hardware.md) include paired link fragments for autonomous XE, NX-OS and XR. They deliberately omit key provisioning. The two endpoints use different key-server priorities. The [managed XE cases](../fixtures/hardware/iosxe_sdwan.json) cover standalone policy definitions, attached policies, default-policy assumptions and individual bundle members. A template containing those settings requires a compatible Manager and real ports to prove end-to-end encryption. The managed guide uses both a short replay command heading and a longer interface example. The typed profile follows the example with the macsec prefix.

Run the [pair comparison](macsec-pair.md) on two sanitized link configurations before scheduling physical testing.

```sh
rosetta check-macsec-pair iosxe port-a.cfg nxos port-b.cfg
```

The JSON result reports issues and required reviews independently. Exit code 0 means the explicit metadata checks passed. Provisioning, implicit defaults, peer negotiation, physical encryption and failure behavior still require verification.

## What stays visible on a WAN link

[IOS XR on Cisco 8000](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/macsec-encryption-commands.html) and [NX-OS on Nexus 9000](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) can specify a confidentiality offset of 0, 30 or 50 bytes. Rosetta preserves an explicit zero in `confidentiality-offset-bytes` and leaves an omitted value absent. A nonzero offset leaves part of the payload readable. The managed XE on/off setting supplies no byte count. Rosetta rejects conversions that would have to guess one.

IOS XR can also leave one or two VLAN tags visible and make separate exceptions for LACP, LLDP and pause frames. Review each exception against the link design. The Cisco 8000 command reference lists release requirements for each option.

On [standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_wan_macsec_MKA_support_enhancements.html), set the EAPoL EtherType and `macsec dot1q-in-clear 1` on the parent Ethernet port. A tagged subinterface can specify its own EAPoL destination. Rosetta rejects a native VLAN under a parent with a visible tag. It preserves explicit `macsec` activation and a key-chain reference even when the configuration omits a named policy. The [pair check](macsec-pair.md#compare-a-wan-link) still requires a local policy on each end.

Rosetta stores these per-port settings in `macsec-transport` and keeps each platform's syntax separate. On [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html), check the destination and EtherType restrictions for the installed line card. On some Silicon One systems a change can affect other ports. Verify the actual on-wire frames on isolated hardware before deployment. The [offline examples](macsec-variants.md) contain no usable keys.

## Autonomous XE fallback

The [Catalyst 9500 IOS XE 17.18 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) describes the network port commands in its MACsec PSK procedure. The [two fallback cases](../fixtures/hardware/iosxe.json) use different local reference names on each side of one point-to-point link. A lab operator must provision the actual matching keys privately. Rosetta retains the separate primary and fallback references. It rejects an identical local chain name or a missing primary.

```text
interface TenGigabitEthernet1/0/11
 macsec access-control must-secure
 macsec network-link
 mka policy LAB-STRICT-A
 mka pre-shared-key key-chain PRIMARY-A fallback key-chain RESERVE-A
 macsec replay-protection window-size 64
 no shutdown
```

The autonomous spelling uses two tokens in `fallback key-chain`. The managed and XR parsers have their own command forms. With `must-secure`, verify that unprotected payload traffic is dropped while MKA control can still run. With `should-secure`, check the intended permission for unencrypted traffic. An absent command leaves effective policy unresolved.

Restrict this test to a supported physical Ethernet network link. Check for EVC, point-to-multipoint or SAP use before qualification. Those cases are outside this fallback procedure. Validate that the fallback chain has one infinite-lifetime key with a CKN distinct from every primary CKN. The offline device check requires human review of these facts. Verify primary operation, fallback, loss of both usable keys and recovery in isolation.

## Managed service-side Ethernet

The [Catalyst SD-WAN Manager guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-macsec-in-cisco-sd-wan.html) starts at IOS XE 17.12.1a with Manager 20.12.1 for listed hardware. Check the exact chassis, module, port, license and release. The service provider must carry EAPoL across the Ethernet service. A template preview cannot demonstrate that property.

* The key-free physical link examples bind `mka policy` and `mka pre-shared-key key-chain` before enabling `macsec`. A fragment can omit the policy to explore device defaults. The [pair check](macsec-pair.md#managed-ios-xe) requires an explicit policy.
* With a port-channel, inspect every physical member. The device check flags partial protection among the supplied members and requests a complete membership inventory even if every supplied member is enabled. Verify membership and counters on both peers. An EVC on the MACsec physical port and MACsec on a native subinterface are outside this profile.
* Parent `macsec access-control` and `macsec dot1q-in-clear 1` apply to subinterfaces. The latter exposes a VLAN tag and precludes a native VLAN. Rosetta follows the Manager guide's explicit argument. A tagged child can preserve an EAPoL destination and an explicit replay window. The child window overrides the inherited setting. The model keeps each setting where it was configured.
* The [qualified command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html) gives both 0 and 64 for the default replay window. Omission stays unresolved. An explicit zero means strict ordering. Test delayed packets, both failure policies, and any configured EAPoL EtherType or destination rewrite on real ports.

The [regressions](../tests/opennv/test_managed_macsec_binding.py) exercise the service-side profile without provisioning any key. Confirm the Manager preview, deployed running configuration, inherited values and cleartext handling independently.

## Qualification sequence

The [traffic replay](macsec-traffic.md) checks three windows on a must-secure pair, including an interval with carrier up and no secure session. The checked-in example uses synthetic counters.

1. Record the two isolated endpoint models, transceivers, software, licenses, parent and member interfaces, and supported ciphers. Agree on an expected security policy before activation. A should-secure policy can permit cleartext.
2. Provision lab keys outside the repository. Record only opaque references. For each peer record the selected MKA key server, negotiated cipher, SCI and secured state. Verify encrypted transmit and validated receive counters advance in both directions with known test traffic.
3. In a disposable physical lab test mismatched peer credentials and a peer restart. Verify the expected traffic disposition and counters under the selected failure policy. Observe key rotation, fallback, recovery, replay drops and packet reordering independently.
4. Repeat at the expected MTU and rate on the relevant PHY or ASIC. Record drops, throughput and transition duration. Reboot and compare the persisted policy, references and state. Attach sanitized results with the exact build and a case ID.

The [inventory](../inventory/matrix.csv) separates policy coverage from forwarding. These are open hardware checks. No policy parser test establishes encryption, interoperability or throughput.

## VyOS logical interfaces

A VyOS MACsec device is a logical network interface with its own addresses. Rosetta keeps these in `interface/config` and stores its link settings in `interface/config/vyos-macsec`. The [pinned command definitions](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_macsec.xml.in) define the two GCM cipher names, priority 0–255 and replay window 0–4294967295. The [VyOS 1.5 guide](https://docs.vyos.io/en/1.5/configuration/interfaces/macsec.html) treats encryption as optional. The model distinguishes a configured zero from omission and never adds an encryption flag by default. The pinned source definition specifies MKA CAK as 32 hex digits for AES-128 or 64 for AES-256 and CKN as 2–64 hex digits; its [static-key definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/interface/macsec-key.xml.i) specifies 32/64-hex static SAKs. This resolves the 1.5 prose's apparent “64-byte” AES-256 static-key typo.

The [offline cases](../fixtures/typed/vyos.json) use a named Ethernet source. The [tests](../tests/opennv/test_vyos_macsec.py) also cover a disabled peer, duplicate peer addresses, conflicting keying modes and attempted input of keys. Rosetta limits source names to the Ethernet naming patterns it recognizes and static peer names to simple identifiers. It requires a source and an explicit unicast MAC for each static peer. These are conservative translator limits.

The [public VyOS templates](../tests/opennv/test_vyos_macsec_templates.py) retain the exact marker positions already in the repository. The model stores Boolean slots only. It accepts the paired 128-bit or 256-bit MKA CAK marker with the fixed CKN marker, or a static transmit marker and one corresponding receive marker of the same width. The original 128-bit static fixture preserves its historical CAK label in the SAK position for fidelity; this does not imply those keys can be shared. The AES-256 static fixture uses distinct SAK markers. Rendering quotes each fixed marker without looking up environment variables. Actual keys, alternate marker text, mixed widths/modes and incomplete pairs are rejected. Templates always require provisioning and cannot qualify a MACsec pair.

The [VyOS guide](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html)
describes the 256-bit static key as 64 bytes. The pinned
[static key definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/interface/macsec-key.xml.i)
specifies 32 bytes represented by 64 hexadecimal digits. The placeholder
width follows the pinned definition. These markers are offline fixtures.
Live device checks are required for each cipher and mode.

These fragments are intentionally incomplete. Provision all key material separately through a private lab mechanism. Check peer identity, effective encryption, replay counters, rekey behavior and recovery using two isolated endpoints. A successful readback by itself cannot establish protected forwarding.

The [isolated VyOS software probe](../lab/vyos/macsec/) pairs one VyOS endpoint with a Linux peer in a separate network namespace. Its nonsecret candidate is covered by offline regression tests. The [successful trial](../fixtures/captures/vyos/macsec/trial-9.json) recorded three replies, four additional encrypted packets at each endpoint and increases of 316 and 258 decrypted octets. Keys remained in the guest. Both endpoints shared a kernel. Physical validation remains separate.

## Offline key-chain examples

The [Cisco template reader](cisco-macsec-templates.md) replays three placeholder-only research inputs and the [scheduled Nexus example](../fixtures/macsec-templates/nxos-keychain-overlap.cfg). The original two-key fixture omits lifetimes. The scheduled example checks overlapping UTC send windows using the [Cisco NX-OS lifetime syntax](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html). Its deployment blocker remains set even after successful replay. Rollover and packet-loss behavior still require synchronized peers.

## Nexus 9000 attachment rules

For the [NX-OS 10.7 profile](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html), bind the key chain and policy to each eligible Ethernet member. A routed parent covers its subinterfaces. Rosetta rejects port-channel interfaces and selective subinterface bindings during both parsing and rendering. It accepts the Ethernet and Eth spellings with slot/port or slot/port/lane numbering. A syntactically valid name does not establish hardware support.

An interface-only fragment assumes the feature, keys and policy already exist. Rosetta will not insert `feature macsec` automatically. A deployment review must verify global enablement and the peer's configuration.

## Link interruption

The [VyOS recovery trial](../lab/vyos/macsec_recovery/) measures encrypted traffic on both sides of a peer Ethernet outage. Its evidence is separate from the initial exchange.

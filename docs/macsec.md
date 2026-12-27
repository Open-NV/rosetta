# MACsec profile boundaries

Rosetta models explicit policy fields under `device/macsec/policy[name]/config` and the attachment under `device/interfaces/interface[name]/config/macsec`. A binding may refer to a policy or key chain provisioned in another configuration. A matching name does not prove that the object exists. The renderer orders policy definitions before bindings. The model leaves unspecified properties absent, including the security policy. Never infer a fail-closed default from absence.

| Platform and source | Typed scope | Outstanding checks |
|---|---|---|
| [Catalyst 9500 IOS XE 17.18](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-18/configuration_guide/sec/b_1718_sec_9500_cg/macsec_encryption.html) | MKA cipher, key-server priority, policy and key-chain references, network-link and explicit interface should-secure | Check port mode, device role, EAP versus PSK and replay window at the interface. |
| [Nexus 9000 NX-OS 10.7](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html) | Feature enablement, key-chain and policy references, selected cipher or ordered enforce-peer ciphers, include-sci, priority, security policy, replay window 0 through 596000000 | Check ASIC-specific combinations, SCI restrictions, restart and port-channel behavior. |
| [Cisco 8000 IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/macsec/configuration-guide/macsec-config-guide-cisco8000.pdf#page=23) | Key-chain, fallback and policy references, cipher, priority, security policy and replay window 0 through 1024 | Resolve supported ciphers per line card, port and release. Verify fallback and transaction behavior on a lab target. |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-data-plane-security) | Profile attachment, XPN cipher selection and MKA key-server priority | Confirm platform support, key source, peer capability and replay behavior. |
| [SONiC](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md) | PORT reference to a pre-existing MACSEC_PROFILE | Two examples with placeholder keys remain inspection-only. No MACsec fixture was sent to VS. |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html) | Pinned command path checks for the research cases | MKA and static examples contain placeholders. No live MACsec claim. |
| Classic IOS and managed IOS XE | No strict mapping established | Confirm the exact switch or cEdge, license and management-plane support before adding a mapping. |

The typed model excludes CAKs, CKNs, SAKs and all key strings. A fragment containing unsupported commands fails strict parsing. Native inspection retains input verbatim and can reveal sensitive data. Never send production configuration to the fixture generator. The reference [community example](https://community.cisco.com/t5/networking-knowledge-base/configuring-macsec-switch-to-switch-with-pre-shared-key/tac-p/5257540) illustrates a separate Catalyst family. Check the guide for the exact target.

## Qualification sequence

1. Record the two isolated endpoint models, transceivers, software, licenses, parent and member interfaces, and supported ciphers. Agree on an expected security policy before activation. A should-secure policy can permit cleartext.
2. Provision lab keys outside the repository. Record only opaque references. For each peer record the selected MKA key server, negotiated cipher, SCI and secured state. Verify encrypted transmit and validated receive counters advance in both directions with known test traffic.
3. In a disposable physical lab test mismatched peer credentials and a peer restart. Verify the expected traffic disposition and counters under the selected failure policy. Observe key rotation, fallback, recovery, replay drops and packet reordering independently.
4. Repeat at the expected MTU and rate on the relevant PHY or ASIC. Record drops, throughput and transition duration. Reboot and compare the persisted policy, references and state. Attach sanitized results with the exact build and a case ID.

The [inventory](../inventory/matrix.csv) separates policy coverage from forwarding. These are open hardware checks. No policy parser test establishes encryption, interoperability or throughput.

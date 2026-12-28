# VyOS Ethernet EAPOL supplicant

The projection models a wired 802.1X supplicant. Each `ethernet-eapol` entry has an interface name, an optional ordered list of `ca-certificate` PKI names, and an optional client `certificate` PKI name. Duplicate CA names on one interface are rejected. Rendering sorts interfaces and retains CA order.

Example native configuration

```text
set interfaces ethernet eth0 eapol ca-certificate LAB-ROOT
set interfaces ethernet eth0 eapol ca-certificate LAB-INTERMEDIATE
set interfaces ethernet eth0 eapol certificate LAB-CLIENT
```

VyOS documents CA and client certificate references to objects imported into PKI. The client certificate and private key must share a PKI name. Parent CAs are sent in EAP-TLS, and intermediate CA references require available parent chains. See [Ethernet 1.6](https://docs.vyos.io/en/1.6/configuration/interfaces/ethernet.html) and [PKI documentation](https://docs.vyos.io/en/1.6/configuration/pki/index.html).

This configures supplicant references. MAB is a separate authenticator-side method. Identity is omitted because the pinned schema has no identity leaf. VyOS uses the interface MAC when identity is absent. The pinned path index revision `879ddc3b32f6bc39e50c897b29afe77f919a80dd` marks `ca-certificate` multi-valued and exposes `certificate` and `passphrase`. The projection rejects passphrases and unknown leaves. Only the PKI object names are modeled. The device checker reports an unresolved port if the configuration lacks a corresponding interface definition. It always flags the external CA or client key dependency.

## Qualification

Run `pytest -q tests/opennv/test_vyos_eapol.py` and verify emitted commands with `vyos_paths.require_valid`. Tests cover multiple CA references, multiple ports, stable rendering, duplicate rejection, and unsupported leaves. They use synthetic names and the pinned syntax index. They do not confirm PKI object existence, chain correctness, or EAP-TLS completion with switch and RADIUS services. No active lab or device qualification is claimed. A lab qualification should use disposable credentials and an isolated authenticator, confirm each interface's PKI references and authentication outcome, then remove test credentials.

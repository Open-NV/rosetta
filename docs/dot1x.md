# Wired 802.1X and MAC authentication bypass

`dot1x.py` projects a bounded wired authenticator subset for classic IOS, autonomous IOS XE, NX-OS, and EOS. The system setting and each Ethernet interface setting carry a profile tag. Validation requires the system and interface tags to match, global system authentication to be enabled, and interface port control to be explicitly `auto`. An interface must configure authenticator PAE, MAB, or both.

The supported IOS and IOS XE interface commands are `authentication port-control auto`, `dot1x pae authenticator`, `mab`, and a method order containing unique `dot1x` and `mab` entries. NX-OS supports `feature dot1x`, global `dot1x system-auth-control`, the documented interface PAE, auto port-control and host-mode commands, plus `dot1x mac-auth-bypass` and MAB method order. EOS supports global system control and per-interface PAE, auto port-control, and `dot1x mac based authentication`. Rendering emits interface children only, so an integrator can reuse an existing interface stanza.

The extension does not define RADIUS server addresses, keys, AAA method lists, EAP identities, passwords, certificates, guest or failure VLANs, open access, web authentication, timers, or authorization policy. Those settings require separate configuration and policy review. Cisco documents RADIUS server and AAA prerequisites for authenticator service. EOS uses a configured RADIUS service for client decisions. NX-OS 10.7 documentation requires the `dot1x` feature to be enabled before port configuration. The typed NX-OS system model records this explicitly. Platform, release, line card, and access-port support must be checked on the target hardware. Enabling port control changes access behavior for connected clients.

## Vendor references

- [Cisco Catalyst 2960 IOS 15.0(2)SE 802.1X guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/configuration/guide/scg2960/sw8021x.html) documents port control, PAE, and MAB ordering.
- [Cisco Catalyst 9300 IOS XE 17.8 security configuration guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/configuration_guide/cts/b_178_cts_9300_cg.pdf#page=112) supports the release-scoped IOS XE authenticator and AAA examples in the research corpus.
- [Cisco Catalyst 9300 IOS XE 17.9 security command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/command_reference/b_179_9300_cr/security_commands.html) documents authentication ordering and MAB-related commands.
- [Cisco Nexus 9000 NX-OS 10.7 802.1X guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-8021x.html) documents feature activation, system control, PAE, port control, host mode, and MAB.
- [Arista EOS 4.37.1F control-plane security guide](https://www.arista.com/en/um-eos/eos-control-plane-security) documents global system control, PAE and port control, RADIUS use, and per-interface MAC-based authentication.

The API accepts parsed global lines through `global_command(profile, line, system)`, interface children through `consume(profile, name, command, config)`, then validates the system object and the complete list of interface entries with `validate(system, interfaces)`. `global_lines` returns newline-terminated global CLI. `lines` returns newline-terminated interface children without an `interface` header.

## Cisco 8000 IOS XR standalone MAB

The separate `xr-mab` model records the default RADIUS method, profile name,
authenticator controls and physical Ethernet bindings. The
[hardware examples](../fixtures/hardware/iosxr.json) use single-host and
multi-auth modes. Multi-auth availability depends on the line card and
release in the [Cisco 8000 authentication guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-security/configuration-guide/system-security-config-cisco8000/802-1x-and-mac-based-port-authentication/port-based-authentication-methods.html).
These examples cover standalone MAB. Fallback from 802.1X remains outside
the projection.

Both timers are explicit. The [command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/m-802-1-x-and-port-control-commands.html)
gives a reauthentication interval of 60 through 5184000 seconds and a
MAB retry interval of 60 through 300 seconds. The selected server outage
action is `auth-retry`. Test previously authorized and new clients separately
during a RADIUS outage. Verify the effect of restoration and retry timing.

A missing RADIUS server is a dependency warning. A server definition in
the input clears that warning only. The access-policy review remains open
until reachability, identities, authorization and traffic have been
verified on the selected hardware. No server keys are stored in the examples.

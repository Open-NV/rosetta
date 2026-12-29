# Wired 802.1X and MAC authentication bypass

`dot1x.py` projects a bounded wired authenticator subset for classic IOS, autonomous IOS XE, NX-OS, and EOS. The system setting and each Ethernet interface setting carry a profile tag. Validation requires the system and interface tags to match, global system authentication to be enabled, and interface port control to be explicitly `auto`. An interface must configure authenticator PAE, MAB, or both.

## Catalyst IOS and autonomous IOS XE

Keep the choice of first method (`authentication order`) separate from preference after a successful exchange (`authentication priority`). A port can try MAB first and prefer 802.1X. Rosetta preserves an implicit order when only priority is supplied. A method appearing in either list needs its own enablement on that port. The [Catalyst fixtures](../fixtures/research/iosxe.json) include a two-port input where only one permits MAB.

The host modes are `single-host`, `multi-host`, `multi-domain` and `multi-auth`. Confirm the intended admission behavior for data and voice clients. `authentication periodic` and `authentication timer reauthenticate` are independent. A timer without activation requires review. The interval can come from the server or use 1 through 65535 seconds. The [Catalyst 9300 command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/command_reference/b_178_9300_cr/security_commands.html) records an increase to 1073741823 from 17.5.1. Rosetta preserves extended values only for autonomous XE and flags the release dependency. The [IOS reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/security/a1/sec-a1-cr-book/sec-cr-a3.html) covers the classic timers. Transmit and quiet periods use seconds. The [Catalyst retry example](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/configuration_guide/sec/b_179_sec_9300_cg/configuring_ieee_802_1x_port_based_authentication.pdf#page=44) bounds `dot1x max-reauth-req` at 1 through 10.

The [wired AAA model](aaa-method-lists.md#wired-catalyst-aaa) checks the default authentication list separately from endpoint definitions and AAA activation. A named XE list can exist without a modeled port binding. A missing default list remains unresolved. The [classic IOS examples](../fixtures/research/ios.json) with named server objects assume a release that supports those objects. The Catalyst cases are offline examples. Router image results do not establish Catalyst switching behavior.

## EOS and NX-OS

EOS supports authenticator PAE, auto port control and MAC-based authentication. The `always` option enables concurrent authentication. EOS distinguishes `multi-host authenticated` from `multi-host` and `single-host`. It uses `dot1x reauthentication` for activation and `dot1x timeout reauth-period` for the interval or server selection. Quiet, transmit and numeric reauthentication periods accept 1 through 65535 seconds. The idle-host timer uses 10 through 65535 seconds with an explicit `seconds` suffix.

The [six selected cEOS readbacks](../fixtures/captures/eos/wired-auth/trial-1.json) retained the requested lines on cEOSarm-lab 4.35.8M. The global control line moved relative to the interface blocks. Each readback gave the same typed model. The earlier access-port test omitted an explicit switchport mode from readback and remains a separate discrepancy. See the [campaign instructions](../lab/eos/campaign/README.md#wired-authentication) and [offline assertions](../tests/opennv/test_eos_wired_auth.py).

NX-OS requires `feature dot1x` before port configuration. The projection includes global system control, PAE, auto port control, host mode, `dot1x mac-auth-bypass` and method order. The Catalyst and EOS timer extensions are profile-specific.

## What remains to test

Verify the target release, line card and access-port capability. In an isolated lab, confirm RADIUS reachability, authorization for each host mode, loss and recovery of the server, periodic reauthentication and the accounting records received by each collector. Check traffic before and after admission and confirm recovery of existing sessions. The stored examples exclude credentials, certificates and client identities. Guest and failure VLANs, change of authorization, web authentication and dynamic access policy remain outside this projection.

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

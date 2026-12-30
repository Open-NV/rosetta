# Wired 802.1X and MAC authentication bypass

`dot1x.py` projects a bounded wired authenticator subset for classic IOS, autonomous IOS XE, NX-OS, and EOS. The system setting and each Ethernet interface setting carry a profile tag. Validation requires the system and interface tags to match, global system authentication to be enabled, and interface port control to be explicitly `auto`. An interface must configure authenticator PAE, MAB, or both.

## Catalyst IOS and autonomous IOS XE

Keep the choice of first method (`authentication order`) separate from preference after a successful exchange (`authentication priority`). A port can try MAB first and prefer 802.1X. Rosetta preserves an implicit order when only priority is supplied. An explicit 802.1X or MAB method in either list needs its own enablement on that port. Web authentication can appear last. Its portal, certificates and authorization policy require independent review. The [Catalyst fixtures](../fixtures/research/iosxe.json) include a two-port input where only one permits MAB.

The host modes are `single-host`, `multi-host`, `multi-domain` and `multi-auth`. Confirm the intended admission behavior for data and voice clients. `authentication periodic` and `authentication timer reauthenticate` are independent. A timer without activation requires review. The interval can come from the server or use 1 through 65535 seconds. The [Catalyst 9300 command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/command_reference/b_178_9300_cr/security_commands.html) records an increase to 1073741823 from 17.5.1. Rosetta preserves extended values only for autonomous XE and flags the release dependency. The [IOS reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/security/a1/sec-a1-cr-book/sec-cr-a3.html) covers the classic timers. Transmit and quiet periods use seconds. The [Catalyst retry example](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/configuration_guide/sec/b_179_sec_9300_cg/configuring_ieee_802_1x_port_based_authentication.pdf#page=44) bounds `dot1x max-reauth-req` at 1 through 10.

The [wired AAA model](aaa-method-lists.md#wired-catalyst-aaa) checks the default authentication list separately from endpoint definitions and AAA activation. A named XE list can exist without a modeled port binding. A missing default list remains unresolved. The [classic IOS examples](../fixtures/research/ios.json) with named server objects assume a release that supports those objects. The Catalyst cases are offline examples. Router image results do not establish Catalyst switching behavior.

### When an access port cannot authenticate a client

The [IOS command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/command/reference/cr3750.pdf#page=58) and [IOS XE 17.15 access guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/sec/b_1715_sec_9300_cg/configuring_ieee_802_1x_port_based_authentication.html) distinguish four events. Rosetta preserves all four in a single port configuration so that a RADIUS outage cannot silently become a rule for a client with bad credentials.

| Situation | Example interface command | What to check |
|---|---|---|
| Credentials rejected | `authentication event fail action authorize vlan 720` | Restrict access to the intended recovery services. This VLAN assignment requires single-host mode. |
| No response from the client | `authentication event no-response action authorize vlan 710` | Test a client that stays silent and verify guest isolation. |
| RADIUS unavailable | `authentication event server dead action authorize vlan 730` | Test a new client and an existing session separately. A `reinitialize` action can move existing sessions. |
| RADIUS reachable again | `authentication event server alive action reinitialize` | Confirm that clients authenticate again and regain the intended network access. |

Rosetta keeps `authentication event fail action next-method` separate from a restricted VLAN. It warns if the next method is unclear. With `authentication order mab dot1x webauth`, MAC bypass runs first, then 802.1X and finally the web portal. A separate priority list can prefer a stronger method after the initial connection. See Cisco’s [method selection reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/security/a1/sec-a1-cr-book/sec-cr-a3.html).

The [3750](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/command/reference/cr3750.pdf#page=58) and [4500](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/command/reference/xe-311-cmd.pdf#page=64) command references allow an inline retry count from 0 through 5. The [2960 configuration guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_2_e/configuration/guide/b_1522e_2960_2960c_2960s_2960sf_2960p_cg/b_1522e_2960_2960c_2960s_2960sf_2960p_cg_chapter_0110000.html) describes a separate retry command with a narrower range of 1 through 3. The 9300 guide shows a separate count of 2. Rosetta preserves the two forms and rejects conflicting retry settings. Confirm the allowed range on the target release. The switch references also document [IOS violation actions](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/command/reference/cr3750.pdf#page=80) and [IOS XE violation actions](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/security_commands.html). Try a second client in isolation to distinguish `protect`, `replace`, `restrict` and `shutdown`. Explicit reset commands can disappear on readback.

### Phones and workstations on one port

The example below assumes the switch already has the VLANs, RADIUS configuration, wired AAA method lists and global 802.1X enablement. The complete synthetic examples in [IOS](../fixtures/research/ios.json) and [standalone IOS XE](../fixtures/research/iosxe.json) use IDs containing `-campus-`. No credential is embedded.

```text
interface GigabitEthernet1/0/10
 switchport mode access
 switchport access vlan 110
 switchport voice vlan 210
 authentication port-control auto
 dot1x pae authenticator
 mab
 authentication host-mode multi-domain
 authentication order dot1x mab
 authentication priority dot1x mab
 authentication event server dead action authorize vlan 730
 authentication event server dead action authorize voice
 authentication event server alive action reinitialize
!
```

**Critical voice needs an effective host mode.** The [Catalyst 9300 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/sec/b_1715_sec_9300_cg/configuring_ieee_802_1x_port_based_authentication.html) says the switch can accept the voice outage command in single-host and multi-host modes without activating it. Rosetta keeps the command and warns unless multi-domain or multi-auth is explicit. A separate check reports a missing tagged voice VLAN. The `iosxe-campus-dormant-voice` example intentionally demonstrates that risk.

[IOS](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_ez/command/reference/cr2960/cli3.html) and [IOS XE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/layer_2_3_commands.pdf#page=174) distinguish a tagged voice VLAN, priority-only tags (`dot1p`), no automatic phone instruction (`none`), untagged frames and a reset (`no switchport voice vlan`). A named assignment on XE must resolve to one VLAN. Missing assignments remain visible in reference checks. A phone VLAN cannot double as a guest or restricted VLAN. Review the phone's discovery exchange, MAC address limits, client addressing, VLAN state and forwarding on every port in a range. Never assume a routed, private, voice or remote monitoring VLAN is eligible for guest access.

### Evidence and limits

These examples cover the Authentication Manager interface commands. A [subscriber control policy](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/1718-ibns-commands.html) has separate events and actions. Check the actual switch configuration mode before applying changes. Managed SD-WAN, Nexus and EOS do not inherit Catalyst fallback settings. The [admission tests](../tests/opennv/test_catalyst_admission.py) and [phone tests](../tests/opennv/test_catalyst_voice.py) exercise offline parsing and review rules. The router images cannot establish access-switch behavior. Use isolated Ethernet ports with test endpoints and a RADIUS service to verify admission, restrictions and restoration.

## EOS and NX-OS

EOS supports authenticator PAE, auto port control and MAC-based authentication. The `always` option enables concurrent authentication. EOS distinguishes `multi-host authenticated` from `multi-host` and `single-host`. It uses `dot1x reauthentication` for activation and `dot1x timeout reauth-period` for the interval or server selection. Quiet, transmit and numeric reauthentication periods accept 1 through 65535 seconds. The idle-host timer uses 10 through 65535 seconds with an explicit `seconds` suffix.

The [six selected cEOS readbacks](../fixtures/captures/eos/wired-auth/trial-1.json) retained the requested lines on cEOSarm-lab 4.35.8M. The global control line moved relative to the interface blocks. Each readback gave the same typed model. The earlier access-port test omitted an explicit switchport mode from readback and remains a separate discrepancy. See the [campaign instructions](../lab/eos/campaign/README.md#wired-authentication) and [offline assertions](../tests/opennv/test_eos_wired_auth.py).

NX-OS requires `feature dot1x` before port configuration. The projection includes global system control, PAE, auto port control, host mode, `dot1x mac-auth-bypass` and method order. The Catalyst and EOS timer extensions are profile-specific.

## What remains to test

Verify the target release, line card and access-port capability. In an isolated lab, confirm RADIUS reachability, authorization for each host mode, loss and recovery of the server, periodic reauthentication and the accounting records received by each collector. Check traffic before and after admission and confirm recovery of existing sessions. The stored examples exclude credentials, certificates and client identities. Change of authorization, web portal configuration, dynamic access policies and endpoint behavior still need separate validation.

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

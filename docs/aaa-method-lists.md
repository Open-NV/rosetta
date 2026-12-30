# AAA method lists and fallback

Rosetta preserves the configured order of login methods. It never enables
`aaa new-model` implicitly. An IOS or IOS XE fragment without that command
keeps it absent. A missing activation statement is reported as an external
dependency. When present it must precede the lists and may appear only once.

| Profile | Supported subset | Boundaries |
|---|---|---|
| Classic IOS and autonomous IOS XE | Named and default login, EXEC and command authorization, selected accounting lists and explicit `aaa new-model` | An explicit activation can change access even without list bindings |
| Controller-managed IOS XE | Qualified login, EXEC and command authorization and selected accounting lists | Check Manager and device release, template ownership and deployment preview. Local and built-in TACACS+ login methods require the applicable release. |
| IOS XR | Login and EXEC lists | Verify server groups and apply candidate changes only through a separately qualified workflow |
| NX-OS | Default or console login with one group or local | Multiple groups and EXEC authorization remain outside the profile |
| EOS | Default or console login and EXEC authorization | Line, service and command authorization policies remain separate |
| SONiC | `AAA.authentication.login` stored as an ordered string | Local, RADIUS, LDAP or a standalone default. No TACACS+ login, debug, trace, fallback or failthrough flags |

The CLI subset supports `local`, `group radius`, `group tacacs+` and a
uniquely defined named group. Rosetta models one entry on NX-OS, variable-length
ordered lists on EOS and up to four entries on other CLI profiles. The
[Arista login syntax](https://www.arista.com/en/um-eos/eos-user-security#aaa-authentication-login)
allows successive methods. The five-method example tests preservation of order
offline and supplies no evidence of a particular release limit. In the
[local cEOS trials](eos-roles.md#what-the-guest-returned), the console list
remained explicit and the default local list was omitted. Duplicate entries,
login with `none`, missing named groups and secret-bearing syntax fail closed.
The [NX-OS 10.7 guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x.pdf#page=68)
specifies implicit local fallback when remote groups are unreachable.
An explicit `local` suffix after a group is rejected in this profile.
The [IOS XE authentication guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/26-x/configuration_guide/sec/b_26x_sec_9300_cg/configuring_authentication/g_info_about_authentiation.html)
distinguishes no response from authentication rejection. An ordered
fallback list does not imply that a rejected login will fall through.

## Privilege levels and accounting

The [IOS authorization guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_aaa/configuration/15-s/sec-usr-aaa-15-s-book/sec-config-auth.pdf) and [autonomous IOS XE guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-authorizatn-0.html) describe command authorization. In Rosetta, each command list has four keys in `aaa-servers/command-method-list`. They are the profile, operation, privilege level from 0 through 15 and list name. Non-command lists remain in `aaa-servers/method-list`. Rosetta preserves method order within each list. It renders the ordinary lists before the command lists. A text diff can therefore show a move between unrelated scopes.

```text
aaa authorization commands 5 OPS group tacacs+ local
aaa authorization commands 15 OPS group tacacs+
aaa accounting commands 15 OPS start-stop group tacacs+
```

These three rows have distinct keys. A level 5 decision says nothing about level 15. None of these commands attaches the named list to a line. An explicit `aaa new-model` changes access state. Keep a separate recovery path and verify attachment, timeout, rejection, fallback and record receipt in an isolated lab.

| Scope | Autonomous IOS and IOS XE | Managed IOS XE |
|---|---|---|
| Command authorization | Default and named lists, ordered TACACS+ groups and optional terminal `local`, `if-authenticated` or `none` | Default and named lists with TACACS+ groups, `local` or `none`. Validate the selected level in Manager. |
| EXEC, connection, network and command accounting | Explicit default or named lists | Default only, preserving whether the keyword appeared |
| System accounting | Explicit default only | Explicit or implicit default |
| Record mode | `start-stop`, `stop-only` or explicit `none` without groups | `start-stop` or `stop-only` |
| Distribution | Ordered groups or `broadcast` before the groups | Ordered groups. For command accounting, the documented `broadcast logger` form between two groups has a separate flag. |

Rosetta limits these methods to four entries per list. It requires any named server group in the same candidate. Built-in groups can be recorded with missing server references. The project limits command authorization groups to TACACS+ pending effective per-command tests. `none` and `if-authenticated` have dedicated review flags because they can bypass a remote decision. Disabled accounting has a separate review flag. Login still rejects `none`. Shared secrets, local user credentials, console and VTY binding changes and arbitrary policy commands remain outside this subset. Changing an existing AAA subtree requires separate review.

The [IOS accounting guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_aaa/configuration/15-e/sec-usr-aaa-15-e-book/sec-cfg-accountg.html), [IOS XE Catalyst guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-17/configuration_guide/sec/b_1717_sec_9600_cg/configuring_accounting.html) and [IOS XE routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/security-vpn/security-vpn/m_sec-cfg-accountg-0.html) distinguish system events, outbound connections, sessions, service requests and commands. Review system startup with unreachable collectors and confirm both destinations receive broadcast records. The [managed command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) adds network accounting in 17.5.1a, multiple groups in 17.10.1a and `group tacacs+` in 17.12.1a. The managed examples target 17.12.1a or later. Verify Manager preview, template ownership and actual record delivery. No release selection is inferred from the input.

[Regression tests](../tests/opennv/test_aaa_policy_lists.py) exercise all 16 levels, list conflicts, cross-profile rejection and unsafe fallback flags. The [lab input](../lab/c8000v/accounting.cfg) is a disposable console experiment. It has no user or server credentials and must never be applied to a live access path.

## Wired Catalyst AAA

The separate wired method-list subset supports `authentication dot1x`,
`authorization network`, and `accounting dot1x start-stop` (optionally with
`broadcast`) for classic IOS and IOS XE. It accepts RADIUS methods only;
referenced named RADIUS groups must be defined in the same candidate. Classic
Catalyst IOS authentication and network authorization are restricted to the
`default` list with `group radius`. IOS XE parsing can retain named lists, but
the device check flags non-default lists and methods other than `group radius`
for release and binding review. A named list by itself does not bind it to a
port. Interface 802.1X configuration and its required default authentication
list are checked as separate inputs; a missing same-profile default list is
reported as an unresolved reference. See the [wired 802.1X profile](dot1x.md).

Cisco's Catalyst 2960 IOS 15.0(2)SE command reference documents the classic
`default` RADIUS method-list form. The Catalyst 9300 IOS XE 17.17 command
reference permits named method lists and server groups, while its wired 802.1X
guide specifies the default RADIUS group for authenticator operation. These
release documents establish the syntax. Successful authentication requires a
separate client and server test.

## Two independent IOS XE fragments

The first includes an explicit activation and a named login definition.

```text
aaa new-model
aaa authentication login LAB-LOGIN group tacacs+ local
```

The second assumes activation and a TACACS+ service defined elsewhere.

```text
aaa authorization exec LAB-EXEC group tacacs+ local
```

## SONiC evidence

Two saved VS observations for [RADIUS then local](../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-aaa-auth-order.json)
and [local alone](../fixtures/captures/sonic/campaigns/sonic-research-21/sonic-local-auth-order.json)
replay exactly. They verify storage only. The [pinned SONiC schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-aaa.yang)
requires a global TACACS+ credential for TACACS+ authentication. That
credential is outside this project’s typed subset.

## Access review

The [device check](device-check.md) raises `aaa-access-review-required`
on activation or method lists even for identical inputs. Review the actual
authentication process, explicit and implicit bindings, fallback on timeout,
rejection handling, independent emergency access and rollback with the
target release. No reachability or continued access has been established.
A default list can change access without an explicit line binding.

## Command references

- [Cisco IOS XE AAA authentication](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-authentifcn-0.html)
- [Cisco IOS XE AAA authorization](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-authorizatn-0.html)
- [Cisco IOS XR 26.1 AAA method lists](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-security/configuration-guide/system-security-config-cisco8000/aaa-password-security-and-authorization-w/aaa-method-lists.html)
- [Cisco NX-OS 10.7 AAA guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-aaa.html)
- [Arista EOS 4.37 User Security](https://www.arista.com/en/um-eos/eos-user-security)
- [Cisco IOS XE Catalyst SD-WAN AAA command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html)
- [Catalyst 2960 IOS 15.0(2)SE command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/command/reference/cr2960/cli1.html)
- [Catalyst 9300 IOS XE 17.17 security command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-17/command_reference/b_1717_9300_cr/security_commands.html)
- [Catalyst 9300 IOS XE 17.17 wired 802.1X guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-17/configuration_guide/sec/b_1717_sec_9300_cg/configuring_ieee_802_1x_port_based_authentication.html)

## Server-group dependencies

Check [endpoint identity and order](aaa-servers.md#endpoint-identity-and-order) alongside each method. A managed IOS XE private member can resolve its own named group. It cannot satisfy a global `group tacacs+` method. On NX-OS the corrected `nxos-tacacs-group-aaa` example declares the host before group membership and uses one login method. [Negative tests](../tests/opennv/test_nxos_tacacs.py) reject an explicit `local` suffix after a group. VyOS backend controls live under `vyos-login` and do not create CLI method lists.

## Autonomous Catalyst 8000V observations

On release 17.18.5, the [first guest](../fixtures/captures/iosxe/c8000v-accounting/trial-1/observations.json) returned to the expected prompt for all 19 inputs. Two independent reads each retained 16 exact lines. Three command accounting lines containing RADIUS did not match. The projection checks literal presence in input order. It cannot distinguish rewriting from omission.

The [follow-up guest](../fixtures/captures/iosxe/c8000v-audit/trial-1/observations.json) used a separate [18-line plan](../lab/c8000v/audit.cfg). The two reads agreed, with 12 exact matches and no additional unclassified global lines in the selected scopes.

| Selected inputs | Exact lines in both reads |
|---|---:|
| AAA activation | 1 of 1 |
| TACACS+ only, command accounting levels 5 and 15 | 2 of 2 |
| RADIUS only, sequential mixed groups in both orders, or mixed broadcast, command accounting | 0 of 5 |
| Explicit `none` for level 1 command accounting | 0 of 1 |
| EXEC accounting with RADIUS, mixed broadcast or explicit `none` | 3 of 3 |
| Detached SNMP view controls | 6 of 6 |

The protected output contains only a selected subset of the running configuration. The capture does not explain why a line is missing, establish a general release restriction, or demonstrate collector delivery. Rosetta preserves the input, marks command accounting through RADIUS for support review and flags disabled accounting separately. The [replay](../tests/opennv/test_c8000v_audit_capture.py) requires all six differences to stay visible. Check system accounting reachability at startup and keep access to a recovery console.

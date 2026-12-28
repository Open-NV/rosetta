# AAA method lists and fallback

Rosetta preserves the configured order of login methods. It never enables
`aaa new-model` implicitly. An IOS or IOS XE fragment without that command
keeps it absent. A missing activation statement is reported as an external
dependency. When present it must precede the lists and may appear only once.

| Profile | Supported subset | Boundaries |
|---|---|---|
| Classic IOS and autonomous IOS XE | Named and default login authentication and EXEC authorization, explicit `aaa new-model` | An explicit activation can change access even without list bindings |
| Controller-managed IOS XE | Qualified login and EXEC authorization forms | Check Manager and device release, template ownership and deployment preview. Local and built-in TACACS+ login methods require the applicable release. |
| IOS XR | Login and EXEC lists | Verify server groups and apply candidate changes only through a separately qualified workflow |
| NX-OS | Default or console login with one group or local | Multiple groups and EXEC authorization remain outside the profile |
| EOS | Default or console login and EXEC authorization | Line, service and command authorization policies remain separate |
| SONiC | `AAA.authentication.login` stored as an ordered string | Local, RADIUS, LDAP or a standalone default. No TACACS+ login, debug, trace, fallback or failthrough flags |

The CLI subset supports `local`, `group radius`, `group tacacs+` and a
uniquely defined named group. It limits method lists to four entries, with
a single entry on NX-OS. These are Rosetta limits. Duplicate entries,
`none`, missing named groups and secret-bearing syntax fail closed.
The [NX-OS 10.7 guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x.pdf#page=68)
specifies implicit local fallback when remote groups are unreachable.
An explicit `local` suffix after a group is rejected in this profile.
The [IOS XE authentication guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/26-x/configuration_guide/sec/b_26x_sec_9300_cg/configuring_authentication/g_info_about_authentiation.html)
distinguishes no response from authentication rejection. An ordered
fallback list does not imply that a rejected login will fall through.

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

## Server-group dependencies

Check [endpoint identity and order](aaa-servers.md#endpoint-identity-and-order) alongside each method. A managed IOS XE private member can resolve its own named group. It cannot satisfy a global `group tacacs+` method. On NX-OS the corrected `nxos-tacacs-group-aaa` example declares the host before group membership and uses one login method. [Negative tests](../tests/opennv/test_nxos_tacacs.py) reject an explicit `local` suffix after a group. VyOS backend controls live under `vyos-login` and do not create CLI method lists.

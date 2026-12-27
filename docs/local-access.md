# Local authorization fragments

**Keep these examples offline.** An account privilege line can create or change
a user without defining an authentication method. Deploying a fragment could
grant unintended access or disable an existing login. The lab runners never
send these fixtures to a guest. The projection rejects credential-bearing
commands, wildcard command patterns and unrecognized grants. Raw inputs to
`inspect()` and its lossless output still contain every original value.

The `local-access` container records the source profile. Rosetta refuses
cross-profile translation and automatic changes to an existing access policy.
Each list preserves a specific kind of metadata.

| Native scope | Preserved fields | Review separately |
|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cfg/configuration/15-s/sec-usr-cfg-15-s-book/sec-cfg-sec-4cli.html), [IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-cfg-authentifcn-0.html) and [managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) | Local account name and explicit privilege from 0 to 15 | Login method, AAA policy, Manager ownership and effective commands |
| [EOS](https://www.arista.com/en/um-eos/eos-user-security) | Name, privilege and explicit role reference | Authentication and actual role definitions |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-92x/b-cisco-nexus-9000-nx-os-security-configuration-guide-92x_chapter_01000.html) | Named role with numbered feature or feature-group rules | Higher rule numbers take precedence. Confirm feature availability and role assignment. |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/authentication-authorization-and-accounting-commands.html) | Task group and explicit operation/task pairs for selected routing tasks | Inheritance, task catalog and effective membership |
| [VyOS](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in) | Operator group, literal show paths and explicit user memberships | Use [reference checks](references.md) to verify named groups. Verify effective subtree permissions in a separate lab. |

The [SONiC host files](sonic-host.md) have a separate representation.
Database replay cannot validate host login policy. No profile here asserts
that a user can log in, that a command is authorized or that a fallback works.

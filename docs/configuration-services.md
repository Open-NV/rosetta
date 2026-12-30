# Configuration history, notifications and file services

These examples model configuration intent for offline review. No archive, file transfer or event action runs in Rosetta. Each [research record](../fixtures/research/) contains a source, a synthetic configuration and the assumptions to revisit on a specific release. The [baseline](../fixtures/baseline/) holds independent review targets for subsequent runs. None of these examples establishes operational or hardware behavior.

## IOS and autonomous IOS XE history

For a local configuration archive, the path sets a filename prefix. The optional retention count covers 1 through 14 files and the period covers 1 through 525600 minutes. The write trigger and the nested change logger have separate meanings.

```text
archive
 path flash:/checkpoints/$h-$t
 maximum 8
 time-period 1440
 write-memory
 log config
  logging enable
  hidekeys
```

- The [IOS archive reference](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/command/reference/cf_book/cf_m1.html) and [XE versioning guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_cm-config-versioning.html) describe file retention and triggers. The model permits local `flash:` prefixes and also `bootflash:` on XE. Rosetta preserves hostname and timestamp substitutions literally. Review directory existence, capacity, permissions, actual filenames and restore behavior on the target device.
- The [XE change logger](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_cm-config-logger-0.html) records configuration actions. Check its output independently. Never treat `hidekeys` as evidence that an archive or transcript is safe to publish.

## Local syslog notifications

The [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/eem/configuration/15-s/eem-15-s-book/eem-policy-cli.html), [XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_eem-policy-cli.html) and [Nexus](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-eem.html) examples cover Embedded Event Manager applets with one literal syslog detector and one or more labeled syslog messages.

| Profile | Example detector | Modeled count |
|---|---|---|
| IOS and autonomous IOS XE | `event syslog pattern "LINK-3-UPDOWN" occurs 2` | 1 to 32 |
| NX-OS | `event syslog occurs 2 pattern "LINK-3-UPDOWN"` | 1 to 65000 |
| Autonomous IOS XE | `event none` | Manual invocation only |

An autonomous IOS XE applet with `event none` can include multiple ordered syslog actions with explicit priorities. It cannot also specify a pattern or occurrence count. Rosetta only translates the registration. It never invokes the applet. The separate managed IOS XE model retains its restrictions on priorities.

Rosetta retains notification order and label spelling and checks for duplicate labels and direct matches between message text and any modeled detector. The [tests](../tests/opennv/test_eem_notifications.py) exclude scripts, command actions, variables and arbitrary expressions. Prefixes added by a device or another logging service can affect matches. Verify actual event selection, delivery rate, ordering and feedback risks on an isolated system.

## File service boundaries

| Profile | Modeled settings | Checks still required |
|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/security/d1/sec-d1-cr-book/sec-cr-i2.html), [autonomous XE](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/security-vpn/security-vpn/m_sec-usr-ssh-sec-copy-0.html) and [managed XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html) | Explicit SCP server state | Check SSH, authentication, authorization, management reachability and Manager approval on a cEdge |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ssh-and-telnet.html) | `feature scp-server` in the existing feature list | Verify service exposure, role and permissions |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/host-services-and-applications-commands.html) | TFTP client source interface | Resolve the source interface and confirm effective addressing and routing |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/service/tftp-server.html) | A read-only directory below `/config/`, explicit IPv4 or IPv6 listeners, optional VRFs and port | Verify local addresses, isolated reachability, directory contents and file permissions. Uploads are excluded |

Use `check_references` on the assembled model to resolve named XR interfaces and VyOS VRFs. Changing an existing archive, file service or same-name applet requires explicit replacement. The [archive](../tests/opennv/test_config_archive.py), [Cisco](../tests/opennv/test_cisco_file_services.py) and [VyOS](../tests/opennv/test_vyos_files.py) tests cover accepted inputs and failure cases. No example includes credentials or an actual transfer.

## Source selection and discovery

The [Nexus 9000 command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_i_cmds.html) permits an optional VRF on `ip ssh source-interface`. The model preserves the unqualified command separately from each explicit VRF. The source belongs to the outbound SSH client. Check that the interface exists, owns a suitable address and reaches the intended destination in the chosen routing context. A declaration alone cannot establish that the connection succeeds.

[IOS XR on Cisco 8000](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/configuration-guide/system-management-configuration-guide-for-cisco-8000-series-routers-cisco-ios-xr-releases/cisco-discovery-protocol/enabling-cdp-sf.html) uses bare `cdp` globally and under each selected physical Ethernet interface. The package must be installed. The [command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-cdp-commands.html) also documents `no cdp`, an advertisement timer of 5 to 254 seconds and a holdtime of 10 to 255 seconds. A configured holdtime must exceed the timer. Check the effective defaults when only one is explicit. Review the advertised information before enabling discovery on a handoff to another organization.

The [assembly checks](../tests/opennv/test_management_scope.py) supply missing interface, VRF and routing process declarations separately. They test that the original fragment reports the expected missing reference and that the combined model resolves it. Explicit service exposure, archive access, event feedback, SSH source selection and IOS XR BFD require further review even with identical configuration readback.

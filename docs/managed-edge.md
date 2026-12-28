# Managed IOS XE edge access controls

This document describes three narrow projections for the `iosxe_sdwan` profile. The profile keeps Cisco SD-WAN Manager qualified CLI syntax distinct from autonomous IOS XE configuration. These projections do not prove that a Manager template was accepted, that a certificate is enrolled, or that an EEM applet ran.

## Console and VTY lines

The adapter models `line console 0`, `line vty 0 4`, `exec-timeout`, and the supported SSH transport statements. Cisco’s qualified command reference documents the `line` command from IOS XE Catalyst SD-WAN 17.2.1v and `exec-timeout` from 17.10.1a. The timeout syntax makes seconds optional. The model preserves that distinction, so `exec-timeout 10` remains distinct from `exec-timeout 10 0` even though both encode ten minutes.

The projection records line settings only. It does not establish authentication policy, console recovery, reachability, or the management plane’s effective access controls. Device checking adds a console access review issue.

## Trustpoint settings

The managed trustpoint subset includes the trustpoint name, `ca-check-strict`, and self-signed enrollment metadata. Cisco lists trustpoint qualification in IOS XE Catalyst SD-WAN 17.2.1v and identifies `ca-check-strict` as added in 17.18.1a. Cisco’s trustpoint section includes an `enrollment selfsigned` example. Its separate enrollment command syntax section spells the keyword as `enrollment self`. Rosetta preserves both spellings. Confirm the accepted form on the target release before deployment.

The managed trustpoint projection is separate from autonomous IOS XE trustpoint enrollment. It excludes enrollment URLs, terminal enrollment operations, certificate contents, private keys, and credentials. The trustpoint declaration does not mean that a certificate exists or is trusted. Device checking requires review of the trust anchor and peer validation behavior.

## EEM applets

For managed IOS XE SD-WAN, this projection represents an applet with `event none` and a restricted syslog notification action. Cisco’s Event Commands reference documents `event none` for manually run applets from 17.7.1a. The model preserves this manual state and does not infer a trigger. The autonomous IOS XE projection separately models a literal `event syslog pattern` detector and notification action. Cross-profile rendering is rejected.

Only a bounded action that writes a literal syslog message is represented. The adapter does not execute EEM commands, infer operational behavior, or claim that manual activation occurred. Device checking adds manual activation and notification review issues.

## Cisco references

- [Cisco IOS XE Catalyst SD-WAN Qualified Command Reference Guide, Line Commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html)
- [Cisco IOS XE Catalyst SD-WAN Qualified Command Reference Guide, Crypto Commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html)
- [Cisco IOS XE Catalyst SD-WAN Qualified Command Reference Guide, Event Commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-event-commands.html)

# Event registration declarations

Rosetta recognizes IOS XR user EEM policy registration and EOS event handlers with a single literal `echo` token. It does not inspect, generate, install, or execute Tcl/Bash content. Runtime behavior is not part of the typed result.

## IOS XR EEM registration

These forms register a policy by basename.

```text
event manager policy <basename>.tcl username <username> type user
event manager policy <basename>.tcl username <username> persist-time <seconds|infinite> type user
```

The basename must be a simple `.tcl` filename with no directory component. The username is a literal identifier. The projection stores only basename, username, `type user`, and optional authentication persist-time metadata. It rejects system policy declarations, paths, extra commands or metadata, duplicates, and malformed values. Cisco describes the command as registering an EEM policy to run for an event defined inside the Tcl policy. Registration is not proof that a policy file exists, is safe, or is valid.

The example policy is an external dependency. The username must exist and have suitable AAA authorization. Cisco specifically notes that AAA event-manager authorization must be configured before EEM registration. File presence and contents, command permissions, event behavior, and operational impact require manual review.

## EOS event handlers

An EOS handler can declare the following literal action.

```text
action bash echo <single-identifier-token>
```

The token contains letters, digits, underscores, or hyphens and begins with a letter. The only supported triggers are `onboot` and `on-intf ethernet <port-number> operstatus`. An optional `delay` is bounded to 0–86400 seconds by this projection. All other Bash commands, arguments, scripts, shell metacharacters, variable substitutions, quoting, redirects, and extra command lines reject.

Arista documents that an onboot handler can also run when leaving event-handler configuration mode. The Ethernet operational-status trigger runs on a state change and supports interface context. Even the narrow `echo` command executes a shell command. This projection never runs it. Inspect deployment timing and EOS release behavior before applying a declaration.

## Cisco and Arista sources

- [Cisco NCS 560 IOS XR 25.1–25.4 System Monitoring Configuration Guide, EEM registration](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/system-monitoring/25xx/b-system-monitoring-cg-25xx-ncs560.pdf#page=68) — `event manager policy`, username, optional persist-time and system/user type, available policy file and AAA prerequisites.
- [Cisco 8000 IOS XR 25.1–25.4 EEM policy guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/25xx/configuration/guide/b-system-monitoring-cg-cisco8k-25xx/configuring-and-managing-embedded-event-manager-policies.pdf#page=16) — corroborates policy registration syntax and Tcl policy-file relationship for a separate IOS XR platform family.
- [Arista EOS 4.37.1F CLI manual: Running Bash Shell Commands Automatically with Event Handlers](https://www.arista.com/en/um-eos/eos-command-line-interface-cli) — action/trigger/delay semantics, boot and interface status examples, and the event-handler mode exit behavior.

Rosetta checks a named Ethernet port against the device model and reports XR user authorization and policy files as external dependencies. Typed values describe declarations only. They do not establish file/user/interface dependencies, event-manager authorization, policy safety, shell-command safety beyond the parser’s literal grammar, or runtime outcomes.

## cEOSarm 4.35.8M readback

The [link handler trial](../fixtures/captures/eos/declarations/observations.json)
entered `trigger on-intf ethernet 1 operstatus`. The switch stored
`trigger on-intf Ethernet1 operstatus` before the action. Rosetta accepts
both spellings and renders the spaced one. Two reads per stage agreed on
the 60-second delay, the change to 15, the return to 60 and the empty
result after removal. No link was deliberately changed. These observations
leave trigger timing and action execution unverified.

Run `bash lab/eos/run.sh declarations` with the isolated lab idle. The same
trial includes [repository diagnostics](eos-packages.md). The command
path index in a diagnostic starts at zero. Offline replay uses
`pytest tests/opennv/test_eos_declarations.py`.

# Offline change-marker artifacts

This module parses and renders one change-marker command as an offline typed artifact. It has no device connector and does not execute commands. Its output must remain separate from ordinary device configuration translation.

Supported markers are an EOS configuration-session opener and an NX-OS checkpoint creation command. The model does not accept session commit or abort, checkpoint deletion, rollback, configuration replacement, scripts, or any command that applies a checkpoint.

## EOS configuration session

For a complete named session with edits, use the [EOS session checker](eos-session.md). The opener alone carries no edits or decision.

Two [cEOSarm 4.35.8M trials](../lab/eos/transactions/README.md) reproduced stale snapshot replacement. A named commit changed the intended Ethernet6 description and also removed the Ethernet7 description set after the session opened. Review all intervening changes and rebuild the candidate on a changed baseline.

EOS 4.37.1F documents `configure session [session_name] [abort | commit | [description description]]`. The model supports these opener forms.

```text
configure session
configure session LAB-CHECK
configure session LAB-CHECK description documentation-only
configure session description planning baseline
```

With no name, EOS generates a session name. This typed artifact carries no staged configuration edits. EOS documents that session commit replaces running configuration from the session snapshot plus its edits, so a marker must never be treated as permission to commit.

## NX-OS checkpoint creation

Cisco NX-OS 10.6(x) documents `[no] checkpoint { [cp-name] [description descr] | file file-name }`. This model supports only the named or generated checkpoint form, with an optional description.

```text
checkpoint stable
checkpoint stable description synthetic baseline
checkpoint
checkpoint description baseline capture
```

NX-OS documents checkpoint names as alphanumeric, at most 80 characters, with no spaces. Names cannot begin with `system`. Descriptions are at most 80 alphanumeric characters including spaces. A name without a description is still a checkpoint creation artifact. The model cannot establish whether a name already exists or whether storage and device prerequisites are satisfied.

The original research example `checkpoint rosetta-lab description synthetic-baseline` fails because both fields contain hyphens. The cited guide specifies alphanumeric names and descriptions. A documented alternative is `checkpoint rosettalab description synthetic baseline`.

## Offline command

Use a text file containing a single opener. Run `rosetta audit-operation change-marker nxos checkpoint.txt` or `rosetta audit-operation change-marker eos session.txt`. The report omits identifiers and command text. A successful round trip remains blocked for deployment. The parser reserves action keywords and their abbreviations so that a name cannot become an operation.

## Typed interface

`parse_change_marker(profile, native)` returns a profile-discriminated dictionary. `render_change_marker(profile, data)` validates and returns one canonical native command ending in a newline. Both are pure offline functions. They do not commit EOS sessions, apply NX-OS checkpoints, or contact devices.

## Vendor references

- Arista EOS 4.37.1F User Manual, [Session Management Commands: configure session](https://www.arista.com/en/um-eos/eos-session-management-commands#configure-session). The manual documents the opener, optional name and description, and separate abort/commit options.
- Cisco Nexus 9000 NX-OS System Management Configuration Guide, Release 10.6(x), [Rollback: Create Checkpoint](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x/m-configuring-rollback-10x.html). The guide documents the creation syntax, 80-character limits, allowed name/description characters, reserved `system` prefix, and distinct rollback procedure.

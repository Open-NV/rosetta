# SONiC PAC CLI subset

This parser covers a small upstream-documented Port Access Control command
sequence. PAC CLI commands are kept separate from CONFIG_DB JSON and from
host-side configuration files.

The command forms come from the merged [SONiC PAC CLI update](https://github.com/sonic-net/SONiC/pull/1655). The listed commands configure
system authentication control, an 802.1X authenticator port, periodic
reauthentication, maximum users, and MAB using PAP. The [pinned table definition](https://github.com/sonic-net/SONiC/blob/e0636b3e288bbea7d84c264ca0e178d6de445d49/doc/pac/Port%20Access%20Control.md) sets a 1–65535 second reauthentication interval and a 1–16 client limit. The latter requires multi-auth on the same port. The example enables it on both ports.

The [SONiC 202411 release notes](https://github.com/sonic-net/SONiC/blob/master/doc/release-notes/SONiC_202411_Release_Notes.md) mark PAC as Alpha. A syntactically accepted sequence does not establish that a target image or ASIC supports PAC, that the authentication server is configured, or that a client becomes authorized.

## Use and validation

`parse(text)` accepts only the exact command subset and requires the global
enable command first. The parser uses the example’s per-interface order as a conservative replay convention. Repeated commands, unknown options, comments, credential-bearing text,
unsupported values, and out-of-order sequences fail closed. The typed
`PacConfig` is immutable. `render(config)` emits the validated sequence in its
original order and never executes commands.

The fixture at `fixtures/cli/sonic.json` contains synthetic native text and
read-only commands to use for later device verification. Do not treat those
show commands as having been run as part of parser tests.

On a lab release with PAC, use these read-only verification commands.

```text
show authentication interface
show authentication clients
show mab interface
show dot1x
```

Interpret output only after confirming the image's PAC availability and the
intended RADIUS/MAB configuration. No passwords, shared secrets, or server
credentials belong in the parser fixture.

## Conflicting CONFIG_DB spellings

In section 3.2.1 of the pinned design the JSON uses `multi_auth` and
`enable`, while the field descriptions give `multi-auth` and the
string `true`. The two [inspection cases](../fixtures/research/sonic.json)
`sonic-pac-db-example` and `sonic-pac-db-fields` retain both interpretations.
The native inspector preserves the original bytes. The typed CONFIG_DB
projection now stores each spelling explicitly. It also stores a separate
JSON scalar encoding for `reauth_period` and `max_users_per_port`. This lets
tests compare the two variants without choosing which spelling a deployed
authenticator implements.

[The four VS captures](../fixtures/captures/sonic/campaigns/sonic-relay-pac-8/)
returned both numeric fields as strings. Two inputs used numbers and both
comparisons failed on those fields. The two string inputs matched. All four
are tested against the saved results. An encoding change must remain visible
when checking an independent readback. The CLI and database projections stay
separate. `check-device` requires release and dialect review even for a match.
An isolated authentication server and test clients are needed to verify
authorization, method order, fallback, reauthentication and revocation.

## MAC move guard

The [pinned MAC move model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mac-move-guard.yang)
defines two distinct actions, an enable switch, a threshold and two time
intervals. The three stored examples exercise both actions and explicit
disablement. The [VS comparisons](../fixtures/captures/sonic/campaigns/sonic-access-36/)
cover only the database. Confirm MAC learning, actual port or ACL action,
recovery timers and resource limits on the intended hardware.

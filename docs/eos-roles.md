# EOS custom role definitions

Rosetta models a bounded EOS subset for defining custom command authorization roles. It does not create users, assign roles to users, change the default role, configure AAA method lists, or evaluate role regexes.

```text
role LAB-OBSERVER
   10 permit mode exec command show clock
   20 deny mode exec command reload
   30 deny mode config command router
```

The typed `eos-roles` container has a profile-bound list of named roles. Each role has a user-ordered rule list keyed by its EOS sequence number (1 through 256), with `permit` or `deny`, a supported mode selector, and a command pattern. Rule rows render with the three-space indentation shown above. Explicit sequence numbers preserve rule identity and order. Unnumbered native rows receive EOS's documented default increment of ten.

EOS checks rules in sequence order, and the first matching rule decides authorization. Command and extended mode expressions are regular expressions. Rosetta stores these expressions as text and applies conservative character, length and structure checks. It rejects unmatched groups, dangling escapes and invalid repetition bounds. Those checks cannot establish whether the switch accepts a pattern or which commands it matches. It never evaluates them. Inputs outside this subset fail closed. Changes to the typed `eos-roles` feature are treated as a reviewed unit during merge.

The device review flag `eos-custom-role-assignment-and-command-authorization-review-required` reminds operators that defining a role does not assign it or prove its effective access. Review the commands and order on the intended release before applying them. The regex-mode and omitted-mode examples remain offline cases.

Arista documents custom roles as ordered permit/deny rules with sequence values 1–256, common modes `exec`, `config`, and `config-all`, and regex-based command expressions. Exiting role configuration mode saves changes to running-config. The `abort` command discards pending edits. See [EOS 4.37.1F User Security: Role-Based Authorization](https://www.arista.com/en/um-eos/eos-user-security#role-based-authorization).

## Account references

The separate account metadata profile can refer to one of the built-in roles
`network-admin` and `network-operator` or an explicitly declared custom role.
The closed-world reference check reports `eos-account-role` and the account
position if a definition is missing. The check works in either declaration
order and requires the name to match exactly. A resolved reference leaves the
account and authorization review flags in place. The model does not provide
credentials, infer the default role or establish actual access.

## What the guest returned

Two disposable cEOSarm-lab 4.35.8M boots produced identical scoped observations in
[trial 1](../fixtures/captures/eos/management-declarations/trial-1/observations.json)
and [trial 2](../fixtures/captures/eos/management-declarations/trial-2/observations.json).
The [probe](../lab/eos/management/probe.py) checks an empty selection first,
then takes two reads per phase. The manifest beside each report records the
image identity, runner revision, input hashes, resources and UTC window.

| Phase | Result on both reads in both guests |
|---|---|
| Define | All three rules above appeared in order. |
| Insert | Adding just `15 permit mode exec command show version` placed it after 10 and before 20. |
| Login lists | `aaa authentication login console local` appeared. The switch returned a prompt for `aaa authentication login default local` and omitted it in the output. Arista documents local as the default. |
| File systems | The [explicit crash directory](eos-file-systems.md#what-persisted-on-ceosarm-4358m) returned a diagnostic. The role and console list remained visible. |
| Remove | Both reads returned to the empty selection. |

This covers configuration visibility only. No one logged in or exercised the
role. No file operation, restart or persistence check took place. Use
`bash lab/eos/run.sh management` with a fresh private cache and the licensed
image described in the [lab guide](../lab/README.md). The replay checks rule
order, missing lines, unexpected values and diagnostics without starting Docker.

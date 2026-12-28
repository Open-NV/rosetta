# Isolated VyOS login backend checks

Use the [VyOS runner](../README.md) with the verified 2026.12.24 rolling ISO. Start only one of these commands at a time. Confirm that the guest and its container have stopped before the next run.

| Run from the repository root | Fixed input | Checked settings |
| --- | --- | --- |
| `lab/vyos/run.sh aaa` | [TACACS+](candidate.set) | Ethernet IPv4 source, mandatory mode, shared timeout, two ports and one disabled endpoint |
| `lab/vyos/run.sh aaa-radius` | [RADIUS](radius.set) | Two Ethernet address families, request sources, per-server ports, priority and timeout, mandatory mode |

Each phase validates the candidate digest and CLI paths before booting the isolated snapshot. The [VyOS login validator](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/system_login.py#L160-L221) requires a key on each endpoint and disallows both backends in one configuration. The harness supplies a different random value to each temporary endpoint with transcript logging disabled. Neither the values nor guest state are exported. A rejected commit triggers a discard attempt.

The initial and final queries select only fixed non-secret leaves. The sanitizer requires an empty initial selection, the expected image version and an exact final set of commands without duplicates. It removes terminal escape sequences, normalizes quoting and preserves query order. The private output directory under `.lab-cache` contains the candidate, observed statements and provenance. Keep all console logs private. The repository contains the [TACACS+ capture](../../../fixtures/captures/vyos/aaa/) and [RADIUS capture](../../../fixtures/captures/vyos/aaa-radius/).

These fragments cannot be committed alone because the keys are omitted. No external server, backend login, failover, packet exchange, recovery or privilege outcome is qualified. The initial local ISO console session is required to configure the guest.

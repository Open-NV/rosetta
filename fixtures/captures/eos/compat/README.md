# cEOSarm-lab compatibility runs

Four isolated guests ran the [same command plan](../../../../lab/eos/campaign/compat-v1.json) in sequence. The lab matched each observed prompt with the expected CLI mode before sending a child command. Use `lab/eos/run.sh campaign-compat` with the licensed image. The retained classifier rejection produces a nonzero campaign status.

All four guests returned the same results for the first four cases.

- RIP stored the host input `192.0.2.7/24` as network `192.0.2.0/24`.
- The flat PIM command returned under `router pim sparse-mode` and `ipv4`. The group prefix survived. Adding a second disjoint prefix for the same RP retained both entries.
- The IPv4 ACL header and permit rule matched. This checks only the definition.

| Guest | ACL match inside class map | DSCP marking |
| --- | --- | --- |
| [Trial 1](trial-1.json) | Unexpected class-map prompt. Match skipped. | Unexpected policy prompt. Class and action skipped. |
| [Trial 2](trial-2.json) | Command unavailable on three attempts. | Unexpected policy prompt. Class and action skipped. |
| [Trial 3](trial-3.json) | Command unavailable on three attempts. | Unexpected policy-class prompt. Action skipped. |
| [Trial 4](trial-4.json) | Command unavailable on three attempts. | Policy, class and DSCP 18 returned in the expected hierarchy. |

The final prompt patterns use the observed class map, policy and class identifiers. The command plan did not change. No guest attached the policy to a port. Without a classifier and actual traffic there is no evidence of packet matching, forwarding or marking.

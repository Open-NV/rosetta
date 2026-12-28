# EOS chassis configuration

The typed EOS chassis subtree models the supervisor redundancy protocol and port mirroring to the CPU. It accepts `rpr`, `simplex`, and `sso`, plus CPU mirror sessions whose sources are Ethernet or port-channel interfaces with `rx`, `tx`, or `both` direction.

```text
redundancy
 protocol sso
monitor session LAB_CPU source ethernet 1 rx
monitor session LAB_CPU destination cpu
```

Arista documents SSO under `redundancy` / `protocol sso` for modular switches with redundant supervisors. SSO synchronizes running and startup configuration and Layer 2 state. Layer 3 protocols can still lose traffic during switchover. Review the target chassis, EOS release, protocol behavior, and recovery design before deployment. [Supervisor redundancy](https://www.arista.com/en/um-eos/eos-supervisor-redundancy)

Arista documents CPU as a mirror destination, never a source. Mirror sessions can use Ethernet or port-channel sources, and the source direction can be ingress, egress, or both. Session capacity varies by platform, and mirrored traffic is rate-limited by control-plane protection. Check source/destination conflicts, forwarding capacity, platform support, and supervisor load on the target. [EOS 4.37.1F data transfer](https://www.arista.com/en/um-eos/eos-data-transfer)

`check_device` marks either feature for hardware review. Test switchover and packet capture on the target chassis. Rosetta preserves separately named sessions and requires review when a merge would change an existing session or redundancy protocol.

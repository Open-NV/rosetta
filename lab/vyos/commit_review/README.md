# VyOS configuration and access trials

These probes use the signed VyOS 2026.12.24-0014 rolling live image on
one QEMU CPU, with an isolated Ethernet hub and no peer. Docker has one
CPU, a 3 GiB limit, a read-only root filesystem and no external network.
Each guest was removed before the next boot. Only the initially observed
100-revision setting and exact reviewed command tokens may enter the
published reads. Unexpected values are counted without their text.

## What changed

The [commit input](candidate.set) contains ten commands from five
[research examples](../../../fixtures/research/vyos.json). The runner
stages the first command twice, first discarding it and then committing
it. Each subsequent group receives its own commit. Two selected
`show configuration commands` reads follow each phase.

| Phase | [Trial 1](../../../fixtures/captures/vyos/commit-review/trial-1/observations.json) | [Trial 2](../../../fixtures/captures/vyos/commit-review/trial-2/observations.json) |
|---|---|---|
| Discard | The default remained 100. | Both reads showed 100. |
| Revision retention | Both reads showed 20. | Both reads showed 20. |
| IPv4 input filter | The first drop action appeared on the initial read and disappeared from later selections. | The drop action, source prefix and later accept action remained present. |
| IPv6 input filter | The IPv6 rows appeared. The earlier IPv4 discrepancy remained. | All six input rule statements appeared. |
| Static SRv6 | The prefix, next hop and segment list appeared. | Both reads preserved the ordered segment list. |
| SNMP | Contact and location appeared. | Both final reads reproduced all ten input statements after parsing. |
| Foreground monitor | The console ended unexpectedly. No monitor result or normal shutdown was recorded. | The listener started, stopped and reported zero packets. The guest powered off. |

The first trial has no positive inventory credit. It cannot distinguish
a selection artifact from an actual change to the first rule. The next
runner removes terminal control sequences, handles carriage returns before
selecting complete lines and [disables signal handling on QEMU's serial
backend](https://www.qemu.org/docs/master/system/invocation.html) so Ctrl-C
can reach the foreground command. The second trial also checked the guest
version on the console. Each trial has its own script revision and hashes
in the manifest beside its observations.

The measurements cover selected configuration only. The model still
flags the [input firewall](https://docs.vyos.io/en/rolling/configuration/firewall/ipv4.html)
and [static segment route](https://docs.vyos.io/en/rolling/configuration/protocols/static.html)
for review. The [SNMP guide](https://docs.vyos.io/en/rolling/configuration/service/snmp.html)
describes service behavior separately from metadata. No SNMP community or
user was configured. There was no packet forwarding, polling, test of which
packets match the [monitor filter](../../../docs/vyos-monitor-traffic.md),
configuration save, revision pruning or reboot.

## Separate access review

[Trial 3](../../../fixtures/captures/vyos/commit-review/trial-3/observations.json)
used the separate [access input](../access_review/candidate.set). The initial
retention was 100. Both reads after the change showed 30. A later commit
added the LAB-OPS operator group with an allow entry for `show`. No user
was assigned to it. Both settings remained visible across the remaining
attempts.

| Attempt | Observation | What remains open |
|---|---|---|
| [OpenVPN](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn.html) server | All eight commands returned prompts. Commit produced a diagnostic. Both subsequent reads omitted the tunnel. | The named certificates were absent. No conclusion about the exact diagnostic cause, TLS negotiation or SSTP. |
| [WireGuard](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html) disabled interface | The address and disable statements returned prompts. Commit produced a diagnostic and both reads omitted the interface. | This intentionally incomplete command-path example supplied no key or peer. The typed WireGuard profile requires external key references. No handshake was attempted. |
| Foreground monitor | The second fixed filter entered listening state and stopped with zero packets. | No saved file or filter-accuracy result. |

The runner discarded the candidate after each commit diagnostic. Only
the outcome category is retained. The [operator definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in)
and live readback say nothing about effective authorization for a user.

A [follow-up with temporary credentials](../vpn_policy/README.md) reproduced the WireGuard address and disabled state, then isolated the OpenVPN role restriction. The results above describe the original attempt.

## Reproduction

Install Rosetta and build the local helper with
`docker build -t opennv-rosetta-vyos-lab:local lab/vyos` from the repository
root. Place the exact live image and its detached signature in the
[VyOS cache](../README.md#run). Run each command separately with a new,
absolute private output directory that does not yet exist. Use a path
without commas. Wait for the first command to return and confirm that the
lab container has been removed before the next command. The launcher asks
for the [live CD console login](https://docs.vyos.io/en/rolling/installation/install.html)
with terminal echo disabled. It never writes the login to disk.

```sh
bash lab/vyos/commit_review/run.sh "$HOME/rosetta-commit-trial" commit_review
python3 lab/vyos/commit_review/sanitize.py commit_review "$HOME/rosetta-commit-trial/observed.tsv"
```

```sh
bash lab/vyos/commit_review/run.sh "$HOME/rosetta-access-trial" access_review
python3 lab/vyos/commit_review/sanitize.py access_review "$HOME/rosetta-access-trial/observed.tsv"
```

For the [BGP translation check](../../../docs/openconfig-bgp.md), the
[fixed commands](../bgp_review/candidate.set) configure one IPv4 peer
through OpenConfig, then add a second IPv6 peer. The preflight step
recreates the first seven commands from the IOS XE example and checks
all nine against the VyOS command tree.

```sh
bash lab/vyos/commit_review/run.sh "$HOME/rosetta-bgp-trial" bgp_review
python3 lab/vyos/commit_review/sanitize.py bgp_review "$HOME/rosetta-bgp-trial/observed.tsv"
```

For [the prefix filter comparison](../../../docs/openconfig-bgp-filters.md#how-vyos-attaches-the-filters), [preflight](../filter_review/preflight.py) builds the [38 commands](../filter_review/candidate.set) from two IOS XE examples. The first commit applies 20 IPv4 settings. The second adds 18 IPv6 settings and retains the existing local AS and router ID. Compare the two reads after each commit, including all earlier settings. The sanitizer accepts only the reviewed commands in the selected sections.

```sh
bash lab/vyos/commit_review/run.sh "$HOME/rosetta-filter-trial" filter_review
python3 lab/vyos/commit_review/sanitize.py filter_review "$HOME/rosetta-filter-trial/observed.tsv"
```

A returned prompt alone never proves a change. Compare both reads with
the intended group and the prior successful groups. Keep the private TSV
out of Git. The sanitizer rejects ambiguous phase boundaries and duplicate
settings. Only the first archived failure uses `--missing-monitor` to
retain completed configuration reads with an explicit incomplete monitor
status. The offline [observation tests](../../../tests/opennv/test_vyos_review_observations.py)
pin the outcomes. Use `python3 -I tools/runner_history.py` from a full
checkout to verify the exact historical runner files.

## Replay unbound firewall rules from IOS

Use the same signed live image and console login as above. The [preflight](../acl_review/preflight.py) translates the IPv4 and IPv6 definitions and compares all 22 statements with the [reviewed input](../../../fixtures/devices/acl/vyos.cfg). The probe commits each family separately. It never attaches the rules to a live interface.

```sh
bash lab/vyos/commit_review/run.sh "$HOME/rosetta-acl-review" acl_review
python3 lab/vyos/commit_review/sanitize.py acl_review "$HOME/rosetta-acl-review/observed.tsv"
```

[Both final reads](../../../fixtures/captures/vyos/acl-review/observations.json) map back to the [same OpenConfig definitions](../../../docs/openconfig-acl.md).

## ICMPv6 message types and codes

The [preflight](../icmp_review/preflight.py) selects the unbound WEB6
definition from the [standalone IOS XE example](../../../fixtures/devices/acl/icmpv6/iosxe.cfg).
It compares the translation with the [23 reviewed VyOS lines](../icmp_review/candidate.set)
before the signed guest boots. This trial commits a named ruleset with no
traffic hook. [Both reads](../../../fixtures/captures/vyos/icmp-review/observations.json)
preserved all seven rules including the explicit codes zero and four.

```sh
bash lab/vyos/commit_review/run.sh "$HOME/rosetta-icmp-review" icmp_review
python3 lab/vyos/commit_review/sanitize.py icmp_review "$HOME/rosetta-icmp-review/observed.tsv"
```

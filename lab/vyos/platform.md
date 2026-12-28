# VyOS platform prerequisite trials

Each row uses a fresh signed VyOS rolling 2026.12.24-0014 live ISO. QEMU has
one vCPU and an internal Ethernet hub. Docker has no external network, one CPU
and 3 GiB of memory. Each guest was removed before the next start.

| Phase and pinned input | Additional guest state | Observation |
|---|---|---|
| [updates](updates/candidate.set) | Reserved metadata destination | [Both settings returned](../../fixtures/captures/vyos/updates/trial-1.json) after commit. |
| [reststrict](reststrict/candidate.set) | No API authentication | [Commit rejected](../../fixtures/captures/vyos/reststrict/trial-1.json) because the guest required authentication. |
| [restauth](restauth/candidate.set) | Temporary key in the isolated guest | [Strict mode returned](../../fixtures/captures/vyos/restauth/trial-1.json) after commit. |
| [containerlog](containerlog/candidate.set) | No image | [Commit rejected](../../fixtures/captures/vyos/containerlog/trial-1.json) because an image was required. |
| [containeridle](containeridle/candidate.set) | Disabled definition with a reserved, absent image | [Commit rejected](../../fixtures/captures/vyos/containeridle/trial-1.json) because the definition required a network. The guest also warned about the absent image. |
| [containerbridge](containerbridge/candidate.set) | Same disabled definition with an isolated bridge and a reserved IPv4 address | [Log driver returned](../../fixtures/captures/vyos/containerbridge/trial-1.json) after commit. The guest still warned about the absent image. |

The [VyOS HTTP API guide](https://docs.vyos.io/en/rolling/configuration/service/https.html)
describes authentication and the REST option. The positive trial generates
a random temporary key with console logging suspended through commit. Only
the REST setting enters the filtered readback. The [container guide](https://docs.vyos.io/en/rolling/configuration/container/index.html)
covers disablement, the image reference, network membership and logging.
Every workload definition that uses an image stays disabled. No host network,
registry credentials, external image pulls, API calls, installation, reboot
or workload behavior are needed for these checks.

## Reproduce

After completing the [VyOS lab prerequisites](README.md), choose one phase
per invocation. For example, run `bash lab/vyos/run.sh restauth`. Wait for
the command to finish and verify that `opennv-rosetta-lab` is absent before
starting a new guest. Read the exact inputs and setup in the
[preflight](validate-platform.py) and [console driver](run-vyos-config.exp).
The [sanitizer](sanitize-config-capture.py) compares the initial state and
bounded running configuration with each pinned plan. The two filtered
queries only qualify their named leaves, with setup dependencies recorded
in provenance.

A rejection returns a nonzero status. Check the diagnostic and command
order privately before recording a new rejection. A nonzero exit alone
could be a timeout, launch failure or readback error. Only the summarized
reason, trial metadata and hashes are retained for the failed commits.
Their raw transcripts and all guest credentials stay out of the repository.
Runner hashes describe the inputs used at the time of the trial. The runner
evolved as each missing prerequisite was identified.

The [offline regression tests](../../tests/opennv/test_vyos_platform_lab.py)
check input mutations, missing and extra settings, duplicate statements,
overlap with initial state, filtered queries and archived outcomes. The
[typed projection](../../docs/vyos-platform.md) covers the candidate leaves
only. Approval of authentication, network configuration, image provenance
and workload lifecycle remains separate.

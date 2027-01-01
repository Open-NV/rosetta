# MACsec profile and port storage

Use `bash lab/sonic/run.sh macsec-metadata` after the [VS setup](../README.md).
This is a separate campaign. The general fixture runner continues to exclude
MACsec research inputs, which carry placeholders.

Run `python -m lab.batch --sonic-macsec --eos macsec-portable` to check SONiC
storage while cEOS reads back translated policies. The scheduler runs these
guests together when Docker has capacity. General CONFIG_DB campaigns use the
same container name as this probe, so the scheduler keeps them separate.
Only the public case metadata and comparison results leave the guest.

The [SONiC design](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md)
describes the profile and port relationship. Its CAK lengths differ from the
[pinned YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-macsec.yang).
The [guest probe](probe.py) exercises the length patterns in that schema.
Each case populates the two mandatory fields with random, disposable hex
strings only inside the isolated container. These strings test database
storage. They carry no claim about usable key encoding or cryptographic state.

Each case starts with a clean CONFIG_DB on the owned container. The probe
writes a mode-0600 file in shared memory, calls the image's `sonic-cfggen`,
removes the file, reads CONFIG_DB and compares both entire tables in memory.
An extra port, a changed field type or an omitted field fails equality. The
probe clears CONFIG_DB before exiting. Its only output on completion is four
binary digits in the fixed case order. No database dump or generated values
cross the container boundary.

The [report writer](report.py) accepts only these four results and the pinned
image identities. It reconstructs the public inputs from the probe and records
outcomes under the local cache. Review that file before adding it to the
repository. The batch runner checks that each named container has been removed
before reusing that name.

| Case | Cipher | Additional settings |
|---|---|---|
| base | GCM-AES-128 | Priority and security policy |
| sci | GCM-AES-128 | Explicit SCI and replay protection |
| window | GCM-AES-256 | Replay window of 128 and SCI disabled |
| xpn | GCM-AES-XPN-256 | Rekey period, SCI and replay protection disabled |

No port is programmed. This probe cannot verify MKA, replay behavior,
encryption, a physical link or hardware offload.

## Observed result

All [four metadata cases](../../../fixtures/captures/sonic/macsec/metadata.json)
matched both tables on VS build `master.1318746-cbd805516`. These comparisons are
separate from the 202 general database examples. An earlier launch stopped
before running the probe when Apple's x86 translation runtime rejected an
environment variable with the reserved `ROSETTA_` prefix. The isolation check
now uses `OPENNV_SONIC_DISPOSABLE`.

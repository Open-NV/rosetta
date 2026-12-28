# VyOS live ISO lab

This lab boots the official VyOS rolling AMD64 live ISO with `qemu-system-x86_64` TCG inside an ARM64 Debian Docker container. It exercises configuration through the VyOS serial CLI and records a small, allowlisted running-config readback.

## Requirements

- macOS with Python 3, Docker Desktop, and `curl`
- At least 3 GiB available to the Docker daemon for the lab container
- An interactive terminal for the hidden VyOS live-console password prompt

QEMU, `expect`, and `minisign` are installed in the Debian lab image. Nothing installs these tools on the host.

## Run

From the Rosetta repository root run

```sh
./lab/vyos/run.sh
```

The runner downloads the pinned ISO and detached signature into `~/Library/Caches/opennv-rosetta/` if they are missing. It verifies the pinned SHA-256 and signature with the [official VyOS rolling key](https://vyos.io/vyos-rolling-release) before starting QEMU. The password prompt is hidden. The runner stores the entered value in a mode-0600 temporary file in a mode-0700 scratch directory and deletes it after the run.

The lab uses the fixed container name `opennv-rosetta-lab` and refuses to replace an existing container with that name. The container has a 1 CPU limit, a 3 GiB memory limit, a read-only root filesystem, no Docker network, and no host devices or elevated privileges. The guest has one vCPU and 2 GiB RAM. Its single QEMU NIC is connected only to an internal QEMU hub with no host uplink. The guest and host runners both enforce timeouts. Cleanup targets the container ID created by that run.

The serial transcript is suppressed from host terminal output and written under the private scratch directory. The successful flow extracts only the eight expected statements from the operational `show configuration commands | match ...` response. It then removes the raw transcript. Failed runs may leave a private mode-0600 transcript in the cache scratch directory for diagnosis. It is never written under the repository.

The [two-commit campaign](README-extra.md) extends this lab with routing, policy and service commands and preserves a real rejected firewall setting.

## Independent policy campaign

After other network OS guests are finished, run the policy-only campaign from the repository root:

```sh
./lab/vyos/run-policy.sh
```

This starts a fresh VyOS live ISO guest under the same fixed-container refusal, CPU and memory limits, network isolation, read-only ISO mount, private scratch directory, hidden password prompt, bounded runner, and owned-container cleanup described above. It uses the already cached and pinned ISO when present and verifies its signature and SHA-256 before QEMU starts. The candidate is preflighted offline before the runner proceeds.

The campaign applies 34 dual-stack prefix-list, community-list, AS-path-list, and route-map statements in one commit. The route maps are not attached to BGP peers, and the policy sets do not create routes or traffic. Policy and OSPFv3 use the same phase-gated Expect runner and sanitizer, with literal per-phase candidate paths, markers, and exact statement counts. Sanitization requires every candidate statement exactly once in the running-config readback. Sanitized results are written under `.lab-cache/vyos-policy/<run-id>/`; the raw serial transcript stays in the private cache scratch directory on failure and is removed after successful sanitization. `run-vyos-policy.exp` and `sanitize-policy-capture.py` remain compatibility entrypoints for policy. The existing `run.sh extra` two-phase campaign remains separate.

A fresh run on 2026-12-27 booted VyOS `2026.12.24-0014-rolling` from the signature-verified ISO. All 34 candidate statements matched the committed running-config readback. The candidate and readback parse to the same typed model, and the model round-trips through the renderer. The saved sanitized evidence is in [fixtures/captures/vyos/policy](../../fixtures/captures/vyos/policy/); the live ISO configuration was not installed or saved across reboot.

Offline candidate, source references, and expected typed model are in [fixtures/captures/vyos/policy](../../fixtures/captures/vyos/policy/). The synthetic console and readback failure tests are in `tests/opennv/test_vyos_campaign.py`.

## OSPFv3 readback campaign

Run the fresh IPv6-only candidate from the repository root with:

```sh
./lab/vyos/run.sh ospfv3
```

This mode reuses the pinned, signature-verified rolling live ISO and the isolated one-vCPU, 2 GiB QEMU guest inside a one-CPU, 3 GiB container with Docker networking disabled and an internal QEMU hub only. It configures documentation-only IPv6 addresses on `eth0` and `lo`, OSPFv3 router ID `192.0.2.19`, area `0`, and interface cost `30` on `eth0`. There is no peer, IPv4 interface address, route redistribution, or area summarization. The candidate is preflighted against the pinned VyOS paths and typed model before a guest starts. Sanitization accepts only a complete, exact five-line running-config readback from the pinned release and removes the raw transcript after success. The guest configuration is not installed or saved across reboot.

The candidate, source, expected typed model, and sanitized live evidence are in [fixtures/captures/vyos/ospfv3](../../fixtures/captures/vyos/ospfv3/). The official rolling guide's interface-cost prose names `ipv6 cost`, while its OSPFv3 configuration example uses `cost`; this candidate follows the pinned path model and uses the example's `cost` leaf. A live run confirmed all five statements after commit. VyOS quotes scalar values in its running-config output; typed parsing confirms that readback matches the candidate.

The fresh run used the signature-verified `2026.12.24-0014-rolling` ISO. Sanitization confirmed the commit and exact five-statement readback. The configuration was not installed or saved across reboot. The offline frozen evidence checks are in `tests/opennv/test_vyos_ospfv3_campaign.py`.

## Policy-based routing readback campaign

Run `./lab/vyos/run.sh pbr` for the isolated dual-stack PBR candidate. It adds documentation-only addresses to `eth0`, applies separate IPv4 and IPv6 source-prefix rules selecting table 100 or `main`, and attaches both policies to `eth0`. It creates no route table, next hop, second interface, external connection, or traffic. The exact pinned-path candidate and synthetic console/readback checks are documented in [the PBR mode](pbr/README.md). Sanitized run output is kept under `.lab-cache/vyos-pbr`; no live run is claimed here.

## VXLAN and EVPN readback campaign

Run `./lab/vyos/run.sh fabric` for a fixed VXLAN/EVPN configuration readback. The plan assigns a documentation-prefix address to the isolated `eth0` underlay, sets generic BGP system ASN, configures one external-control-plane VXLAN SVD with VLAN 110 mapped to VNI 10110, and adds a matching BGP EVPN VNI with an explicit RD and import/export route target. It also enables advertise-all-VNI and head-end replication. No BGP peer is configured, no route exchange or overlay forwarding is asserted, and the candidate is not installed across reboot. The mode performs the pinned-path and typed projection preflight before launching the guest, then sanitizes only the exact 11-command readback into a private local capture directory.

The candidate follows the [VyOS VXLAN guide](https://docs.vyos.io/en/rolling/configuration/interfaces/vxlan.html) and the [VyOS L3VPN EVPN example](https://docs.vyos.io/en/rolling/configexamples/autotest/L3VPN_EVPN/L3VPN_EVPN.html). Check the target release, BGP peer setup, underlay reachability, bridge/VLAN design, and VNI agreement before use on another topology.

## Evidence

The latest successful capture is in [fixtures/captures/vyos](../../fixtures/captures/vyos/).

- `candidate.set` — commands entered in order
- `running-readback.set` — the matching statements returned by VyOS after commit
- `provenance.json` — guest version, ISO provenance, SHA-256, limits, and readback details
- `vyos-iso.sha256` — ISO digest
- `vyos-iso-verification.txt` — signature verification result

The capture uses VyOS `2026.12.24-0014-rolling`. The ISO SHA-256 is `ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7`. The guest booted from live media. Its `commit` was confirmed by readback, but the configuration was not installed or saved across reboot.

TCG makes this noticeably slower than native virtualization. With the current Docker Desktop ARM host, the observed boot takes several minutes and the isolated NIC emits transmit-queue watchdog messages in the absence of a peer.

## Additional isolated trials

- [BGP peer controls](README-bgp.md) checks 15 commands against a committed dual-stack configuration.
- [MACsec software traffic](macsec/) verifies the MKA channel and encrypted traffic counters with one namespace peer. This phase has no raw console capture.
- [NAT44 forwarding](nat44/) checks masquerade, a neighboring address outside the source match and destination port translation across two private LANs.

### BFD and IS-IS

Run `./lab/vyos/run.sh igp` for the [21-statement candidate](../../fixtures/captures/vyos/igp/).
The runner checks an initial configuration, applies one candidate, commits and
compares the stored commands. Missing or unexpected protocol and target-interface
changes fail the test. An unchanged boot-generated hardware address stays private.
A successful result establishes configuration readback only. Verifying protocol
state requires a peer and a separate failure test.

The [first trial](../../fixtures/captures/vyos/igp/#first-trial) failed BFD
commit validation for a missing IPv6 source address. After correction,
[trial two](../../fixtures/captures/vyos/igp/#second-trial) matched all
21 statements. Both inputs remain in the regression suite.

### IPv4 GRE

The [GRE trial](gre/) uses two isolated guest ports, a VyOS tunnel and
a Linux namespace peer. Run `./lab/vyos/run.sh gre` to test configuration
readback and six echo exchanges inside the guest.

[Trial 1](gre/#captured-trial-1) matched the five committed statements and all six echo exchanges. Both pairs of tunnel counters agreed.

### Unicast VXLAN

The [VXLAN packet trial](vxlan/) binds each set of pings to an inner
interface after checking both VTEPs. Run `./lab/vyos/run.sh vxlan` for
the six-command scenario. The earlier [fabric readback](../../fixtures/captures/vyos/fabric/)
covers a separate, externally controlled VXLAN device.

### Edge services phase

`./lab/vyos/run.sh edge-services` runs the bounded, offline VyOS configuration phase for one Ethernet interface. The fixed candidate configures a local synthetic IPv4 address, OSPFv2 area 0 network and interface timers/cost, and DNS forwarding restricted to a documentation-prefix client range with a synthetic upstream. The listener uses the configured local address. The runner validates every candidate path and typed round trip before starting the signed live ISO.

The capture sanitizer requires all nine candidate statements in the committed readback, verifies the initial interface identity, rejects additional protocol or DNS rows, and removes the private console transcript on success. This phase checks configuration acceptance and readback. It makes no claim about OSPF adjacency or DNS resolution.

The [DNS forwarding probe](dns_probe/) exercises an isolated responder,
a permitted source before and after an out-of-prefix request, and exact
committed settings under a temporary Ethernet bridge. See the
[trial archive](../../fixtures/captures/vyos/dns-probe/trial-1/).

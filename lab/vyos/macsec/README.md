# One-guest software MACsec trial

Use `./lab/vyos/run.sh macsec` from the repository root. The [VyOS runner](../) verifies the rolling ISO signature and SHA-256 before starting QEMU. It uses one vCPU and 2 GiB of guest RAM within Docker's 1 CPU, 3 GiB limit. Docker networking is disabled. This trial uses a fresh live guest without writable persistent storage. Keep the shared lab name available for the entire run.

The [Expect driver](run.exp) attaches two guest NICs to an isolated [QEMU hub](https://www.qemu.org/docs/master/system/invocation.html) with no host uplink. A separate read-only virtual disk contains only the guest [Python probe](probe.py). The guest verifies its SHA-256 after copying it to RAM. The probe checks the guest environment, interface addresses, absence of a default route and absence of a preexisting peer or MACsec devices. Do not run the probe directly on a host.

| Endpoint | Underlay | Secured address | Configuration |
|---|---|---|---|
| VyOS | eth0 | 192.0.2.1/30 | macsec0, encrypt, GCM-AES-128, priority 10 |
| Linux peer in its own network namespace | eth1 | 192.0.2.2/30 | macsec_linux supplicant, priority 20 |

The [public input](../../../fixtures/captures/vyos/macsec/candidate.set) contains only nonsecret settings. The guest generates an ephemeral MKA CAK and CKN in memory, passes the complete CLI to a noninteractive VyOS configuration session and uses a separate guest RAM file for the peer. The two endpoints have separate IP stacks. No keys, console transcript, raw counters or device configuration are exported. There is no save step. The driver accepts a fixed failure reason or six bounded counters. Failures including setup, missing support, timeout and cleanup are distinct from a verified exchange.

After a successful commit the test requires active TX and RX secure channels on each end, a warm-up, then three replies to three IPv4 requests with a 56-byte payload. Each end must record at least three additional encrypted TX packets and 252 additional decrypted RX octets. The [counter names](https://github.com/iproute2/iproute2/blob/main/ip/ipmacsec.c) and [kernel accounting](https://github.com/torvalds/linux/blob/master/drivers/net/macsec.c) distinguish packet and byte counters. Additional local protocol traffic can raise the deltas. The result cannot attribute every counted packet to an ICMP request.

Recover only the allowlisted `trial.json` in the private `.lab-cache/vyos-macsec/` run directory. Review the exact guest probe hash, checksum, stage and outcome before attaching evidence. A passing software exchange does not qualify ASIC offload, physical ports, line rate, recovery, key rotation or peer failure handling.

## References

- [VyOS MACsec command guide](https://docs.vyos.io/en/rolling/configuration/interfaces/macsec.html)
- [VyOS noninteractive configuration scripts](https://docs.vyos.io/en/rolling/automation/command-scripting.html)
- [Pinned configuration validation and service activation](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/interfaces_macsec.py)
- [Pinned VyOS supplicant template](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/data/templates/macsec/wpa_supplicant.conf.j2)
- [Linux MACsec management](https://man7.org/linux/man-pages/man8/ip-macsec.8.html)

[The first attempt](../../../fixtures/captures/vyos/macsec/trial-1.json) reached the shell but did not confirm the script digest. The shell command passed two unquoted spaces to `echo` and produced a malformed checksum record. This error was reproduced offline. The runner now quotes the record and [tests](../../../tests/opennv/test_vyos_macsec_report.py) verify its separator. The failed attempt provides no MKA or packet evidence.

[Trial two](../../../fixtures/captures/vyos/macsec/trial-2.json) again returned from the shell without a verified launch. [Trial three](../../../fixtures/captures/vyos/macsec/trial-3.json) timed out after login while waiting for an exact launch milestone. Neither result identifies a MACsec implementation failure. The driver now sends one bounded step at a time. It prints explicit newlines around each milestone and distinguishes elevation, disk copy and digest failures or timeouts. It still records no shell or key output.

[Trial four](../../../fixtures/captures/vyos/macsec/trial-4.json) reached the digest marker. It did not confirm that Python entered the probe. A separate startup marker now distinguishes a verified file from a running probe. The probe prints a hard line boundary before both markers. Its driver keeps the shell open until the guest reports an outcome or reaches the time limit.

[Trial five](../../../fixtures/captures/vyos/macsec/trial-5.json) confirmed Python startup. Guest preflight failed before key generation or configuration. The runner now distinguishes prerequisites including RAM storage, script template, required utilities, link identities, routes and namespace state. A default route that could carry traffic aborts the probe. Local reject and discard entries are allowed only when they carry no device or next hop.

[Trial six](../../../fixtures/captures/vyos/macsec/trial-6.json) stopped at the initial MACsec link check. The original check assumed any nonempty filtered response proved a preexisting MACsec interface. The revised probe verifies the identity and type of each link from a detailed inventory, rejects malformed records, and still stops if any MACsec link or the reserved name is present. No key, commit or packet evidence was collected in trial six.

[Trial seven](../../../fixtures/captures/vyos/macsec/trial-7.json) cleared preflight, returned the VyOS commit marker and observed a transmit channel and active receive channel on each endpoint. It stopped at the ping check. The original failure code covered warm-up, the measured exchange and summary parsing. It cannot distinguish those cases. No forwarding success or counter sample was recorded.

The revised check gives the secured path up to six one-packet readiness attempts. A failed readiness check reports which endpoint counters failed to advance, or that both sets advanced without an ICMP reply. Counters are sampled again after readiness. Only the three subsequent requests count toward the lossless traffic check.

[Trial eight](../../../fixtures/captures/vyos/macsec/trial-8.json) passed the readiness ping and stopped during the measured exchange. The runner supplied `-w 7.0` to the measurement command. The [iputils option parser](https://github.com/iputils/iputils/blob/master/ping/ping.c) uses an integer deadline. This is a plausible runner error. No raw guest output was retained to determine the exact cause. The revised command supplies `-w 7` and records separate codes for packet loss, command failure and a missing summary.

## Verified software traffic

[Trial nine](../../../fixtures/captures/vyos/macsec/trial-9.json) passed on
the signed 2026.12.24-0014 rolling ISO with the corrected integer deadline.
All three measured IPv4 requests received a reply. Counters were read
immediately before and after that exchange.

| Endpoint | Additional encrypted TX packets | Additional decrypted RX octets |
|---|---:|---:|
| VyOS macsec0 | 4 | 316 |
| Linux namespace peer | 4 | 258 |

The counters cover the whole secure link, so they may include traffic beyond
the three echo requests and replies. The test did not isolate each frame.
The guest discarded its temporary credentials and configuration at shutdown.
This run establishes a software path between endpoints sharing one kernel.
Physical offload, cross-vendor interoperability, line rate, restart behavior,
key changes and replay protection remain open.

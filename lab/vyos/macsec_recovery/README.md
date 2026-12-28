# MACsec recovery after an Ethernet port outage

From the repository root run `./lab/vyos/run.sh macsec-recovery` after the previous guest has stopped. Use the [same signed ISO, isolated ports and endpoint settings](../macsec/) as the single-exchange experiment. The runner builds a deterministic ZIP from the two guest probes, mounts it read-only and checks its digest after copying it to guest RAM. Run the guest code only through the lab launcher.

1. The guest generates fresh MKA key material and applies the [public settings](../../../fixtures/captures/vyos/macsec/candidate.set). Both endpoints must have active secure channels. After warm-up, three 56-byte IPv4 echo requests must all receive replies.
2. Administratively disable only the Linux peer's eth1 inside its private network namespace. Confirm the administrative flag and require zero replies to three further requests.
3. Restore eth1. If its tracked supplicant exited, restart that process with the original ephemeral settings. Require secure channels again, warm the path, then measure another three replies to three requests.
4. For **each** successful exchange, each endpoint must show increases of at least three encrypted packets and 252 decrypted octets. The test takes fresh counter baselines after recovery. Cleanup must succeed.

The report retains the archive and ISO digests, packet counts and counter deltas or a bounded failure code. No live configuration, secret, raw device output or packet capture is exported. This single-guest software test cannot establish wire confidentiality, physical link behavior, ASIC offload, key rollover, fail-closed behavior on an unsecured live link, or recovery time on production hardware.

## Trial history

[Trial 1](../../../fixtures/captures/vyos/macsec-recovery/trial-1.json) stopped at the outage check. The original command combined `-c 3` and `-w 7`. With a deadline, [iputils ping](https://man7.org/linux/man-pages/man8/ping.8.html) can send additional probes while waiting for the requested number of answers. The failure marker alone cannot establish the observed packet count. The revised probe uses `-c 3 -W 1` and an outer eight-second process timeout. The check still requires a successful exit for 3/3 and exit code 1 for 3/0.

[Trial 2](../../../fixtures/captures/vyos/macsec-recovery/trial-2.json) on the same rolling ISO passed. The peer parent was administratively down for the middle sample. The endpoint counters include any additional protected traffic during the observation window.

| Stage | Echo replies / requests | VyOS encrypted packets | VyOS decrypted octets | Peer encrypted packets | Peer decrypted octets |
|---|---:|---:|---:|---:|---:|
| Baseline | 3 / 3 | 3 | 316 | 5 | 258 |
| Peer down | 0 / 3 | — | — | — | — |
| Restored | 3 / 3 | 3 | 258 | 4 | 258 |

The public trial records no supplicant restart count. Successful recovery therefore includes the probe's bounded process restart allowance. It cannot establish whether the peer process recovered unaided.

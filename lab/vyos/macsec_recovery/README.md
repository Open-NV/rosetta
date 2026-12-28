# MACsec recovery after an Ethernet port outage

From the repository root run `./lab/vyos/run.sh macsec-recovery` after the previous guest has stopped. Use the [same signed ISO, isolated ports and endpoint settings](../macsec/) as the single-exchange experiment. The runner builds a deterministic ZIP from the two guest probes, mounts it read-only and checks its digest after copying it to guest RAM. Run the guest code only through the lab launcher.

1. The guest generates fresh MKA key material and applies the [public settings](../../../fixtures/captures/vyos/macsec/candidate.set). Both endpoints must have active secure channels. After warm-up, three 56-byte IPv4 echo requests must all receive replies.
2. Administratively disable only the Linux peer's eth1 inside its private network namespace. Confirm the administrative flag and require zero replies to three further requests.
3. Restore eth1. If its tracked supplicant exited, restart that process with the original ephemeral settings. Require secure channels again, warm the path, then measure another three replies to three requests.
4. For **each** successful exchange, each endpoint must show increases of at least three encrypted packets and 252 decrypted octets. The test takes fresh counter baselines after recovery. Cleanup must succeed.

The report retains the archive and ISO digests, packet counts and counter deltas or a bounded failure code. No live configuration, secret, raw device output or packet capture is exported. This single-guest software test cannot establish wire confidentiality, physical link behavior, ASIC offload, key rollover, fail-closed behavior on an unsecured live link, or recovery time on production hardware.

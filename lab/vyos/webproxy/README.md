# VyOS isolated webproxy readback

This is a configuration and running-config readback trial only. The candidate uses synthetic `192.0.2.0/24` space on the guest's unconnected `eth0`. The VyOS runner provides no host uplink. It configures one listener on `192.0.2.1:3128`, disables transparent mode, and blocks the documentation-only `example.invalid` domain. It sends no traffic and configures no TLS interception.

## Offline checks

```sh
.venv/bin/python lab/vyos/validate-extra.py lab/vyos/webproxy/candidate.set
.venv/bin/python -m pytest -q tests/opennv/test_vyos_webproxy_lab.py
```

With the lab slot free, `./lab/vyos/run.sh webproxy` uses the existing signed rolling-image path. The harness reads initial configuration, applies only the fixed candidate, commits, and reads the running configuration. Its sanitizer requires all four candidate statements, rejects unexpected webproxy or `eth0` configuration, and exports only the exact allowlisted candidate statements and metadata under the private `.lab-cache/vyos-webproxy/` directory. It deletes the raw console transcript after sanitization.

This trial does not establish listener reachability, proxy behavior, ACL coverage, persistence across reboot, or client interoperability. No Docker or guest was started while preparing the trial.

## Observed result

The [2026.12.24-0014 guest](../../../fixtures/captures/vyos/webproxy/provenance.json)
returned all four [candidate](candidate.set) statements after commit. The
[readback](../../../fixtures/captures/vyos/webproxy/running-readback.set)
omitted quotes around the listener key. The CLI tokens and typed model were
unchanged. Verify access controls, allow and deny behavior, bypass paths and
resource consumption in a separate traffic test.

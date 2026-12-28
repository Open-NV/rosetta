# Fixture source link audit

`python tools/audit_sources.py` inventories source URLs in `fixtures/research/*.json`, `fixtures/hardware/*.json` and `fixtures/operations/*.json`. It is offline by default. The report groups fragment variants of the same URL, counts fixture references, and lists each fixture path, ID line, and case ID to review.

Use `--check-network` to opt in to a bounded HTTPS GET check. The tool contacts only `aristanetworks.github.io`, `www.cisco.com`, `community.cisco.com`, `developer.cisco.com`, `www.arista.com`, `docs.vyos.io`, and `github.com`. Redirects must remain HTTPS and within that host list. The default timeout is five seconds and the tool reads at most 32 KiB per response. Both limits are configurable but capped at ten seconds and 64 KiB. The auditor spaces checks for the same host at least one second apart. A 429 stops further checks for that host for this run.

```sh
python tools/audit_sources.py --check-network
python tools/audit_sources.py --check-network --timeout 3 --max-bytes 16384 --report /path/to/private/source-audit.json
```

Statuses distinguish `confirmed-404`, `zero-byte-200`, reachable nonempty responses, and unresolved cases such as 403, 429, timeout, network error, unsupported host, or blocked redirect. A reachable page only establishes that a small response body was returned. It does not verify that the cited section supports the configuration syntax, that the example applies to a particular platform or release, or that the configuration is operationally safe.

The tool sends no credentials or authorization headers and does not print response headers or bodies. Do not infer that unresolved statuses mean a source is absent. Access controls, rate limits, transient errors, and redirects can prevent confirmation. Run network checks gently and stop if a vendor is throttling requests. `--report` writes the results only to the explicitly supplied path.

Network behavior is tested with fake responses. The test suite runs offline.

Requests identify the Rosetta source auditor and require a verified TLS connection. On macOS, a Python installation without a configured CA store uses the system `/etc/ssl/cert.pem` if available. Explicit certificate settings take precedence. An untrusted issuer is reported as `unresolved-certificate`. The tool never retries with certificate checks disabled.

The checker returns `unresolved-access-page` for recognized access-denied or
browser-challenge titles even when a server replies with HTTP 200. A manual
check of the Arista documentation encountered a Client Challenge page.
The title check covers only the portion read and cannot identify every
interstitial. No JavaScript is executed. Review the actual vendor text,
release and relevant command context separately.

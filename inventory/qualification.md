# Deployment qualification gaps

**Broad rollout remains unqualified.** Use this report to select tests for a specific deployment. No row certifies every command form, a product family or a release.

[Open checks by platform and feature](gaps.csv) · [Operational examples](operations.md) · [Case IDs](matrix.csv) · [Lab plan legend](README.md) · [Image, scope and source](virtual-evidence.psv) · [Live trial results](../lab/README.md)

Each count is a platform and feature pair. The working set excludes only the N and – plans. It includes unresolved applicability and image exclusions so they stay visible. A virtual limitation leaves physical support open. The unresolved column overlaps the working set.

| Profile | Working set | Unresolved | Missing example | Native only | Typed example | Local readback | Control plane | Software forwarding | Negative history |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [ios](platforms/ios.md) | 180 | 29 | 30 | 76 | 74 | 0 | 0 | 0 | 0 |
| [iosxe](platforms/iosxe.md) | 186 | 12 | 12 | 95 | 79 | 5 | 0 | 0 | 0 |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | 202 | 49 | 61 | 69 | 72 | 0 | 0 | 0 | 0 |
| [nxos](platforms/nxos.md) | 174 | 14 | 17 | 86 | 71 | 0 | 0 | 0 | 0 |
| [iosxr](platforms/iosxr.md) | 175 | 25 | 26 | 99 | 50 | 0 | 0 | 0 | 0 |
| [eos](platforms/eos.md) | 171 | 18 | 23 | 82 | 66 | 33 | 6 | 0 | 14 |
| [sonic](platforms/sonic.md) | 166 | 38 | 55 | 46 | 65 | 93 | 0 | 0 | 6 |
| [vyos](platforms/vyos.md) | 163 | 20 | 22 | 88 | 53 | 33 | 0 | 3 | 2 |
| Total | 1417 | 205 | 246 | 641 | 530 | 164 | 6 | 3 | 22 |

Missing, native only and typed example partition the working set. The CSV indexes [SONiC PAC setup commands](../docs/sonic-pac.md), [SONiC host files](../docs/sonic-host.md), [VyOS cloud-init](../docs/vyos-cloud.md) and operational commands separately. These do not close a native configuration gap. A typed example requires a primary vector, a strict research fragment or a hardware/controller fragment with a typed round trip. The [platform pages](README.md#platform-and-image-references) count hardware/controller cases separately as plans. Native only includes preserved XR session boundaries. Some cases in a family can remain unsupported even when one is typed.

Local columns overlap each other and the example counts. An incomplete lab attempt records a reached step or timeout and contributes no readback. A local commit alone leaves readback open. Software forwarding covers measured traffic on a virtual link and leaves hardware validation open. A configuration readback may be limited to a database row. A control-plane check may cover just one peer and family. Negative history retains mismatches and rejections even after later trials succeed. Evidence lines point to the original records. A readback from one example and a typed result from another cannot be combined into an end-to-end claim.

## Before using a target configuration

1. Identify model, line card, release, license, controller version and role. Review every relevant unknown, exclusion and recorded failure.
2. Run [the private audit](../docs/audit.md) on sanitized representative full configurations. Compare the complete result, defaults, references, command order and any rejected stanzas. Stop if the intended configuration would lose data.
3. Check a supported lab image or device with a known recovery path. Save redacted input, preview, warnings, running and saved configuration, actual state after restart, negative cases and rollback evidence.
4. Test the intended behavior with peers and traffic. Include failure, scale and recovery. For [MACsec](../docs/macsec.md), verify key rollover, fail-closed behavior and counters on both physical ports without recording key material.
5. Require an independent review and a deployment-specific canary with explicit abort thresholds before wider use. This offline project does not authorize or carry out a rollout.

Regenerate with `make inventory`. CI checks the exact generated files. Gaps represent missing evidence in these collections. A manual review must resolve deployment qualification for the chosen targets.

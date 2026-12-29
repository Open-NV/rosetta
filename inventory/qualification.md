# Deployment qualification gaps

**Broad rollout remains unqualified.** Use this report to select tests for a specific deployment. No row certifies every command form, a product family or a release.

[Open checks by platform and feature](gaps.csv) · [Operational examples](operations.md) · [Case IDs](matrix.csv) · [Lab plan legend](README.md) · [Image, scope and source](virtual-evidence.psv) · [Live trial results](../lab/README.md)

Each count is a platform and feature pair. The working set excludes only the N and – plans. It includes unresolved applicability and image exclusions so they stay visible. A virtual limitation leaves physical support open. The unresolved column overlaps the working set.

| Profile | Working set | Unresolved | Missing example | Native only | Typed example | Local readback | Control plane | Software forwarding | Negative history |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [ios](platforms/ios.md) | 173 | 22 | 22 | 5 | 146 | 0 | 0 | 0 | 0 |
| [iosxe](platforms/iosxe.md) | 178 | 11 | 11 | 3 | 164 | 25 | 0 | 0 | 11 |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | 194 | 42 | 49 | 7 | 138 | 0 | 0 | 0 | 0 |
| [nxos](platforms/nxos.md) | 173 | 13 | 14 | 4 | 155 | 0 | 0 | 0 | 0 |
| [iosxr](platforms/iosxr.md) | 171 | 16 | 18 | 6 | 147 | 0 | 0 | 0 | 0 |
| [eos](platforms/eos.md) | 170 | 16 | 18 | 7 | 145 | 85 | 10 | 3 | 42 |
| [sonic](platforms/sonic.md) | 167 | 42 | 49 | 0 | 118 | 110 | 3 | 0 | 9 |
| [vyos](platforms/vyos.md) | 160 | 17 | 19 | 2 | 139 | 90 | 8 | 14 | 9 |
| Total | 1386 | 179 | 200 | 34 | 1152 | 310 | 21 | 17 | 71 |

Missing, native only and typed example partition the working set. The CSV indexes [SONiC PAC setup commands](../docs/sonic-pac.md), [SONiC host files](../docs/sonic-host.md), [IOS XR ZTP host files](../docs/iosxr-host.md), [VyOS cloud-init](../docs/vyos-cloud.md) and operational commands separately. These do not close a native configuration gap. A typed example requires a primary vector, a strict research fragment or a hardware/controller fragment with a typed round trip. The [platform pages](README.md#platform-and-image-references) count hardware/controller cases separately as plans. Native only includes preserved XR session boundaries. Some cases in a family can remain unsupported even when one is typed.

The supplemental CSV columns point to [standalone Controller policy files](../docs/controller-policy.md), [Manager preview examples](../fixtures/manager/), [Cyber Vision profiles and bindings](../docs/cybervision.md), [Dell Enterprise SONiC case IDs](../fixtures/distribution/sonic-dell.json) and FRR files for [RIP](../docs/frr-rip.md), [OSPFv3, IS-IS and PBR](../docs/frr-split.md) or [experimental IS-IS SR-MPLS](../lab/sonic/segment/). These files include negative cases. Their presence alone gives no readback credit. The [RIP partners](../lab/sonic/rip/partner/) and [OSPFv3 and IS-IS endpoints](../lab/sonic/split/interior/) used the packaged daemons directly. Their readbacks and route checks leave native SONiC integration open. The local-reachability filter records endpoint replies separately from transit forwarding. It adds no forwarding credit. Use the linked tests to check the expected outcome.

Local columns overlap each other and the example counts. A local syntax check exercises the packaged CLI parser only and leaves native device support open. An incomplete lab attempt records a reached step or timeout and contributes no readback. A local commit alone leaves readback open. Software forwarding covers measured traffic on a virtual link and leaves hardware validation open. A configuration readback may be limited to a database row. A control-plane check may cover just one peer and family. Negative history retains mismatches and rejections even after later trials succeed. Evidence lines point to the original records. A readback from one example and a typed result from another cannot be combined into an end-to-end claim.

## Before using a target configuration

1. Identify model, line card, release, license, controller version and role. Review every relevant unknown, exclusion and recorded failure.
2. Run [the private audit](../docs/audit.md) on sanitized representative full configurations. Compare the complete result, defaults, references, command order and any rejected stanzas. Stop if the intended configuration would lose data.
3. Check a supported lab image or device with a known recovery path. Save redacted input, preview, warnings, running and saved configuration, actual state after restart, negative cases and rollback evidence.
4. Test the intended behavior with peers and traffic. Include failure, scale and recovery. For [MACsec](../docs/macsec.md), verify key rollover, fail-closed behavior and counters on both physical ports without recording key material.
5. Require an independent review and a deployment-specific canary with explicit abort thresholds before wider use. This offline project does not authorize or carry out a rollout.

Regenerate with `make inventory`. CI checks the exact generated files. Gaps represent missing evidence in these collections. A manual review must resolve deployment qualification for the chosen targets.

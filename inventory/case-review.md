# Configuration variations by platform

[Every primary example](case-review.csv) · [Feature matrix](matrix.csv) · [Lab evidence and remaining work](qualification.md)

Each example appears once. The four outcome columns partition the examples. The last two columns count platform and feature combinations in the working set.

| Profile | Examples | Offline pass | Typed with flags | Separate artifact | Other untyped | Mixed round trips | Missing example |
|---|---:|---:|---:|---:|---:|---:|---:|
| [ios](platforms/ios.md) | 578 | 280 | 277 | 0 | 21 | 16 | 22 |
| [iosxe](platforms/iosxe.md) | 661 | 268 | 360 | 1 | 32 | 24 | 11 |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | 625 | 272 | 327 | 0 | 26 | 15 | 49 |
| [nxos](platforms/nxos.md) | 602 | 262 | 307 | 2 | 31 | 20 | 14 |
| [iosxr](platforms/iosxr.md) | 639 | 194 | 352 | 59 | 34 | 39 | 18 |
| [eos](platforms/eos.md) | 542 | 215 | 296 | 0 | 31 | 20 | 18 |
| [sonic](platforms/sonic.md) | 530 | 215 | 311 | 0 | 4 | 4 | 49 |
| [vyos](platforms/vyos.md) | 564 | 164 | 384 | 0 | 16 | 12 | 19 |
| Total | 4,741 | 1,870 | 2,614 | 62 | 195 | 150 | 200 |

An offline pass requires a stable native → model → native → model round trip with no review flags or unresolved references. Each input is checked in isolation. A complete device may supply missing objects. The CSV records only issue and dependency types. Locate the original text by fixture path and ID, then compare its UTF-8 SHA-256 digest.

Separate artifacts have their own replay check. IOS XR transactions preserve an explicit commit boundary. IOS XR administration commands stay outside the router and transaction parsers. Cisco MACsec templates preserve approved placeholders and block deployment. All three fail ordinary device input checks by design. Other untyped inputs include partial examples, deliberate negative controls and unsupported syntax.

Mixed round trips means some examples for a feature round-trip as ordinary device input and others do not. Missing examples include unresolved applicability. Neither column establishes device support. Use the feature matrix for lab planning and read each capture for the exact commands, image and limits. An image observation never transfers to all examples in a family.

Run `make inventory` to rebuild the reports and `python -m tools.case_review --check` to replay the stored cases.

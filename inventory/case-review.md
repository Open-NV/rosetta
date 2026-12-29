# Configuration variations by platform

[Every primary example](case-review.csv) · [Feature matrix](matrix.csv) · [Lab evidence and remaining work](qualification.md)

Each example appears once. The four outcome columns partition the examples. The last two columns count platform and feature combinations in the working set.

| Profile | Examples | Offline pass | Typed with flags | Separate artifact | Other untyped | Mixed round trips | Missing example |
|---|---:|---:|---:|---:|---:|---:|---:|
| [ios](platforms/ios.md) | 611 | 284 | 308 | 1 | 18 | 17 | 21 |
| [iosxe](platforms/iosxe.md) | 709 | 272 | 410 | 2 | 25 | 23 | 11 |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | 646 | 276 | 347 | 7 | 16 | 14 | 49 |
| [nxos](platforms/nxos.md) | 640 | 263 | 347 | 3 | 27 | 19 | 14 |
| [iosxr](platforms/iosxr.md) | 689 | 194 | 409 | 60 | 26 | 39 | 18 |
| [eos](platforms/eos.md) | 573 | 224 | 326 | 3 | 20 | 19 | 18 |
| [sonic](platforms/sonic.md) | 606 | 248 | 354 | 0 | 4 | 4 | 49 |
| [vyos](platforms/vyos.md) | 614 | 178 | 424 | 0 | 12 | 11 | 17 |
| Total | 5,088 | 1,939 | 2,925 | 76 | 148 | 146 | 197 |

An offline pass requires a stable native → model → native → model round trip with no review flags or unresolved references. Each input is checked in isolation. A complete device may supply missing objects. The CSV records only issue and dependency types. Locate the original text by fixture path and ID, then compare its UTF-8 SHA-256 digest.

Separate artifacts have their own replay check. [Controller policies](../docs/controller-policy.md) use a separate YANG model. Audit site, list and external tag dependencies before activation. IOS XR transactions preserve an explicit commit boundary. IOS XR administration commands stay outside the router and transaction parsers. Cisco and Arista MACsec templates preserve approved placeholders and block deployment. EOS session openers, NX-OS checkpoint commands and Cisco packet capture setup are checked separately. Ordinary device input checks reject these artifacts by design. Other untyped inputs include partial examples, deliberate negative controls and unsupported syntax.

Mixed round trips means some examples for a feature round-trip as ordinary device input and others do not. Missing examples include unresolved applicability. Neither column establishes device support. Use the feature matrix for lab planning and read each capture for the exact commands, image and limits. An image observation never transfers to all examples in a family.

Run `make inventory` to rebuild the reports and `python -m tools.case_review --check` to replay the stored cases.

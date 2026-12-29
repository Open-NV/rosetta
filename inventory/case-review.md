# Configuration variations by platform

[Every primary example](case-review.csv) · [Feature matrix](matrix.csv) · [Lab evidence and remaining work](qualification.md)

Each example appears once. The four outcome columns partition the examples. The last two columns count platform and feature combinations in the working set.

| Profile | Examples | Offline pass | Typed with flags | Separate artifact | Other untyped | Mixed round trips | Missing example |
|---|---:|---:|---:|---:|---:|---:|---:|
| [ios](platforms/ios.md) | 637 | 284 | 335 | 1 | 17 | 16 | 21 |
| [iosxe](platforms/iosxe.md) | 741 | 272 | 443 | 2 | 24 | 23 | 10 |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | 648 | 276 | 350 | 7 | 15 | 13 | 49 |
| [nxos](platforms/nxos.md) | 659 | 263 | 366 | 3 | 27 | 19 | 14 |
| [iosxr](platforms/iosxr.md) | 698 | 194 | 419 | 60 | 25 | 39 | 18 |
| [eos](platforms/eos.md) | 606 | 225 | 358 | 3 | 20 | 19 | 18 |
| [sonic](platforms/sonic.md) | 616 | 248 | 364 | 0 | 4 | 4 | 49 |
| [vyos](platforms/vyos.md) | 633 | 178 | 443 | 0 | 12 | 11 | 17 |
| Total | 5,238 | 1,940 | 3,078 | 76 | 144 | 144 | 196 |

An offline pass requires a stable native → model → native → model round trip with no review flags or unresolved references. Each input is checked in isolation. A complete device may supply missing objects. The CSV records only issue and dependency types. Locate the original text by fixture path and ID, then compare its UTF-8 SHA-256 digest.

Separate artifacts have their own replay check. [Controller policies](../docs/controller-policy.md) use a separate YANG model. Audit site, list and external tag dependencies before activation. IOS XR transactions preserve an explicit commit boundary. IOS XR administration commands stay outside the router and transaction parsers. Cisco and Arista MACsec templates preserve approved placeholders and block deployment. EOS session openers, NX-OS checkpoint commands and Cisco packet capture setup are checked separately. Ordinary device input checks reject these artifacts by design. Other untyped inputs include partial examples, deliberate negative controls and unsupported syntax.

Mixed round trips means some examples for a feature round-trip as ordinary device input and others do not. Missing examples include unresolved applicability. Neither column establishes device support. Use the feature matrix for lab planning and read each capture for the exact commands, image and limits. An image observation never transfers to all examples in a family.

Run `make inventory` to rebuild the reports and `python -m tools.case_review --check` to replay the stored cases.

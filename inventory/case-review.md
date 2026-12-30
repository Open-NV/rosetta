# Configuration variations by platform

[Every primary example](case-review.csv) · [Feature matrix](matrix.csv) · [Lab evidence and remaining work](qualification.md)

Each example appears once. The four outcome columns partition the examples. The last two columns count platform and feature combinations in the working set.

| Profile | Examples | Offline pass | Typed with flags | Separate artifact | Other untyped | Mixed round trips | Missing example |
|---|---:|---:|---:|---:|---:|---:|---:|
| [ios](platforms/ios.md) | 702 | 288 | 397 | 1 | 16 | 15 | 22 |
| [iosxe](platforms/iosxe.md) | 795 | 273 | 496 | 2 | 24 | 23 | 9 |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | 671 | 275 | 374 | 7 | 15 | 14 | 51 |
| [nxos](platforms/nxos.md) | 699 | 265 | 407 | 3 | 24 | 17 | 15 |
| [iosxr](platforms/iosxr.md) | 736 | 196 | 457 | 60 | 23 | 39 | 19 |
| [eos](platforms/eos.md) | 805 | 250 | 533 | 3 | 19 | 18 | 18 |
| [sonic](platforms/sonic.md) | 673 | 257 | 412 | 0 | 4 | 4 | 50 |
| [vyos](platforms/vyos.md) | 796 | 183 | 601 | 0 | 12 | 11 | 17 |
| Total | 5,877 | 1,987 | 3,677 | 76 | 137 | 141 | 201 |

An offline pass requires a stable native → model → native → model round trip with no review flags or unresolved references. Each input is checked in isolation. A complete device may supply missing objects. The CSV records only issue and dependency types. Locate the original text by fixture path and ID, then compare its UTF-8 SHA-256 digest.

Separate artifacts have their own replay check. [Controller policies](../docs/controller-policy.md) use a separate YANG model. Audit site, list and external tag dependencies before activation. IOS XR transactions preserve an explicit commit boundary. IOS XR administration commands stay outside the router and transaction parsers. Cisco and Arista MACsec templates preserve approved placeholders and block deployment. EOS session openers, NX-OS checkpoint commands and Cisco packet capture setup are checked separately. Ordinary device input checks reject these artifacts by design. Other untyped inputs include partial examples, deliberate negative controls and unsupported syntax.

Mixed round trips means some examples for a feature round-trip as ordinary device input and others do not. Missing examples include unresolved applicability. Neither column establishes device support. Use the feature matrix for lab planning and read each capture for the exact commands, image and limits. An image observation never transfers to all examples in a family.

The [untyped review register](untyped-review.csv) records an isolated check for each example outside the ordinary model with no separate handling code. The labels distinguish candidates for research, synthetic values and inputs retained to test rejection. The [context tests](../docs/fragment-context.md) also exercise selected fragments with explicit dependencies. Neither a rejected fragment nor a successful software replay establishes whether a device accepts it.

Run `make inventory` to rebuild the reports and `python -m tools.case_review --check` to replay the stored cases.

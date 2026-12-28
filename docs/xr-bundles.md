# IOS XR Ethernet bundles

The typed profile models a `Bundle-Ether` parent’s `bundle minimum-active links` threshold and physical Ethernet members configured with `bundle id` plus an explicit mode. The `active` and `passive` modes run LACP. The `on` mode configures a static bundle member.

```text
interface Bundle-Ether10
 bundle minimum-active links 2
!
interface TenGigE0/0/0/0
 bundle id 10 mode active
!
interface TenGigE0/0/0/1
 bundle id 10 mode passive
commit
```

Cisco’s ASR 9000 interface guide documents `bundle minimum-active links` and the Bundle-Ether parent/member workflow for IOS XR 25.1.x through 25.4.x. The Cisco 8000 command reference documents minimum-active links from 1 through 64, plus member modes and that `on` does not run LACP. Hardware capacity may be lower than the command range. Check the exact chassis and line cards. [ASR 9000 link bundling](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-25xx/configuring-link-bundling.html), [IOS XR 8000 link-bundling commands](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/link-bundling-commands.html).

When a candidate contains both a typed Bundle-Ether parent threshold and XR member references, each modeled XR member must name a matching parent ID. A member-only fragment remains usable because some documented examples scope only a single port. `parse_xr_session` owns the trailing `commit` boundary; `translate("iosxr", candidate)` emits configuration statements only and never synthesizes a commit operation.

Offline parse, render, and validation checks do not establish an operational LACP adjacency, active-link count, bundle state, traffic flow, or hardware compatibility. `check_device` therefore marks IOS XR bundle configuration for physical review.

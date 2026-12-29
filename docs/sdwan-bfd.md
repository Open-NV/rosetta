# BFD and application-aware routing on a managed Cisco edge

Rosetta reads a device CLI fragment for the `iosxe_sdwan` profile. The
[19 offline variations](../fixtures/typed/iosxe_sdwan.json) use the
`appmeasure` and `colorbfd` identifiers. The [regression tests](../tests/opennv/test_sdwan_bfd.py)
also check partial configurations, contradictory enablement and malformed nesting.
Manager acceptance, deployment to a cEdge and traffic selection remain untested.

## Which multiplier changed?

| Setting under `sd-wan` | Purpose | Interpretation |
|---|---|---|
| `bfd-color` keyed by color | Transport liveness | Each transport retains its own hello interval, multiplier from 1 to 60 and PMTU discovery choice. |
| `bfd-app-route` | Ordinary path measurements | Poll interval from 1 to 4,294,967,295 ms and multiplier from 1 to 6. |
| `bfd-enhanced-app-route` | Enhanced SLA measurement | Enable state, PfR poll interval in ms, PfR multiplier and optional exclusion of local loss. |
| `bfd-sla-dampening` | Return to eligibility after recovery | Enable state and multiplier. Verify the effective dampening period on the device. |

These four settings can coexist. Omitting a leaf leaves it unspecified. An
explicit `no bfd enhanced-app-route enable` survives a round trip and
conflicts with positive enhanced options. An isolated multiplier can be
reviewed without inventing an enable command. Repeated leaves, empty sections
and values outside the model bounds fail validation.

```text
bfd color mpls
 hello-interval 1000
 no pmtu-discovery
 multiplier 7
bfd app-route multiplier 6
bfd app-route poll-interval 600000
bfd enhanced-app-route enable
bfd enhanced-app-route pfr-poll-interval 10000
bfd enhanced-app-route pfr-multiplier 6
bfd sla-dampening enable
bfd sla-dampening multiplier 120
```

The flat and indented color examples follow the [qualified CLI reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bfd-commands.html).
The parser also accepts a nested `bfd` section, including nested measurement
groups as offline interpretations. Check the canonical rendered commands in
the target template preview before applying them.

## Resolve release differences

* Cisco's [17.x high availability guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/ha-scaling/ios-xe-17/high-availability-book-xe/m-high-availability-and-scaling.html)
  gives 300,000 ms as the maximum hello interval. The qualified command
  reference lists 310,000 ms. Rosetta preserves the wider CLI range and flags
  intervals above 300,000 ms for Manager review.
* The qualified command table gives a 10 ms enhanced default. The
  [17.x policy guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/m-enhanced-application-aware-routing.html)
  describes a ten-second minimum and shows `10000`. Rosetta uses 10,000 ms
  as its lower bound. It never supplies the setting on an operator's behalf.
  The model uses positive unsigned 32-bit values for the two enhanced and
  dampening multipliers. The upper storage bound needs release-specific review.
* The policy guide pairs aggressive, moderate and conservative modes with
  respective polling intervals of 10, 60 and 300 seconds, PfR multipliers
  of 6, 5 and 6, and dampening multipliers of 120, 40 and 12. Check the
  entire tuple, including any manual overrides.
* Check enhanced measurement support on **both** peers. Start with IOS XE
  Catalyst SD-WAN 17.12.1a and Manager 20.12.1 as the documented introduction.
  The qualified command reference places `ignore-local-loss` in 17.12.6,
  17.15.5 and 17.18.2 or later in the respective trains. This option changes
  how local queue drops affect the loss measurement.

## Isolated acceptance test

Use a Manager-owned test template and two enrolled edges with independent
Ethernet transports. Save the pre-change preview, peer versions and rollback
configuration. Inspect `show sdwan app-route params` and the running BFD
configuration on each peer. Verify transport loss detection independently
of measurement window changes. Introduce controlled delay and loss on one lab
path, record application path selection and measure recovery through the
dampening period. Repeat with local queue drops, confirm the expected
difference and verify the original configuration after rollback. Keep the
template review and peer checks open until these observations are available.
